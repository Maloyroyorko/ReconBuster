"""M06: bounded, local synthetic fixture state; no adapters or live dispatch."""

from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat

from .observation import (
    FIXTURE_PATTERN, MAX_RECORD_CHARS, SENSITIVITIES, ObservationError,
    ObservationRecord, encode_record, parse_record,
)

SCHEMA_VERSION = 1
APPLICATION_ID = 0x52424336
MAX_TASKS = 1000
DB_NAME = "fixture-state.sqlite3"

_DDL = {
    "workspace": """CREATE TABLE workspace (
        singleton INTEGER PRIMARY KEY CHECK(singleton=1),
        project_key TEXT NOT NULL
    )""",
    "observations": """CREATE TABLE observations (
        id TEXT PRIMARY KEY NOT NULL,
        record TEXT NOT NULL
    )""",
    "tasks": """CREATE TABLE tasks (
        id TEXT PRIMARY KEY NOT NULL,
        task_key TEXT UNIQUE NOT NULL,
        input TEXT NOT NULL,
        input_hash TEXT NOT NULL,
        state TEXT NOT NULL CHECK(state IN ('pending','completed')),
        observation_id TEXT REFERENCES observations(id),
        CHECK((state='pending' AND observation_id IS NULL)
            OR (state='completed' AND observation_id IS NOT NULL))
    )""",
}


class StorageError(ValueError):
    """Stable error code; does not echo record contents or local filenames."""


def _fail(code):
    raise StorageError(code) from None


@dataclass(frozen=True, slots=True)
class TaskState:
    id: str
    task_key: str
    state: str
    observation_id: str | None


@dataclass(frozen=True, slots=True)
class Snapshot:
    tasks: tuple[TaskState, ...]
    observations: tuple[ObservationRecord, ...]


def _label(value):
    if type(value) is not str or re.fullmatch(FIXTURE_PATTERN, value) is None:
        _fail("invalid_fixture_key")
    return value


def _private(path, directory=False):
    """Trust only local owner-controlled directories/files, not symlinks."""
    try:
        info = path.lstat()
    except OSError:
        _fail("unsafe_workspace")
    valid_type = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)
    if (not valid_type or info.st_uid != os.getuid() or info.st_mode & 0o077
            or (not directory and info.st_nlink != 1)):
        _fail("unsafe_workspace")


def _prepare(root, project):
    # Root must already exist and be private. Ancestors beyond this explicitly
    # selected root are trusted; hostile same-UID filesystem races are excluded.
    try:
        root = Path(root)
        _private(root, directory=True)
        workspace = root.resolve(strict=True) / project
        try:
            workspace.mkdir(mode=0o700)
        except FileExistsError:
            pass
        _private(workspace, directory=True)
        database = workspace / DB_NAME
        try:
            fd = os.open(database, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        _private(database)
        for suffix in ("-journal", "-wal", "-shm"):
            sidecar = database.with_name(database.name + suffix)
            if sidecar.exists() or sidecar.is_symlink():
                _private(sidecar)
                if suffix != "-journal":
                    _fail("unsupported_journal")
        return database
    except (OSError, TypeError, ValueError, RuntimeError) as exc:
        if isinstance(exc, StorageError):
            raise
        _fail("unsafe_workspace")


def _digest(text):
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def _task_id(project, key):
    material = json.dumps({"identity_version": 1, "project": project, "task_key": key},
                          sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return "task_" + _digest(material)


def _record(text, project):
    try:
        record = parse_record(text)
        canonical = encode_record(record)
    except ObservationError:
        _fail("invalid_record")
    if record.project_key != project:
        _fail("project_mismatch")
    return record, canonical


def _classifications(record):
    return (record.sensitivity, record.asset.sensitivity,
            record.observation.sensitivity, record.provenance.evidence.sensitivity)


def _dominates(left, right):
    return all(SENSITIVITIES.index(a) >= SENSITIVITIES.index(b)
               for a, b in zip(_classifications(left), _classifications(right)))


def _merge(left, right):
    """Merge only the same semantic record; preserve stricter labels per field."""
    a, b = json.loads(encode_record(left)), json.loads(encode_record(right))
    for x, y in ((a, b), (a["asset"], b["asset"]), (a["observation"], b["observation"]),
                 (a["provenance"]["evidence"], b["provenance"]["evidence"])):
        x["sensitivity"] = y["sensitivity"] = max(
            (x["sensitivity"], y["sensitivity"]), key=SENSITIVITIES.index)
    if a != b:
        _fail("semantic_conflict")
    return parse_record(json.dumps(a))


class ProjectStore:
    """Single-project synthetic queue; atomic fixture commit, no execution hooks.

    Open with an existing, trusted private root and a synthetic project key.
    No data is transmitted or interpreted as executable content.
    """

    def __init__(self, root, project_key):
        self._project_key = _label(project_key)
        self._path = _prepare(root, self.project_key)
        self._conn = None
        try:
            self._conn = sqlite3.connect(str(self.path), isolation_level=None, timeout=5)
            self._conn.execute("PRAGMA trusted_schema=OFF")
            self._conn.execute("PRAGMA foreign_keys=ON")
            self._conn.execute("PRAGMA synchronous=FULL")
            with self._transaction():
                self._initialize()
                self._snapshot()
        except BaseException as exc:
            self.close()
            if isinstance(exc, sqlite3.Error):
                _fail("sqlite_error")
            raise

    @property
    def project_key(self):
        return self._project_key

    @property
    def path(self):
        return self._path

    def __enter__(self):
        self._ensure_open()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    def close(self):
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def _ensure_open(self):
        if self._conn is None:
            _fail("store_closed")

    @contextmanager
    def _transaction(self):
        self._ensure_open()
        try:
            self._conn.execute("BEGIN IMMEDIATE")
            yield
            self._conn.execute("COMMIT")
        except BaseException as exc:
            if self._conn.in_transaction:
                self._conn.execute("ROLLBACK")
            if isinstance(exc, sqlite3.Error):
                _fail("sqlite_error")
            raise

    def _initialize(self):
        conn = self._conn
        if conn.execute("PRAGMA journal_mode").fetchone()[0] != "delete":
            _fail("unsupported_journal")
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        application = conn.execute("PRAGMA application_id").fetchone()[0]
        entries = dict(conn.execute(
            "SELECT name, sql FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%'"))
        if version == 0 and application == 0 and not entries:
            for ddl in _DDL.values():
                conn.execute(ddl)
            conn.execute("INSERT INTO workspace VALUES (1, ?)", (self.project_key,))
            conn.execute(f"PRAGMA application_id={APPLICATION_ID}")
            conn.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        elif version != SCHEMA_VERSION or application != APPLICATION_ID:
            _fail("unsupported_store_version")
        elif entries != _DDL:
            _fail("invalid_store_schema")
        rows = conn.execute("SELECT singleton, project_key FROM workspace").fetchall()
        if rows != [(1, self.project_key)]:
            _fail("project_mismatch")
        if conn.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            _fail("store_integrity")

    def _bounds(self):
        conn = self._conn
        for table, column in (("tasks", "input"), ("observations", "record")):
            if conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] > MAX_TASKS:
                _fail("store_limit")
            if conn.execute(f"SELECT 1 FROM {table} WHERE length({column})>? LIMIT 1",
                            (MAX_RECORD_CHARS,)).fetchone():
                _fail("store_limit")

    def _snapshot(self):
        self._bounds()
        conn = self._conn
        if conn.execute("SELECT singleton, project_key FROM workspace").fetchall() != [(1, self.project_key)]:
            _fail("project_mismatch")
        records = {}
        for identity, text in conn.execute("SELECT id, record FROM observations ORDER BY id"):
            record, canonical = _record(text, self.project_key)
            if identity != record.observation.id or text != canonical:
                _fail("stored_record_mismatch")
            records[identity] = record
        tasks = []
        referenced = set()
        for identity, key, text, digest, state, obs_id in conn.execute(
                "SELECT id, task_key, input, input_hash, state, observation_id FROM tasks ORDER BY id"):
            _label(key)
            record, canonical = _record(text, self.project_key)
            if identity != _task_id(self.project_key, key) or text != canonical or digest != _digest(canonical):
                _fail("stored_task_mismatch")
            if state == "completed":
                if obs_id != record.observation.id or obs_id not in records:
                    _fail("stored_task_mismatch")
                merged = _merge(records[obs_id], record)
                if merged != records[obs_id] or not _dominates(records[obs_id], record):
                    _fail("stored_classification_mismatch")
                referenced.add(obs_id)
            elif state != "pending" or obs_id is not None:
                _fail("stored_task_mismatch")
            tasks.append(TaskState(identity, key, state, obs_id))
        if referenced != set(records):
            _fail("orphan_observation")
        return Snapshot(tuple(tasks), tuple(records.values()))

    def snapshot(self):
        """Return validated records in deterministic ID order from one transaction."""
        with self._transaction():
            return self._snapshot()

    def stage(self, task_key, record_text):
        """Stage one v2 fixture. Replaying same task key/input is idempotent."""
        self._ensure_open()
        key = _label(task_key)
        _, canonical = _record(record_text, self.project_key)
        identity, digest = _task_id(self.project_key, key), _digest(canonical)
        with self._transaction():
            self._snapshot()
            row = self._conn.execute(
                "SELECT input, input_hash FROM tasks WHERE id=?", (identity,)).fetchone()
            if row is not None:
                if row != (canonical, digest):
                    _fail("task_input_conflict")
                return identity
            if self._conn.execute("SELECT count(*) FROM tasks").fetchone()[0] >= MAX_TASKS:
                _fail("store_limit")
            self._conn.execute("INSERT INTO tasks VALUES (?,?,?,?,?,NULL)",
                               (identity, key, canonical, digest, "pending"))
        return identity

    def _upsert_observation(self, record):
        identity = record.observation.id
        row = self._conn.execute("SELECT record FROM observations WHERE id=?", (identity,)).fetchone()
        if row is None:
            self._conn.execute("INSERT INTO observations VALUES (?,?)",
                               (identity, encode_record(record)))
        else:
            current, _ = _record(row[0], self.project_key)
            merged = _merge(current, record)
            if merged != current:
                self._conn.execute("UPDATE observations SET record=? WHERE id=?",
                                   (encode_record(merged), identity))

    def process_next(self):
        """Commit one pending synthetic record or return None; never dispatch."""
        with self._transaction():
            self._snapshot()
            row = self._conn.execute(
                "SELECT id, task_key, input FROM tasks WHERE state='pending' ORDER BY id LIMIT 1").fetchone()
            if row is None:
                return None
            identity, key, text = row
            record, _ = _record(text, self.project_key)
            self._upsert_observation(record)
            cursor = self._conn.execute(
                "UPDATE tasks SET state='completed', observation_id=? WHERE id=? AND state='pending'",
                (record.observation.id, identity))
            if cursor.rowcount != 1:
                _fail("task_state_conflict")
            return TaskState(identity, key, "completed", record.observation.id)
