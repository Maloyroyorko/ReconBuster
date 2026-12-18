# M22 — PDF reports and dashboard (controlled fixtures)

**Owner:** Maloy Roy Orko — Web Security Insights

`fixture_reporting.render(raw, *, project_key, mode, as_of)` validates the
input through M21's fixed fictional bundle builder. It accepts only the
two existing reviewed project catalogs and valid subsets. It does not
accept arbitrary report content, real reconnaissance data, external
files, untrusted PDFs or HTML, or live assessment tasks.

Accepted output is immutable: a summary, one-page A4 PDF bytes and
standalone UTF-8 HTML dashboard bytes. Both display project label,
unique record count, distinct evidence count, redacted/not-supplied
record counts, record titles and individual evidence counts, semantic
SHA-256 of the validated M21 bundle, explicit offline and coverage
limitations, and the requested credit and MIT license. All counts are
derived from the actual deduplicated payload, not hard-coded. Empty
valid datasets show zero and no supplied records. Input ordering and
duplicate replay do not change rendered bytes.

The coverage notice explicitly states not assessed: M20 graph data and
live checks are not included. No findings or vulnerability results are
asserted. No raw markers or other-project labels are emitted. The
HTML dashboard is static, monochrome, and contains no script, external
resource, form or network dependency. The PDF uses standard built-in
PDF fonts and a bounded fixed layout; its minimal writer avoids adding
dependencies to the pinned Kali fixture. It has no links or actions.

## Local example

Run from repository root. Outputs are for review only and should not be
committed as assessment results.

```python
from pathlib import Path
import sys

sys.path.insert(0, "src")
from reconbuster import fixture_reporting

raw = Path("tests/fixtures/exports/alpha.json").read_bytes()
result = fixture_reporting.render(
    raw, project_key="fixture-project-alpha", mode="offline_fixture",
    as_of="2026-01-02T00:00:00Z",
)
assert result.status == "accepted"
Path("fixture-report.pdf").write_bytes(result.pdf)
Path("fixture-dashboard.html").write_bytes(result.dashboard)
```

The two full golden datasets each contain two unique records, three
distinct evidence records, one redacted record and one not-supplied
record. PDF rendering/opening was validated locally with Poppler; the
HTML markup is checked in regression tests. Local graphical browser
rendering could not be verified because Chromium was unavailable.
No interactive dashboard, general report engine or M23 work is included.
