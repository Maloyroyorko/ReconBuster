# M23 verification — 2026-12-19

Credit: Maloy Roy Orko — Web Security Insights.

Implementation commit: `bd8154f52a8559141a4ff67d4ade35db9effacb8`.
All five changed files' local Git blob hashes matched the fetched GitHub blobs.
The main ref matched the implementation commit before the ledger update.

| Acceptance criterion | Evidence |
| --- | --- |
| Positive, negative and review cases | 52 fixed cases: 9 eligible, 18 deny, 21 review, 2 accepted reports, 2 rejected reports |
| Scoped local lab | In-process mock sentinel; nine eligible-only dispatches per round; no listening server or actual transport |
| Classifier accuracy | 52/52 exact status and reason matches per round; 0 false accepts and 0 false rejects |
| Repeatability | Three identical rounds, 156 decisions, accepted report byte digests included |
| Prohibited calls | Zero prohibited side-effect attempts and zero prohibited mock dispatches in every round |
| Regression | 460 baseline tests, 464/464 after M23, including four benchmark tests |
| Hosted baseline | [Run 50476772160](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50476772160), job 155749834216, 464 passed |
| Pinned Kali | [Run 50476772209](https://github.com/Maloyroyorko/ReconBuster/actions/runs/50476772209), job 155749834196, 464 passed |

Local and both hosted runs emitted the same benchmark digest:

`fda6c4e05f3af6b54376a155c132b92679753169d06fc52206617f1439e4b4b2`

Kali log confirmed the unchanged package inventory SHA-256:

`f461c72a33e9c1df9a1917192ddf5f23722703bb070aa90df81a9ac7da437fb4`

The full existing fixture regression remains separate from the focused benchmark.
Accuracy is fixed-corpus agreement only. No live testing, general recon
pipeline, or real-world effectiveness claim. Mock guards are not a system-wide
sandbox. M24 was not started.
