# M13 — Historical URL and archive inventory (controlled fixtures)

Owner: **Maloy Roy Orko — Web Security Insights**

[archive_inventory.py](../src/reconbuster/archive_inventory.py) imports
already supplied fictional URL metadata without networking. It does not
query archives, retrieve snapshots, browse URLs, crawl, collect parameters
from real targets, or create authorization or automatic follow-up tasks.

## Fixture contract v1

`ingest(raw, *, project_key, mode, as_of)` accepts only offline_fixture,
an M05 synthetic project label and explicit canonical UTC evaluation time.
Input is UTF-8 JSON bytes, maximum 262,144 bytes and 256 records. Exact
envelope fields: version (integer 1), mode, project_key, records.
Each record has exactly url, source_kind, source_ref and observed_at.
source_kind is archive or current_fixture, source_ref an opaque M05
fixture label, observed_at canonical UTC no later than as_of. Reject
duplicate or unknown fields, missing fields, wrong context and malformed
JSON. No actual archive source or snapshot content is supplied.

## URL normalization and variation

The bounded input grammar (1,024 ASCII characters) is deliberately
not a general URL parser. Only HTTP/HTTPS and the three exact fictional
hosts example.test, app.example.test, alias.example.test are accepted.
Only ports 80, 443 and 8443 are supported. Scheme and host case normalize
to lowercase, explicit scheme-default port is removed, empty path
normalizes to root. Path segments allow ASCII letters, digits, dot,
underscore, tilde and hyphen (1–64 characters); case, trailing slash
and distinct path segments remain distinct. Dot segments, repeated
slashes, percent encoding, fragments, userinfo, arbitrary hosts,
Unicode and malformed ports are rejected, rather than normalized
ambiguously.

Query is optional. If present, it is an ordered sequence of at most 16
ampersand-separated key=value pairs. Both keys and nonempty values
must be opaque M05 fixture labels; empty values are allowed. No arbitrary
query values, decoding or sorting occurs. Repeated keys, repeated pairs,
order, empty values and distinct values remain meaningful variations.
Unsupported or ambiguous forms are rejected. Neither path nor query
is processed as an executable action; no real secrets or URL data
belong in public fixtures.

## Historical/current distinction and identity

Archive captures always remain historical even at the evaluation
timestamp. A supplied current_fixture capture is explicitly labelled
current_fixture, not proof of live reachability or current availability.
Each URL ID hashes version, project and normalized URL. Capture ID
hashes project, URL ID, source kind/reference and observed time.
Exact normalized duplicate captures count once; differing time,
source or kind remains separate evidence. Immutable URL records link
to sorted capture IDs, with historical_only, current_fixture_only or
mixed coverage. Records and captures sort by ID deterministically.
Changing evaluation time does not alter identity for valid records.

All URL records remain unreviewed and not_authorized. Archive evidence
cannot modify scope or confer permission. Scope is not evaluated during
import; it must remain a separate explicit decision. No automatic
M06 persistence or M09 provider integration is implemented. Invalid
rows reject the whole batch, never return partial results.
Statuses: accepted, empty, blocked, malformed, oversized with fixed
reason codes. No rejected raw URL, free-text error or query value
is returned.

[Golden fixture](../tests/fixtures/archive/inventory.json) is fabricated,
not a downloaded archive. The fixture tests cover canonical duplicates,
mixed coverage, trailing slash, path case, port/scheme and ordered query
variation, project isolation, source/time, atomic rejection, byte and
record/query limits, deterministic IDs and no network or scope dispatch.

## Verification

```sh
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
```

No live archive provider, real URL corpus, network client, crawler,
automatic URL visits, credentials, or M14 content/crawl work. Kali
dependency pins and CI policy unchanged.
