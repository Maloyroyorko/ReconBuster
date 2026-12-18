"""M22: static, monochrome reports from the fixed M21 fictional corpus."""
from dataclasses import dataclass
from html import escape
import json

from . import fixture_vault

CREDIT = "Maloy Roy Orko — Web Security Insights"
LIMIT = "Controlled offline fixtures only. No live assessment or vulnerability verification."
COVERAGE = "Coverage: not assessed. No live checks or M20 graph data included."


@dataclass(frozen=True, slots=True)
class Summary:
    project: str
    checksum: str
    records: int
    evidence: int
    redacted: int
    not_supplied: int
    rows: tuple[tuple[str, str, int], ...]


@dataclass(frozen=True, slots=True)
class Report:
    status: str
    reason: str
    summary: Summary | None = None
    pdf: bytes = b""
    dashboard: bytes = b""


def _summarize(bundle):
    payload = json.loads(bundle.data)["payload"]
    records = payload["records"]
    return Summary(payload["project_key"], bundle.checksum, len(records), len(payload["evidence"]),
                   sum(r["value_status"] == "redacted" for r in records),
                   sum(r["value_status"] == "not_supplied" for r in records),
                   tuple(sorted((r["title"], r["value_status"], len(r["evidence_ids"]))
                                for r in records)))


def _metrics(s):
    return (("Unique records", s.records), ("Evidence records", s.evidence),
            ("Redacted", s.redacted), ("Not supplied", s.not_supplied))


def _html(s):
    cards = "".join(f'<div class="metric"><strong>{v}</strong><span>{escape(k)}</span></div>'
                    for k, v in _metrics(s))
    rows = "".join(f"<tr><td>{escape(t)}</td><td>{escape(v)}</td><td>{n}</td></tr>"
                   for t, v, n in s.rows)
    if not rows:
        rows = '<tr><td colspan="3">No records supplied</td></tr>'
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ReconBuster | Fixture evidence report</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:white;color:black;font:16px/1.5 Arial,sans-serif}}
header{{background:black;color:white;padding:32px max(24px,calc((100% - 920px)/2))}}
header h1{{font-size:32px;line-height:1.1;margin:0 0 10px}}header p{{margin:0}}
main{{max-width:968px;margin:auto;padding:28px 24px}}h2{{font-size:20px;margin:28px 0 12px}}
.project{{font-size:22px;font-weight:bold;overflow-wrap:anywhere}}.notice{{border:2px solid black;padding:14px;margin:18px 0}}
.metrics{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px}}
.metric{{border:1px solid black;padding:16px;display:flex;flex-direction:column}}.metric strong{{font-size:32px;line-height:1}}
table{{width:100%;border-collapse:collapse;table-layout:fixed}}th,td{{text-align:left;border-bottom:1px solid black;padding:10px;overflow-wrap:anywhere}}th{{background:black;color:white}}
code{{overflow-wrap:anywhere}}footer{{border-top:2px solid black;margin-top:36px;padding-top:12px}}
@media print{{main{{padding:12px}}}}
</style></head><body>
<header><h1>ReconBuster</h1><p>Fixture evidence report / M22</p></header>
<main><div class="project">{escape(s.project)}</div>
<div class="notice"><strong>OFFLINE FIXTURE ONLY</strong><div>{escape(LIMIT)}</div><div>{escape(COVERAGE)}</div></div>
<div class="metrics">{cards}</div><h2>Record inventory</h2>
<table><thead><tr><th scope="col">Record</th><th scope="col">Value status</th><th scope="col">Evidence</th></tr></thead><tbody>{rows}</tbody></table>
<h2>Source bundle semantic SHA-256</h2><code>{s.checksum}</code>
<footer>{escape(CREDIT)}<br>MIT License | Static fixture dashboard</footer>
</main></body></html>""".encode("utf-8")


def _literal(text):
    # Built-in PDF WinAnsi fonts; escape all non-ASCII and delimiters.
    return b"".join(bytes([n]) if 32 <= n <= 126 and n not in (40, 41, 92)
                    else f"\\{n:03o}".encode("ascii") for n in text.encode("cp1252"))


def _pdf(s):
    # Minimal one-page PDF with standard fonts, no third-party dependencies
    # or interactive PDF actions; fixed fixture catalog limits rows to two.
    ops = []
    def box(x, y, w, h, fill=False):
        ops.append(f"0 G 0 g {x} {y} {w} {h} re {'f' if fill else 'S'}".encode())
    def word(x, y, size, value, font="F1", white=False):
        color = "1" if white else "0"
        ops.append(f"BT /{font} {size} Tf {color} g 1 0 0 1 {x} {y} Tm (".encode()
                   + _literal(value) + b") Tj ET")
    box(0, 676, 595, 166, True)
    word(40, 790, 30, "ReconBuster", "F2", True)
    word(40, 758, 16, "Fixture evidence report / M22", "F1", True)
    word(40, 715, 14, s.project, "F2", True)
    box(40, 595, 515, 64)
    word(51, 639, 12, "OFFLINE FIXTURE ONLY", "F2")
    word(51, 621, 10, LIMIT)
    word(51, 605, 10, COVERAGE)
    for i, (label, value) in enumerate(_metrics(s)):
        x = 40 + i * 131
        box(x, 502, 122, 73)
        word(x+10, 541, 26, str(value), "F2")
        word(x+10, 515, 11, label)
    word(40, 468, 17, "Record inventory", "F2")
    box(40, 425, 515, 29, True)
    for x, label in ((51, "Record"), (285, "Value status"), (470, "Evidence")):
        word(x, 435, 11, label, "F2", True)
    for i, (title, status, count) in enumerate(s.rows):
        y = 402 - i*33
        word(51, y, 11, title)
        word(285, y, 11, status)
        word(470, y, 11, str(count))
        ops.append(f"0 G 40 {y-10} m 555 {y-10} l S".encode())
    if not s.rows:
        word(51, 402, 11, "No records supplied")
    word(40, 312, 15, "Source bundle semantic SHA-256", "F2")
    word(40, 290, 10, s.checksum, "F3")
    word(40, 255, 11, "The checksum identifies the redacted fixture dataset, not a signature.")
    ops.append(b"0 G 40 83 m 555 83 l S")
    word(40, 61, 11, CREDIT, "F2")
    word(40, 43, 10, "MIT License | Offline fixture report")
    word(526, 43, 10, "1 / 1")
    stream = b"\n".join(ops) + b"\n"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R /F2 5 0 R /F3 6 0 R >> >> /Contents 7 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"endstream",
    ]
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for i, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out.extend(f"{i} 0 obj\n".encode()+obj+b"\nendobj\n")
    xref = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        out.extend(f"{offset:010d} 00000 n \n".encode())
    out.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return bytes(out)


def render(raw, *, project_key, mode, as_of):
    """Validate through M21 first; accept no untrusted PDF or HTML content."""
    bundle = fixture_vault.build(raw, project_key=project_key, mode=mode, as_of=as_of)
    if bundle.status != "accepted":
        return Report("rejected", bundle.reason)
    summary = _summarize(bundle)
    return Report("accepted", "fixture_report", summary, _pdf(summary), _html(summary))
