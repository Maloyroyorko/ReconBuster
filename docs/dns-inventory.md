# M10 — DNS and candidate assets (controlled fixture inventory)

Owner: **Maloy Roy Orko — Web Security Insights**

[dns_inventory.py](../src/reconbuster/dns_inventory.py) accepts already
supplied DNS metadata from fictional fixtures. It is not a DNS resolver,
enumerator, scanner, network client, or source of authorization. No
actual domain, DNS query, credential, provider account or proxy is used.
M09 replay and M10 inventory are separate offline contracts; there is
no automatic extraction of DNS data from generic M09 observations.

## Input contract v1

`ingest(raw, *, project_key, mode, as_of)` expects bytes (UTF-8 JSON,
up to 262,144 bytes), a synthetic M05 project label, offline_fixture
mode and explicit canonical UTC evaluation time. The envelope has
exactly five fields: version (integer 1), mode, project_key, source_ref
(opaque M05 fixture label), and records (array of at most 128 objects).
Duplicate, missing, unknown keys and invalid JSON are rejected.
The [golden inventory](../tests/fixtures/dns/inventory.json) uses only
fictional names and documentation addresses.

Each record has exactly six fields:

| Field | Requirement |
| --- | --- |
| owner | ASCII example.test or its descendants, optionally explicit leading wildcard. |
| rrtype | A, AAAA, CNAME, MX, NS or TXT. |
| value | Matching documentation address, literal fixture name, or opaque synthetic TXT label. |
| priority | Integer 0–65,535 for MX; null for every other type. |
| ttl | Integer 0–2,147,483,647 seconds. |
| observed_at | Canonical UTC timestamp not later than as_of. |

Names are lowercased and one optional trailing root dot is removed.
Labels must be valid ASCII hostname labels; IDNA, URLs, paths, partial
wildcards, underscores and non-fixture names are rejected. A and AAAA
are canonicalized with the standard-library IP parser, must match the
record family, and must be in 192.0.2.0/24, 198.51.100.0/24,
203.0.113.0/24 or 2001:db8::/32. No zone IDs, mapped v4 or other
addresses are accepted. CNAME, MX and NS targets must be literal
fixture names. TXT is restricted to fixture-txt-* opaque labels,
not arbitrary text or actual secrets.

## Classification, identity and freshness

A leading wildcard owner is explicitly classified as explicit_wildcard;
all other owners are literal. Equal addresses on multiple literal names
are not inferred to be wildcard evidence. There is no live wildcard
probing or wildcard expansion. An explicit wildcard record, including
its target, contributes no candidate; it remains in the metadata inventory.

The immutable Record identity hashes version, project, source label,
normalized owner/type/value/priority, TTL and observation time. Formatting
and input ordering do not change identity. Exact normalized duplicates
are counted once; distinct timestamps, TTLs or provenance are distinct
evidence. Inventory records are sorted by ID. Age is computed relative
to the supplied evaluation time; age greater than or equal to TTL
is stale (TTL 0 is stale immediately). Otherwise within_ttl. These are
fixture labels, not confirmation of a resolver cache or current state.
Changing evaluation time changes freshness, not identity. Invalid
records reject the entire batch without partial acceptance.

## Candidate assets

Literal owner names become unreviewed domain candidates. Literal A and
AAAA values become address candidates; CNAME, MX and NS values become
domain candidates. TXT values do not become candidates. Candidate IDs
hash project, normalized kind and value, independent of evidence age
and source. Each candidate links to sorted unique record IDs and reports
within_ttl, stale or mixed freshness according to its linked records.

Every candidate has review_state=unreviewed and authorization=not_authorized,
including an asset name coincidentally present in an existing M04 scope
policy. Nothing calls the scope evaluator or edits policy, performs
authorization, schedules a task, resolves aliases, or infers service
existence or ownership. Candidate data is separate from M05 observation
records and not auto-persisted by M06. A later explicit authorization
decision is required; M11 is a separate gate.

## Verification

```sh
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
```

Tests cover normalized record types, IPv4/IPv6 family/range constraints,
explicit wildcard and literal distinction, stale thresholds, duplicate
identity/evidence links, cross-project isolation, malformed and oversized
input, deterministic immutable candidate output, unreviewed/not-authorized
state even when a separate scope policy is eligible, no network or scope
dispatch. Failure results include fixed reason codes only; no raw input
or partial records returned. Pinned Kali dependencies and CI unchanged.

No live resolver, DNS discovery, passive provider querying, DNS zone
transfer, service observation, wildcard probing, or transport is
implemented. M10 is only the synthetic metadata and candidate model.
