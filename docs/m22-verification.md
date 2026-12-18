# M22 verification — PDF reports and dashboard

**Owner:** Maloy Roy Orko — Web Security Insights  
**Date:** 2026-12-18  
**Issue:** [#22](https://github.com/Maloyroyorko/ReconBuster/issues/22)  
**Implementation:** [d13d3c969fcf9dc2c70f6bca4d7b1e869c307f90](https://github.com/Maloyroyorko/ReconBuster/commit/d13d3c969fcf9dc2c70f6bca4d7b1e869c307f90)  
**Tree:** `563aa6c5081b9c67be1015d098cc8f7eccde8684`

## Acceptance checks

| Criterion | Result |
| --- | --- |
| Fixed M21 project input, bounded validated redacted data | Pass |
| Black-and-white branded PDFs and static HTML dashboard | Pass |
| Counts and source bundle semantic checksum reconcile; coverage limitations explicit | Pass |
| Both PDFs open and render in Poppler; visual inspection | Pass |
| Static HTML parse and count checks; no external resources or scripts | Pass (browser visual review unavailable) |
| Reproducible outputs, cross-project rejection and no live assessment claims | Pass |
| Six changed implementation blobs match local hashes | Pass |
| Local regression and both hosted workflows | Pass |

## Verification evidence

| Environment | Result | Evidence |
| --- | --- | --- |
| Local isolated Python regression | 460/460, 15 new | `python3 -I -B -m unittest discover -s tests -p 'test_*.py' -q` |
| Hosted repository baseline | 460/460 in 0.889s, 15 new | [Run 50312186944](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50312186944), job 155193023736 |
| Pinned Kali fixture | 460/460 in 0.554s, 15 new | [Run 50312187085](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50312187085), job 155193023148 |

Both hosted job logs showed all 15 new tests and successful regression
summaries. Kali inventory matches M03:
`f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4`.

Both golden reports reconciled to their M21 bundles: two records,
three evidence records, one redacted and one not supplied each. Both
PDFs opened as one A4 page (PDF 1.4); pdftoppm rendered both and visual
inspection confirmed readable layouts, credit and coverage notice.
Final bytes match inspected PDFs. pdftotext extracted the credit and
coverage labels. Both final HTML files parsed with lxml and displayed
the expected four metric values in markup and two table rows. Chromium
launch failed because its executable was unavailable; no graphical
dashboard rendering claim is made.

The [contract](fixture-reporting.md) covers only two fixed fictional M21
catalogs. No general-purpose live reporting, M20 graph integration,
interactive dashboard, or M23 work is present.
