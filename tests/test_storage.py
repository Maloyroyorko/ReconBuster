"""M06 synthetic SQLite persistence, interruption and isolation regression."""

import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from reconbuster import observation as model
from reconbuster import storage

P = "fixture-project-alpha"
Q = "fixture-project-beta"
FIX = ROOT / "tests/fixtures/observations"
CURRENT = (FIX / "current-v2.json").read_text(encoding="utf-8")
LEGACY = (FIX / "legacy-v1.json").read_text(encoding="utf-8")


def draft(mutator):
    value = json.loads(LEGACY)
    mutator(value)
    return model.encode_record(model.migrate_record(json.dumps(value)))


def drain(store):
    completed = []
    while (item := store.process_next()) is not None:
        completed.append(item)
    return completed


class LocalStorage(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def assertCode(self, expected, call, *args):
        with self.assertRaises(storage.StorageError) as caught:
            call(*args)
        self.assertEqual(str(caught.exception), expected)

    def test_project_private_file_and_version(self):
        with storage.ProjectStore(self.root, P) as store:
            self.assertEqual(store.snapshot(), storage.Snapshot((), ()))
            self.assertEqual(stat.S_IMODE(store.path.parent.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(store.path.stat().st_mode), 0o600)
            self.assertEqual(store._conn.execute("PRAGMA user_version").fetchone()[0],
                             storage.SCHEMA_VERSION)
            self.assertEqual(store._conn.execute("PRAGMA application_id").fetchone()[0],
                             storage.APPLICATION_ID)
            self.assertEqual(store._conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)

    def test_pending_completed_and_reopen(self):
        with storage.ProjectStore(self.root, P) as store:
            task = store.stage("fixture-task-one", CURRENT)
            self.assertEqual(store.snapshot().tasks[0].state, "pending")
            self.assertEqual(store.snapshot().observations, ())
        with storage.ProjectStore(self.root, P) as store:
            result = store.process_next()
            self.assertEqual((result.id, result.state), (task, "completed"))
            self.assertEqual(store.snapshot().observations, (model.parse_record(CURRENT),))
            self.assertIsNone(store.process_next())
        with storage.ProjectStore(self.root, P) as store:
            self.assertEqual(store.snapshot().tasks, (result,))
            self.assertIsNone(store.process_next())

    def test_replay_idempotent_before_and_after_completion(self):
        with storage.ProjectStore(self.root, P) as store:
            first = store.stage("fixture-task-one", CURRENT)
            second = store.stage("fixture-task-one", json.dumps(json.loads(CURRENT), sort_keys=True))
            self.assertEqual(first, second)
            self.assertEqual(len(drain(store)), 1)
            for _ in range(3):
                self.assertEqual(store.stage("fixture-task-one", CURRENT), first)
                self.assertIsNone(store.process_next())
            self.assertEqual(len(store.snapshot().tasks), 1)
            self.assertEqual(len(store.snapshot().observations), 1)

    def test_distinct_tasks_dedup_semantic_observation(self):
        with storage.ProjectStore(self.root, P) as store:
            store.stage("fixture-task-one", CURRENT)
            store.stage("fixture-task-two", CURRENT)
            self.assertEqual(len(drain(store)), 2)
            self.assertEqual(len(store.snapshot().tasks), 2)
            self.assertEqual(len(store.snapshot().observations), 1)

    def test_idempotent_semantic_state_independent_of_stage_order(self):
        other = draft(lambda d: d["observation"].update(confidence="low"))
        labels = [("fixture-task-one", CURRENT), ("fixture-task-two", other),
                  ("fixture-task-three", CURRENT)]
        states, orders = [], []
        for index, items in enumerate((labels, list(reversed(labels)))):
            root = self.root / str(index)
            root.mkdir(mode=0o700)
            with storage.ProjectStore(root, P) as store:
                for key, data in items:
                    store.stage(key, data)
                orders.append([task.id for task in drain(store)])
                states.append(store.snapshot())
        self.assertEqual(states[0], states[1])
        self.assertEqual(orders[0], orders[1])
        self.assertEqual(orders[0], sorted(orders[0]))
        self.assertEqual(len(states[0].observations), 2)

    def test_same_task_key_changed_input_conflict(self):
        with storage.ProjectStore(self.root, P) as store:
            store.stage("fixture-task-one", CURRENT)
            before = store.snapshot()
            other = draft(lambda d: d["observation"].update(confidence="low"))
            self.assertCode("task_input_conflict", store.stage, "fixture-task-one", other)
            self.assertEqual(store.snapshot(), before)
            drain(store)
            before = store.snapshot()
            self.assertCode("task_input_conflict", store.stage, "fixture-task-one", other)
            self.assertEqual(store.snapshot(), before)

    def test_rollback_after_observation_insert_then_resume(self):
        with storage.ProjectStore(self.root, P) as store:
            store.stage("fixture-task-one", CURRENT)
            store.stage("fixture-task-two", draft(lambda d: d["observation"].update(confidence="low")))
            completed = store.process_next()
            before = store.snapshot()
            original = store._upsert_observation

            def interrupted(record):
                original(record)
                raise RuntimeError("synthetic interruption")

            with patch.object(store, "_upsert_observation", side_effect=interrupted):
                with self.assertRaises(RuntimeError):
                    store.process_next()
            self.assertEqual(store.snapshot(), before)
        with storage.ProjectStore(self.root, P) as store:
            self.assertEqual(store.snapshot(), before)
            resumed = drain(store)
            self.assertEqual(len(resumed), 1)
            self.assertNotEqual(resumed[0].id, completed.id)
            self.assertEqual(len(store.snapshot().observations), 2)

    def test_abrupt_process_exit_recovers_pending_transaction(self):
        # Actual local subprocess only; deliberately exits before SQL COMMIT.
        with storage.ProjectStore(self.root, P) as store:
            identity = store.stage("fixture-task-one", CURRENT)
        script = """
import os, sys
sys.path.insert(0, sys.argv[1])
from reconbuster.storage import ProjectStore
with ProjectStore(sys.argv[2], sys.argv[3]) as store:
    original = store._upsert_observation
    def stop(record):
        original(record)
        os._exit(73)
    store._upsert_observation = stop
    store.process_next()
"""
        result = subprocess.run([sys.executable, "-I", "-B", "-c", script,
                                 str(ROOT / "src"), str(self.root), P],
                                capture_output=True, timeout=15, check=False)
        self.assertEqual(result.returncode, 73, result.stderr.decode())
        with storage.ProjectStore(self.root, P) as store:
            self.assertEqual(store.snapshot().tasks[0].state, "pending")
            self.assertEqual(store.snapshot().observations, ())
            self.assertEqual(store.process_next().id, identity)
            self.assertEqual(len(store.snapshot().observations), 1)
            self.assertIsNone(store.process_next())

    def test_classification_merge_is_conservative_and_order_independent(self):
        def high(d):
            d["sensitivity"] = "restricted"
            d["asset"]["sensitivity"] = "restricted"
        def higher_evidence(d):
            d["sensitivity"] = "restricted"
            d["provenance"]["evidence"]["sensitivity"] = "restricted"
        texts = [CURRENT, draft(high), draft(higher_evidence)]
        snapshots = []
        for number, order in enumerate((texts, texts[::-1])):
            root = self.root / str(number)
            root.mkdir(mode=0o700)
            with storage.ProjectStore(root, P) as store:
                for i, item in enumerate(order):
                    store.stage(f"fixture-task-{i}", item)
                    store.process_next()
                record = store.snapshot().observations[0]
                self.assertEqual(record.sensitivity, "restricted")
                self.assertEqual(record.asset.sensitivity, "restricted")
                self.assertEqual(record.provenance.evidence.sensitivity, "restricted")
                self.assertEqual(record.observation.id, model.parse_record(CURRENT).observation.id)
                snapshots.append(record)
        self.assertEqual(snapshots[0], snapshots[1])

    def test_project_isolation_and_mismatching_input(self):
        second = draft(lambda d: d.update(project_key=Q))
        with storage.ProjectStore(self.root, P) as a, storage.ProjectStore(self.root, Q) as b:
            self.assertCode("project_mismatch", a.stage, "fixture-task-one", second)
            self.assertCode("project_mismatch", b.stage, "fixture-task-one", CURRENT)
            a_id = a.stage("fixture-task-one", CURRENT)
            b_id = b.stage("fixture-task-one", second)
            self.assertNotEqual(a_id, b_id)
            a.process_next()
            self.assertEqual(b.snapshot().observations, ())
            b.process_next()
            self.assertNotEqual(a.path, b.path)
            self.assertNotEqual(a.snapshot().observations, b.snapshot().observations)
            with self.assertRaises(AttributeError):
                a.project_key = Q

    def test_reject_unsafe_workspace_keys_and_malformed_records(self):
        for key in ("../fixture-project", "absolute/path", "fixture-../", "", None):
            self.assertCode("invalid_fixture_key", storage.ProjectStore, self.root, key)
        with storage.ProjectStore(self.root, P) as store:
            self.assertCode("invalid_fixture_key", store.stage, "../fixture-task", CURRENT)
            for text in (LEGACY, "not-json", None, " " * 65537):
                self.assertCode("invalid_record", store.stage, "fixture-task-one", text)
            self.assertEqual(store.snapshot(), storage.Snapshot((), ()))

    def test_reject_symlink_root_project_database_and_sidecar(self):
        actual = self.root / "actual"
        actual.mkdir(mode=0o700)
        root_link = self.root / "root-link"
        root_link.symlink_to(actual, target_is_directory=True)
        self.assertCode("unsafe_workspace", storage.ProjectStore, root_link, P)
        project = self.root / P
        project.symlink_to(actual, target_is_directory=True)
        self.assertCode("unsafe_workspace", storage.ProjectStore, self.root, P)
        project.unlink()
        project.mkdir(mode=0o700)
        other = actual / "unrelated"
        other.write_text("untouched")
        other.chmod(0o600)
        db = project / storage.DB_NAME
        db.symlink_to(other)
        self.assertCode("unsafe_workspace", storage.ProjectStore, self.root, P)
        self.assertEqual(other.read_text(), "untouched")
        db.unlink()
        with storage.ProjectStore(self.root, P):
            pass
        db.with_name(db.name + "-journal").symlink_to(other)
        self.assertCode("unsafe_workspace", storage.ProjectStore, self.root, P)

    def test_reject_insecure_permissions_and_hardlinks(self):
        self.root.chmod(0o755)
        self.assertCode("unsafe_workspace", storage.ProjectStore, self.root, P)
        self.root.chmod(0o700)
        with storage.ProjectStore(self.root, P) as store:
            path = store.path
        path.chmod(0o644)
        self.assertCode("unsafe_workspace", storage.ProjectStore, self.root, P)
        path.chmod(0o600)
        os.link(path, self.root / "hardlink")
        self.assertCode("unsafe_workspace", storage.ProjectStore, self.root, P)

    def test_reject_moved_database(self):
        with storage.ProjectStore(self.root, P) as store:
            path = store.path
        destination = self.root / Q
        destination.mkdir(mode=0o700)
        shutil.copyfile(path, destination / storage.DB_NAME)
        (destination / storage.DB_NAME).chmod(0o600)
        self.assertCode("project_mismatch", storage.ProjectStore, self.root, Q)

    def test_reject_unknown_version_and_schema(self):
        with storage.ProjectStore(self.root, P) as store:
            path = store.path
        with sqlite3.connect(path) as conn:
            conn.execute("PRAGMA user_version=99")
        self.assertCode("unsupported_store_version", storage.ProjectStore, self.root, P)
        with sqlite3.connect(path) as conn:
            conn.execute(f"PRAGMA user_version={storage.SCHEMA_VERSION}")
            conn.execute("CREATE TABLE unexpected (value TEXT)")
        self.assertCode("invalid_store_schema", storage.ProjectStore, self.root, P)

    def test_reject_tampered_observation_and_task(self):
        with storage.ProjectStore(self.root, P) as store:
            store.stage("fixture-task-one", CURRENT)
            store.process_next()
            path = store.path
        with sqlite3.connect(path) as conn:
            conn.execute("UPDATE observations SET record='{}'")
        self.assertCode("invalid_record", storage.ProjectStore, self.root, P)
        with sqlite3.connect(path) as conn:
            conn.execute("UPDATE observations SET record=?", (model.encode_record(model.parse_record(CURRENT)),))
            conn.execute("UPDATE tasks SET input_hash=?", ("0" * 64,))
        self.assertCode("stored_task_mismatch", storage.ProjectStore, self.root, P)

    def test_reject_orphan_observation_and_classification_demotion(self):
        with storage.ProjectStore(self.root, P) as store:
            high = draft(lambda d: d.update(sensitivity="restricted"))
            store.stage("fixture-task-one", high)
            store.process_next()
            path = store.path
        with sqlite3.connect(path) as conn:
            conn.execute("UPDATE observations SET record=?", (model.encode_record(model.parse_record(CURRENT)),))
        self.assertCode("stored_classification_mismatch", storage.ProjectStore, self.root, P)
        with sqlite3.connect(path) as conn:
            conn.execute("UPDATE observations SET record=?", (high,))
            conn.execute("DELETE FROM tasks")
        self.assertCode("orphan_observation", storage.ProjectStore, self.root, P)

    def test_bound_and_closed_store(self):
        with storage.ProjectStore(self.root, P) as store:
            with patch.object(storage, "MAX_TASKS", 1):
                first = store.stage("fixture-task-one", CURRENT)
                self.assertEqual(store.stage("fixture-task-one", CURRENT), first)
                self.assertCode("store_limit", store.stage, "fixture-task-two", CURRENT)
                self.assertEqual(len(drain(store)), 1)
        self.assertCode("store_closed", store.snapshot)

    def test_no_network_in_normal_workflow(self):
        with patch.object(socket, "socket", side_effect=AssertionError("network forbidden")), \
             patch.object(socket, "getaddrinfo", side_effect=AssertionError("DNS forbidden")), \
             patch.object(subprocess, "run", side_effect=AssertionError("subprocess forbidden")):
            with storage.ProjectStore(self.root, P) as store:
                store.stage("fixture-task-one", CURRENT)
                drain(store)
                self.assertEqual(len(store.snapshot().observations), 1)
