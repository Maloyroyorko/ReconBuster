"""M09 synthetic provider replay and bounded request accounting tests."""

from dataclasses import FrozenInstanceError
import contextlib
import io
import json
import logging
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from reconbuster import providers as p, observation as m, storage, adapters

PID = "fixture-provider-metadata"
COVER = "fixture-provider-coverage"
P = "fixture-project-alpha"
Q = "fixture-project-beta"
NOW = "2026-01-03T03:04:05Z"
LEGACY = (ROOT / "tests/fixtures/observations/legacy-v1.json").read_text()
REPLAY = (ROOT / "tests/fixtures/providers/metadata.json").read_bytes()


def record(provider=PID, project=P, asset="fixture-asset-one", kind="metadata",
           observed="2026-01-02T03:04:05Z", collected="2026-01-02T04:05:06Z",
           sensitivity="internal"):
    d = json.loads(LEGACY)
    d["project_key"] = project
    d["sensitivity"] = sensitivity
    d["asset"]["key"] = asset
    d["observation"].update(kind=kind, observed_at=observed)
    d["provenance"].update(source_ref=provider, collected_at=collected)
    return m.encode_record(m.migrate_record(json.dumps(d)))


def envelope(records=(), **fields):
    d = {"version": 1, "provider_id": PID, "mode": p.MODE, "project_key": P,
         "status": "ok", "records": list(records)}
    d.update(fields)
    return json.dumps(d).encode()


def replay(responses=(REPLAY,), **context):
    kw = dict(provider_id=PID, project_key=P, mode=p.MODE, as_of=NOW,
              max_age_seconds=86400, quota=8, key_available=True,
              responses=responses)
    kw.update(context)
    return p.replay(**kw)


class ProviderReplay(unittest.TestCase):
    def test_catalog_fixed_and_matches_document(self):
        self.assertEqual(p.catalog(), json.loads((ROOT / "config/fixture-providers.json").read_text()))
        self.assertEqual(set(p.REGISTRY), {PID, COVER})
        self.assertTrue(all(x.capability_id in adapters.REGISTRY for x in p.REGISTRY.values()))
        with self.assertRaises(TypeError):
            p.REGISTRY[PID] = None
        with self.assertRaises(FrozenInstanceError):
            p.REGISTRY[PID].key_required = False

    def test_valid_golden_replay(self):
        result = replay()
        self.assertEqual((result.status, result.reason, result.used, result.remaining),
                         ("complete", "replay_complete", 1, 7))
        self.assertEqual(result.within_age, (m.parse_record(record()),))
        self.assertEqual(result.stale, ())
        self.assertEqual(result.batches, (p.Batch("accepted", "records_accepted", 1, 0, 0),))
        self.assertEqual(result, replay())

    def test_keyless_coverage_provider(self):
        response = envelope([record(provider=COVER, kind="coverage")], provider_id=COVER)
        result = replay((response,), provider_id=COVER, quota=4, key_available=False)
        self.assertEqual((result.status, result.used, len(result.within_age)), ("complete", 1, 1))

    def test_missing_key_blocks_before_consumption(self):
        result = replay((b"invalid",), key_available=False)
        self.assertEqual(result, p.Replay("blocked", "missing_key", remaining=8))

    def test_quota_zero_and_exhaustion(self):
        result = replay(quota=0)
        self.assertEqual(result, p.Replay("quota_exhausted", "request_budget_exhausted", remaining=0))
        result = replay((REPLAY, b"invalid"), quota=1)
        self.assertEqual((result.status, result.used, result.remaining, len(result.within_age)),
                         ("quota_exhausted", 1, 0, 1))
        self.assertEqual(replay(quota=1).status, "complete")

    def test_rate_limit_stops_without_retry(self):
        result = replay((REPLAY, envelope(status="rate_limited"), b"invalid"))
        self.assertEqual((result.status, result.reason, result.used, result.remaining),
                         ("rate_limited", "provider_rate_limited", 2, 6))
        self.assertEqual(result.batches[-1], p.Batch("rate_limited", "provider_rate_limited"))
        self.assertEqual(len(result.within_age), 1)

    def test_all_explicit_provider_failures(self):
        for status in ("unavailable", "auth_failed", "timeout", "error"):
            result = replay((envelope(status=status), REPLAY))
            self.assertEqual((result.status, result.reason, result.used, result.within_age),
                             ("failed", "provider_" + status, 1, ()))
            self.assertEqual(result.batches, (p.Batch("failed", "provider_" + status),))

    def test_empty_replay_and_empty_response(self):
        self.assertEqual(replay(()), p.Replay("complete", "replay_complete", remaining=8))
        result = replay((envelope(),))
        self.assertEqual(result.batches, (p.Batch("empty", "no_records"),))
        self.assertEqual(result.used, 1)

    def test_stale_boundary_preserves_temporal_status(self):
        fresh = record()
        old = record(asset="fixture-old", observed="2026-01-02T03:04:04Z")
        result = replay((envelope([fresh, old]),))
        self.assertEqual(result.within_age, (m.parse_record(fresh),))
        self.assertEqual(result.stale, (m.parse_record(old),))
        self.assertEqual(result.within_age[0].observation.temporal_status, "historical")
        self.assertEqual(result.batches[0], p.Batch("accepted", "records_accepted", 1, 1))

    def test_future_record_rejects_entire_batch(self):
        later = record(asset="fixture-later", observed=NOW, collected="2026-01-03T03:04:06Z")
        result = replay((envelope([record(), later]),))
        self.assertEqual((result.status, result.reason, result.within_age),
                         ("malformed", "future_record", ()))

    def test_duplicate_within_and_across_batches(self):
        current = record()
        pretty = json.dumps(json.loads(current), indent=2)
        result = replay((envelope([current, pretty]), envelope([current])))
        self.assertEqual(result.within_age, (m.parse_record(current),))
        self.assertEqual(result.batches, (p.Batch("accepted", "records_accepted", 1, 0, 1),
                                         p.Batch("duplicate_only", "duplicates_only", 0, 0, 1)))

    def test_stale_duplicate_count(self):
        result = replay((REPLAY, REPLAY), max_age_seconds=0)
        self.assertEqual(len(result.stale), 1)
        self.assertEqual(result.batches[1].duplicates, 1)
        self.assertEqual(result.within_age, ())

    def test_conflicting_classification_rolls_back_batch(self):
        current = record()
        changed = record(sensitivity="restricted")
        self.assertEqual(m.parse_record(current).observation.id, m.parse_record(changed).observation.id)
        other = record(asset="fixture-other")
        result = replay((REPLAY, envelope([other, changed]), envelope([other])))
        self.assertEqual((result.status, result.reason, result.used),
                         ("conflict", "duplicate_identity_conflict", 2))
        self.assertEqual(result.within_age, (m.parse_record(current),))
        self.assertEqual(result.batches[-1], p.Batch("conflict", "duplicate_identity_conflict"))
        self.assertEqual(replay((envelope([current, changed]),)).within_age, ())

    def test_deterministic_sorted_output(self):
        records = [record(asset=f"fixture-asset-{n}") for n in range(4)]
        a = replay((envelope(records),))
        b = replay((envelope(records[::-1]),))
        self.assertEqual(a, b)
        ids = [item.observation.id for item in a.within_age]
        self.assertEqual(ids, sorted(ids))

    def test_provider_provenance_and_m07_context_binding(self):
        for data, reason in ((record(provider=COVER), "provider_provenance_mismatch"),
                             (record(project=Q), "invalid_adapter_record"),
                             (record(kind="coverage"), "invalid_adapter_record"),
                             (LEGACY, "invalid_adapter_record"),
                             (3, "invalid_record")):
            result = replay((envelope([record(), data]),))
            self.assertEqual((result.status, result.reason, result.within_age), ("malformed", reason, ()))

    def test_record_identity_and_nested_duplicate_keys_rejected(self):
        d = json.loads(record())
        d["observation"]["id"] = "observation_" + "0" * 64
        for value in (json.dumps(d), '{"schema_version":2,"schema_version":2}'):
            self.assertEqual(replay((envelope([value]),)).reason, "invalid_adapter_record")

    def test_invalid_response_envelopes_consume_one_and_stop(self):
        cases = (b"", b"\xff", b"{} trailing", b'{"version":1,"version":1}', b'{"version":NaN}',
                 b"[" * 3000, b"[]", envelope(extra="raw-secret"), envelope(status="unknown"),
                 envelope(status="timeout", records=[record()]), envelope(version=True),
                 envelope(version=2), envelope(mode="public_provider"),
                 envelope(provider_id=COVER), envelope(project_key=Q), "not bytes")
        for raw in cases:
            result = replay((raw, REPLAY))
            self.assertEqual((result.status, result.used, result.within_age), ("malformed", 1, ()))

    def test_response_size_exact_limit(self):
        raw = envelope()
        padded = raw + b" " * (p.MAX_RESPONSE_BYTES - len(raw))
        self.assertEqual(replay((padded,)).status, "complete")
        self.assertEqual(replay((padded + b" ",)).reason, "response_limit")

    def test_record_count_and_size_limits(self):
        self.assertEqual(replay((envelope([record()] * p.MAX_RECORDS),)).batches[0].duplicates, p.MAX_RECORDS - 1)
        self.assertEqual(replay((envelope([record()] * (p.MAX_RECORDS + 1)),)).reason, "record_limit")
        self.assertEqual(replay((envelope([" " * (m.MAX_RECORD_CHARS + 1)]),)).reason, "record_size_limit")

    def test_replay_unique_record_budget(self):
        batches = [envelope([record(asset=f"fixture-asset-{n}") for n in range(i, i + 64)])
                   for i in range(0, p.MAX_REPLAY_RECORDS, 64)]
        result = replay(tuple(batches + [envelope([record(asset="fixture-extra")])]))
        self.assertEqual((result.status, result.reason, result.used, len(result.within_age)),
                         ("oversized", "replay_record_limit", 5, p.MAX_REPLAY_RECORDS))

    def test_invalid_context_and_settings_never_consume(self):
        for kw in ({"mode":"public_provider"}, {"provider_id":"real-service"},
                   {"project_key":"example.test"}, {"key_available":"secret"},
                   {"quota":True}, {"quota":9}, {"quota":-1}, {"max_age_seconds":True},
                   {"max_age_seconds":p.MAX_AGE_SECONDS + 1}, {"max_age_seconds":-1},
                   {"as_of":"now"}, {"responses":[]}, {"responses":(b"",) * 17}):
            result = replay(**kw)
            self.assertEqual((result.status, result.used, result.within_age), ("blocked", 0, ()))

    def test_no_raw_diagnostics_or_key_material_in_results_or_logs(self):
        marker = "RAW_KEY_MARKER"
        out, err, logs = io.StringIO(), io.StringIO(), io.StringIO()
        handler = logging.StreamHandler(logs)
        root = logging.getLogger()
        root.addHandler(handler)
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                result = replay((envelope(extra=marker),))
                blocked = replay(key_available=marker)
        finally:
            root.removeHandler(handler)
        self.assertNotIn(marker, repr(result) + repr(blocked))
        self.assertEqual(out.getvalue() + err.getvalue() + logs.getvalue(), "")

    def test_offline_no_socket_dns_subprocess_or_key_lookup(self):
        with patch.object(socket, "socket", side_effect=AssertionError), \
                patch.object(socket, "getaddrinfo", side_effect=AssertionError), \
                patch.object(subprocess, "Popen", side_effect=AssertionError), \
                patch("os.getenv", side_effect=AssertionError):
            self.assertEqual(replay().status, "complete")
            self.assertEqual(replay(key_available=False).reason, "missing_key")

    def test_m06_storage_compatibility_and_immutable_result(self):
        result = replay()
        with tempfile.TemporaryDirectory() as folder:
            with storage.ProjectStore(Path(folder), P) as store:
                record = result.within_age[0]
                task = store.stage("fixture-provider-task", m.encode_record(record))
                self.assertEqual(store.process_next().id, task)
                self.assertEqual(store.snapshot().observations, (record,))
        with self.assertRaises(FrozenInstanceError):
            result.status = "changed"


if __name__ == "__main__":
    unittest.main()
