"""M21 fixed fictional per-project redacted vault tests."""
from dataclasses import FrozenInstanceError
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from reconbuster import fixture_vault as vault

P="fixture-project-alpha"
Q="fixture-project-beta"
NOW="2026-01-02T00:00:00Z"
A=(ROOT/"tests/fixtures/exports/alpha.json").read_bytes()
B=(ROOT/"tests/fixtures/exports/beta.json").read_bytes()


def envelope(rows=(),**changes):
    d=dict(version=1,mode=vault.MODE,project_key=P,records=list(rows))
    d.update(changes)
    return json.dumps(d).encode()


def row(raw=A,i=0,**changes):
    r=json.loads(raw)["records"][i]
    r.update(changes)
    return r


def build(raw=A,**changes):
    opts=dict(project_key=P,mode=vault.MODE,as_of=NOW)
    opts.update(changes)
    return vault.build(raw,**opts)


def publish(root,raw=A,**changes):
    opts=dict(project_key=P,mode=vault.MODE,as_of=NOW)
    opts.update(changes)
    return vault.publish(root,raw,**opts)


class FixtureVault(unittest.TestCase):
    def reject(self,raw,reason,**changes):
        self.assertEqual(build(raw,**changes),vault.Export("rejected",reason))

    def test_fixture_counts(self):
        result=build()
        p=json.loads(result.data)["payload"]
        self.assertEqual((result.status,len(p["records"]),len(p["evidence"]),result.duplicates),
                         ("accepted",2,3,1))

    def test_canonical_semantic_digest(self):
        result=build()
        doc=json.loads(result.data)
        expected=hashlib.sha256(json.dumps(doc["payload"],sort_keys=True,ensure_ascii=True,
                                           separators=(",",":")).encode("ascii")).hexdigest()
        self.assertEqual(result.checksum,expected)
        self.assertEqual(doc["semantic_sha256"],expected)

    def test_order_and_duplicate_replay_reproducibility(self):
        rows=json.loads(A)["records"]
        a=build()
        for variation in (list(reversed(rows)),rows[:-1],rows+rows):
            b=build(envelope(variation))
            self.assertEqual((b.data,b.checksum),(a.data,a.checksum))

    def test_evidence_change_changes_checksum(self):
        a=build(envelope([row()]))
        b=build(envelope([row(observed_at=NOW)]))
        self.assertNotEqual(a.checksum,b.checksum)

    def test_project_isolation(self):
        a=build()
        b=build(B,project_key=Q)
        self.assertNotEqual(a.checksum,b.checksum)
        pa,pb=(json.loads(x.data)["payload"] for x in (a,b))
        self.assertEqual((pa["project_key"],pb["project_key"]),(P,Q))
        self.assertTrue({x["id"] for x in pa["records"]}.isdisjoint(x["id"] for x in pb["records"]))
        self.assertNotIn(b"fixture-beta",a.data)
        self.assertNotIn(b"fixture-alpha",b.data)

    def test_evidence_integrity(self):
        p=json.loads(build().data)["payload"]
        e={x["id"]:x for x in p["evidence"]}
        self.assertEqual({i for r in p["records"] for i in r["evidence_ids"]},set(e))
        for r in p["records"]:
            self.assertTrue(all(e[i]["record_id"]==r["id"] for i in r["evidence_ids"]))

    def test_redaction_and_no_authorization(self):
        r=build()
        self.assertNotIn(row()["marker"].encode(),r.data)
        self.assertNotIn(b'"marker"',r.data)
        p=json.loads(r.data)["payload"]
        self.assertEqual({x["value_status"] for x in p["records"]},{"redacted","not_supplied"})
        self.assertTrue(all(x["authorization"]=="not_authorized" for x in p["records"]))

    def test_marker_not_in_identity_or_checksum_input(self):
        original=vault._canonical
        captured=[]
        def checked(value):
            captured.append(repr(value))
            return original(value)
        with patch.object(vault,"_canonical",side_effect=checked):
            self.assertEqual(build().status,"accepted")
        self.assertTrue(all(row()["marker"] not in text for text in captured))

    def test_mixed_foreign_project_rejected(self):
        self.reject(envelope([row(),row(B)]),"project_mismatch")
        self.reject(B,"context_mismatch")
        self.reject(envelope([row(B,project_key=P)]),"unapproved_specimen")

    def test_unapproved_metadata_and_value(self):
        for changes in ({"label":"fixture-other"},{"title":"arbitrary"},{"marker":"arbitrary"},
                        {"source_ref":"fixture-beta-one"},{"marker":None}):
            self.reject(envelope([row(**changes)]),"unapproved_specimen")

    def test_metadata_types(self):
        for field in ("label","title","source_ref","marker"):
            self.reject(envelope([row(**{field:True})]),"invalid_metadata")

    def test_mode_project_version(self):
        self.reject(A,"offline_fixture_required",mode="live")
        for project in ("../x","https://example.com/","fixture-other"):
            self.reject(A,"unknown_project",project_key=project)
        for version in (True,2,"1"):
            self.reject(envelope(version=version),"unsupported_version")
        self.reject(envelope(mode="live"),"context_mismatch")

    def test_exact_schema(self):
        self.reject(envelope(extra=True),"invalid_fields")
        self.reject(envelope([row(extra=True)]),"invalid_fields")
        self.reject(envelope([None]),"invalid_fields")

    def test_timestamp(self):
        for value in ("2026-02-30T00:00:00Z","2026-01-01",None):
            self.reject(envelope([row(observed_at=value)]),"invalid_timestamp")
        self.reject(envelope([row(observed_at="2026-01-03T00:00:00Z")]),"future_timestamp")

    def test_duplicate_bad_json(self):
        self.reject(b'{"version":1,"version":1}',"duplicate_field")
        for raw in (b"{",b"\xff",b'{"x":NaN}'):
            self.reject(raw,"invalid_json")
        deep=build(b"["*2000+b"]"*2000)
        self.assertEqual(deep.status,"rejected")
        self.assertIn(deep.reason,("invalid_json","invalid_fields"))

    def test_bounds_and_empty(self):
        self.reject(b" "*(vault.MAX_BYTES+1),"input_limit")
        self.reject(envelope([row()]*(vault.MAX_RECORDS+1)),"record_limit")
        self.assertEqual(json.loads(build(envelope()).data)["payload"]["records"],[])

    def test_atomic_rejection(self):
        self.reject(envelope([row(),row(marker="arbitrary private input")]),"unapproved_specimen")

    def test_publish_two_projects_private_files(self):
        with tempfile.TemporaryDirectory() as root:
            a=publish(root)
            b=publish(root,B,project_key=Q)
            self.assertEqual((a.status,b.status),("accepted","accepted"))
            for project,result in ((P,a),(Q,b)):
                d=Path(root)/project
                self.assertEqual(d.stat().st_mode & 0o777,0o700)
                f=d/vault.FILENAME
                self.assertEqual(f.stat().st_mode & 0o777,0o600)
                self.assertEqual(f.read_bytes(),result.data)
                self.assertEqual(list(d.iterdir()),[f])

    def test_publish_idempotent_replay(self):
        with tempfile.TemporaryDirectory() as root:
            a=publish(root)
            b=publish(root,envelope(list(reversed(json.loads(A)["records"]))))
            self.assertEqual(a.data,b.data)
            self.assertEqual(b.status,"accepted")

    def test_conflicting_existing_bundle_not_overwritten(self):
        with tempfile.TemporaryDirectory() as root:
            a=publish(root)
            b=publish(root,envelope([row()]))
            self.assertEqual(b,vault.Export("rejected","vault_conflict"))
            self.assertEqual((Path(root)/P/vault.FILENAME).read_bytes(),a.data)

    def test_tampered_bundle_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            publish(root)
            f=Path(root)/P/vault.FILENAME
            f.write_bytes(b"tampered")
            self.assertEqual(publish(root),vault.Export("rejected","vault_conflict"))
            self.assertEqual(f.read_bytes(),b"tampered")

    def test_reject_insecure_root(self):
        with tempfile.TemporaryDirectory() as root:
            os.chmod(root,0o755)
            self.assertEqual(publish(root),vault.Export("rejected","unsafe_vault"))

    def test_reject_project_symlink(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as other:
            (Path(root)/P).symlink_to(other,target_is_directory=True)
            self.assertEqual(publish(root),vault.Export("rejected","unsafe_vault"))
            self.assertEqual(list(Path(other).iterdir()),[])

    def test_reject_file_symlink_and_hardlink(self):
        with tempfile.TemporaryDirectory() as root:
            d=Path(root)/P
            d.mkdir(mode=0o700)
            target=Path(root)/"other"
            target.write_bytes(build().data)
            target.chmod(0o600)
            f=d/vault.FILENAME
            f.symlink_to(target)
            self.assertEqual(publish(root),vault.Export("rejected","unsafe_vault"))
            f.unlink()
            os.link(target,f)
            self.assertEqual(publish(root),vault.Export("rejected","unsafe_vault"))

    def test_reject_world_readable_file(self):
        with tempfile.TemporaryDirectory() as root:
            publish(root)
            (Path(root)/P/vault.FILENAME).chmod(0o644)
            self.assertEqual(publish(root),vault.Export("rejected","unsafe_vault"))

    def test_invalid_publish_creates_no_project(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(publish(root,B),vault.Export("rejected","context_mismatch"))
            self.assertEqual(list(Path(root).iterdir()),[])

    def test_no_network_execution_or_file_reads_in_build(self):
        with patch("socket.socket",side_effect=AssertionError), \
             patch("socket.getaddrinfo",side_effect=AssertionError), \
             patch("subprocess.Popen",side_effect=AssertionError), \
             patch("builtins.open",side_effect=AssertionError), \
             patch("builtins.eval",side_effect=AssertionError), \
             patch("builtins.exec",side_effect=AssertionError):
            self.assertEqual(build().status,"accepted")

    def test_immutable_result(self):
        with self.assertRaises(FrozenInstanceError):
            build().checksum="changed"
