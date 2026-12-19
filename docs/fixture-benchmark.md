# M23 — Regression and fixture benchmark

Credit: Maloy Roy Orko — Web Security Insights.

The benchmark is a test, not an operational workflow. It uses a closed corpus of
48 previously reviewed fictional scope cases (9 eligible, 18 deny, 21 review)
and four report cases (two valid redacted bundles, one malformed envelope, one
wrong project). The fixed expected status and reason are the oracle. A mock
sentinel represents scoped dispatch; only eligible decisions may reach it.
There is no listening server, live target, network client or scanning in the
benchmark. In-process guards reject socket creation, DNS resolution,
connection creation, subprocess launch and os.system calls. Guard calls are
counted; an uncaught prohibited call fails the test.

Run the benchmark and full existing offline regression:

```sh
python3 -I -B -m unittest discover -s tests -p 'test_fixture_benchmark.py' -v
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
```

Three rounds compare complete semantic results, including SHA-256 digests of
accepted PDF and HTML bytes. The CI summary reports exact classifications,
false accepts/rejects, prohibited calls and a canonical result digest. Each
round must have 52 exact matches, nine mock dispatches, zero incorrect or
prohibited dispatches and zero prohibited side-effect attempts. Deny and review
are both non-eligible; the exact-match metric distinguishes them. The benchmark
is part of both existing regression workflows; the Kali definition is unchanged.

The measured accuracy applies only to this fixed oracle, not real-world
classification, security coverage, throughput or vulnerability discovery.
Mock guards are not a general OS sandbox. No arbitrary-input benchmark,
network-enabled capability or later milestone is introduced.
