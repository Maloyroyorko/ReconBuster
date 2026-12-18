# M14 — Content and crawl inventory (closed-world fixtures)

**Owner:** Maloy Roy Orko — Web Security Insights

This milestone inventories supplied synthetic metadata; despite the
milestone name, it does not crawl, fetch, parse markup, execute scripts or
navigate. No real URLs or arbitrary paths are accepted. No runtime
authorization or task dispatch is created.

## Contract v1

`content_inventory.ingest(raw, *, project_key, mode, as_of)` accepts UTF-8
JSON bytes up to 128 KiB, a maximum of 128 rows, an explicit synthetic
project label and canonical UTC evaluation time. The envelope contains
exactly version, mode, project_key and records. Mode is offline_fixture.

Rows contain kind (page or link), fixture_id, path, method, source_ref and
observed_at. Page rows also require a fixture media label. Link rows
require source_fixture. The closed catalog holds only three fictional
pages and four fixed link relationships; paths and methods must exactly
match the catalog. Only recorded GET and HEAD metadata are accepted.
A link requires a supplied GET page observation for its source; a link
never creates a destination page record or triggers navigation.

Evidence must have a synthetic source label and a valid nonfuture UTC
timestamp. Duplicate/unknown fields, nonfixture paths, wrong method,
unapproved edge, arbitrary media, missing source page and invalid
provenance cause whole-input rejection with a fixed reason code.

## Outputs

Immutable records group distinct evidence by project, kind, fixture ID,
path, method, source fixture and media. SHA-256 IDs are deterministic and
project-bound; evidence IDs additionally include source and time.
Identical evidence counts as a duplicate; distinct provenance survives.
All records are not_authorized. Output is sorted by stable ID, independent
of input order. The golden fixture has seven supplied rows yielding five
records and six evidence records with one duplicate.

No HTML/body processing, discovery, network, link traversal, scheduling,
scope changes or actual crawl coverage is provided. M15 is not started.
