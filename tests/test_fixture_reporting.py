"""M22 controlled fixture summary and static rendering tests."""
from dataclasses import FrozenInstanceError
import json
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch
from html.parser import HTMLParser

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from reconbuster import fixture_reporting as report, fixture_vault as vault

P="fixture-project-alpha"
Q="fixture-project-beta"
NOW="2026-01-02T00:00:00Z"
A=(ROOT/"tests/fixtures/exports/alpha.json").read_bytes()
B=(ROOT/"tests/fixtures/exports/beta.json").read_bytes()


def render(raw=A,**changes):
    opts=dict(project_key=P,mode=vault.MODE,as_of=NOW)
    opts.update(changes)
    return report.render(raw,**opts)


def rows_sample(rows):
    doc=json.loads(A)
    doc["records"]=rows
    return json.dumps(doc).encode()


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags=[]
        self.text=[]
    def handle_starttag(self,tag,attrs):
        self.tags.append((tag,dict(attrs)))
    def handle_data(self,data):
        self.text.append(data)


class FixtureReporting(unittest.TestCase):
    def test_both_projects_reconcile_to_bundle(self):
        for raw,project in ((A,P),(B,Q)):
            r=render(raw,project_key=project)
            b=vault.build(raw,project_key=project,mode=vault.MODE,as_of=NOW)
            payload=json.loads(b.data)["payload"]
            s=r.summary
            self.assertEqual((r.status,s.project,s.checksum),("accepted",project,b.checksum))
            self.assertEqual((s.records,s.evidence),(len(payload["records"]),len(payload["evidence"])))
            self.assertEqual((s.redacted,s.not_supplied),(1,1))
            self.assertEqual(sum(row[2] for row in s.rows),s.evidence)

    def test_subset_reconciles(self):
        r=render(rows_sample([json.loads(A)["records"][0]]))
        self.assertEqual((r.summary.records,r.summary.evidence,r.summary.redacted,r.summary.not_supplied),(1,1,1,0))
        self.assertIn(b"fixture-title-alpha",r.pdf)

    def test_empty_reconciles(self):
        r=render(rows_sample([]))
        self.assertEqual((r.summary.records,r.summary.evidence,r.summary.redacted,r.summary.not_supplied),(0,0,0,0))
        self.assertIn(b"No records supplied",r.pdf)
        self.assertIn(b"No records supplied",r.dashboard)

    def test_reorder_and_duplicate_replay_bytes(self):
        rows=json.loads(A)["records"]
        a=render()
        for variant in (rows[::-1],rows[:-1],rows+rows):
            self.assertEqual(render(rows_sample(variant)),a)

    def test_semantic_change_changes_reports(self):
        self.assertNotEqual(render(rows_sample([])).pdf,render().pdf)

    def test_no_other_project_or_marker(self):
        for raw,project,other in ((A,P,b"fixture-beta"),(B,Q,b"fixture-alpha")):
            r=render(raw,project_key=project)
            for data in (r.pdf,r.dashboard):
                self.assertNotIn(other,data)
                for row in json.loads(raw)["records"]:
                    if row["marker"]:
                        self.assertNotIn(row["marker"].encode(),data)

    def test_coverage_and_credit_visible(self):
        r=render()
        self.assertIn(report.CREDIT.encode(),r.dashboard)
        self.assertIn(b"Maloy Roy Orko",r.pdf)
        self.assertIn(b"Web Security Insights",r.pdf)
        for phrase in (b"OFFLINE FIXTURE ONLY",b"Coverage: not assessed",b"No live assessment"):
            self.assertIn(phrase,r.pdf)
            self.assertIn(phrase,r.dashboard)

    def test_checksum_in_both_formats(self):
        r=render()
        for data in (r.pdf,r.dashboard):
            self.assertIn(r.summary.checksum.encode(),data)

    def test_pdf_xref_and_stream_length(self):
        pdf=render().pdf
        self.assertTrue(pdf.startswith(b"%PDF-1.4"))
        self.assertTrue(pdf.endswith(b"%%EOF\n"))
        xref=int(re.search(rb"startxref\n(\d+)\n",pdf).group(1))
        self.assertEqual(pdf[xref:xref+4],b"xref")
        lines=pdf[xref:].splitlines()
        for n,line in enumerate(lines[3:10],1):
            offset=int(line[:10])
            self.assertTrue(pdf[offset:].startswith(f"{n} 0 obj\n".encode()))
        match=re.search(rb"/Length (\d+) >>\nstream\n(.*?)endstream",pdf,re.S)
        self.assertEqual(int(match.group(1)),len(match.group(2)))
        self.assertIn(b"/Count 1",pdf)

    def test_pdf_no_actions_or_external_links(self):
        pdf=render().pdf
        for token in (b"/JavaScript",b"/OpenAction",b"/URI",b"/Launch",b"/EmbeddedFile"):
            self.assertNotIn(token,pdf)

    def test_dashboard_static_and_no_links(self):
        parser=Tags()
        parser.feed(render().dashboard.decode())
        forbidden={"script","iframe","object","link","a","form","img"}
        self.assertFalse(forbidden & {tag for tag,_ in parser.tags})
        self.assertTrue(all(not any(k.startswith("on") or k in ("src","href") for k in attrs)
                            for _,attrs in parser.tags))
        self.assertIn("Record inventory",parser.text)

    def test_dashboard_monochrome(self):
        html=render().dashboard
        self.assertIn(b"background:black;color:white",html)
        self.assertIn(b"background:white;color:black",html)

    def test_invalid_or_cross_project_fails_closed(self):
        self.assertEqual(render(B),report.Report("rejected","context_mismatch"))
        self.assertEqual(render(A,mode="live"),report.Report("rejected","offline_fixture_required"))
        self.assertEqual(render(b"{"),report.Report("rejected","invalid_json"))

    def test_no_network_files_or_execution(self):
        with patch("socket.socket",side_effect=AssertionError), \
             patch("socket.getaddrinfo",side_effect=AssertionError), \
             patch("subprocess.Popen",side_effect=AssertionError), \
             patch("builtins.open",side_effect=AssertionError), \
             patch("builtins.eval",side_effect=AssertionError), \
             patch("builtins.exec",side_effect=AssertionError):
            self.assertEqual(render().status,"accepted")

    def test_immutable_summary(self):
        with self.assertRaises(FrozenInstanceError):
            render().summary.records=99
