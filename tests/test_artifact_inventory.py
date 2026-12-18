"""M15 fixed specimen artifact inventory tests."""
from dataclasses import FrozenInstanceError
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from reconbuster import artifact_inventory as artifact

P = "fixture-project-alpha"
NOW = "2026-01-02T00:00:00Z"
RAW = (ROOT / "tests/fixtures/artifacts/inventory.json").read_bytes()
ROWS = json.loads(RAW)["records"]


def row(**changes):
    r = dict(ROWS[0])
    r.update(changes)
    return r


def envelope(rows=(), **changes):
    data = dict(version=1, mode=artifact.MODE, project_key=P, records=list(rows))
    data.update(changes)
    return json.dumps(data).encode()


def run(raw=RAW, **changes):
    opts = dict(project_key=P, mode=artifact.MODE, as_of=NOW)
    opts.update(changes)
    return artifact.ingest(raw, **opts)


class ArtifactInventory(unittest.TestCase):
    def reject(self, raw, reason, **changes):
        self.assertEqual(run(raw, **changes), artifact.Inventory("rejected", reason))

    def test_fixture_counts(self):
        r = run()
        self.assertEqual((r.status,len(r.artifacts),len(r.evidence),r.duplicates),
                         ("accepted",3,5,1))

    def test_exact_hash_size_and_lines(self):
        r = run(envelope([row()])).artifacts[0]
        raw = row()["content"].encode("ascii")
        self.assertEqual(r.sha256,hashlib.sha256(raw).hexdigest())
        self.assertEqual(r.byte_length,len(raw))
        self.assertEqual(r.line_count,3)

    def test_comment_annotations_not_string_literals(self):
        r = run(envelope([row()])).artifacts[0]
        self.assertEqual(r.comment_labels,("fixture-note-alpha","fixture-block-alpha"))
        self.assertNotIn("fixture-not-a-comment",r.comment_labels)

    def test_text_is_not_javascript(self):
        r = run(envelope([ROWS[2]])).artifacts[0]
        self.assertEqual((r.media,r.comment_labels),("fixture-text",()))

    def test_second_script_annotations(self):
        r = run(envelope([ROWS[1]])).artifacts[0]
        self.assertEqual(r.comment_labels,("fixture-block-beta","fixture-note-beta"))

    def test_distinct_source_evidence_preserved(self):
        r = run(envelope([row(),row(source_fixture="fixture-guide"),
                          row(source_ref="fixture-review-two"),row(observed_at=NOW)]))
        self.assertEqual(len(r.artifacts),1)
        self.assertEqual(len(r.evidence),4)
        self.assertEqual({e.source_fixture for e in r.evidence},{"fixture-home","fixture-guide"})
        self.assertEqual({e.observed_at for e in r.evidence},{"2026-01-01T00:00:00Z",NOW})

    def test_duplicate_and_reverse_order(self):
        self.assertEqual(run(envelope(reversed(ROWS))),run())
        r=run(envelope([row(),row()]))
        self.assertEqual((len(r.artifacts),len(r.evidence),r.duplicates),(1,1,1))

    def test_project_bound_ids_same_content_hash(self):
        a=run(envelope([row()])).artifacts[0]
        b=run(envelope([row()],project_key="fixture-project-beta"),
              project_key="fixture-project-beta").artifacts[0]
        self.assertNotEqual(a.id,b.id)
        self.assertEqual(a.sha256,b.sha256)

    def test_no_authorization_or_raw_content(self):
        r=run()
        self.assertTrue(all(a.authorization=="not_authorized" for a in r.artifacts))
        self.assertNotIn("const label",repr(r))

    def test_unknown_artifact(self):
        self.reject(envelope([row(fixture_id="fixture-other")]),"unknown_fixture")

    def test_changed_content_rejected(self):
        for value in ("",row()["content"]+"\n",row()["content"].replace("\n","\r\n"),
                      "arbitrary text", "☃"):
            self.reject(envelope([row(content=value)]),"specimen_mismatch")

    def test_media_mismatch(self):
        self.reject(envelope([row(media="fixture-text")]),"specimen_mismatch")

    def test_source_must_be_approved(self):
        for source in ("fixture-about","https://example.test/","fixture-other"):
            self.reject(envelope([row(source_fixture=source)]),"unapproved_source")

    def test_invalid_metadata_types(self):
        for field in ("fixture_id","media","content","source_fixture"):
            self.reject(envelope([row(**{field:[]})]),"invalid_metadata")

    def test_exact_schema(self):
        self.reject(envelope([row(path="/script.js")]),"invalid_fields")
        self.reject(envelope([None]),"invalid_fields")
        self.reject(envelope([{}]),"invalid_fields")
        self.reject(envelope(other=1),"invalid_fields")

    def test_mode_version_and_context(self):
        self.reject(RAW,"offline_fixture_required",mode="live")
        self.reject(envelope(mode="live"),"context_mismatch")
        self.reject(envelope(project_key="fixture-project-beta"),"context_mismatch")
        for version in (True,2,"1"):
            self.reject(envelope(version=version),"unsupported_version")

    def test_timestamp_validation(self):
        for value in ("2026-02-30T00:00:00Z","2026-01-01",None):
            self.reject(envelope([row(observed_at=value)]),"invalid_timestamp")
        self.reject(envelope([row(observed_at="2026-01-03T00:00:00Z")]),"future_timestamp")

    def test_label_validation(self):
        self.reject(envelope([row(source_ref="arbitrary")]),"invalid_fixture_label")
        self.reject(RAW,"invalid_fixture_label",project_key="real")

    def test_duplicate_fields_and_bad_json(self):
        self.reject(b'{"mode":"offline_fixture","mode":"offline_fixture"}',"duplicate_field")
        for raw in (b"{",b"\xff",b'{"x":NaN}'):
            self.reject(raw,"invalid_json")
        deep=run(b"["*2000+b"]"*2000)
        self.assertEqual(deep.status,"rejected")
        self.assertIn(deep.reason,("invalid_json","invalid_fields"))

    def test_bounds_and_empty_inventory(self):
        self.reject(b" "*(artifact.MAX_BYTES+1),"input_limit")
        self.reject(envelope([row()]*(artifact.MAX_RECORDS+1)),"record_limit")
        self.assertEqual(run(envelope()),artifact.Inventory("accepted","fixture_inventory"))

    def test_atomic_rejection_no_input_echo(self):
        self.reject(envelope([row(),row(content="arbitrary private value")]),"specimen_mismatch")

    def test_no_network_files_or_script_execution(self):
        with patch("socket.socket",side_effect=AssertionError), \
             patch("socket.getaddrinfo",side_effect=AssertionError), \
             patch("subprocess.Popen",side_effect=AssertionError), \
             patch("builtins.open",side_effect=AssertionError), \
             patch("builtins.eval",side_effect=AssertionError), \
             patch("builtins.exec",side_effect=AssertionError):
            self.assertEqual(run().status,"accepted")

    def test_immutable_results(self):
        with self.assertRaises(FrozenInstanceError):
            run().artifacts[0].sha256="changed"
