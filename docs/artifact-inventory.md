# M15 — JavaScript and artifact inventory (closed-world fixtures)

**Owner:** Maloy Roy Orko — Web Security Insights

This module inventories three fixed, reviewed fictional specimens: two
JavaScript examples and one text example. No external or arbitrary script
input, filesystem collection, general JavaScript parsing, source-map
processing, secret scanning, fetching, execution or discovery is supported.

## Contract v1

`artifact_inventory.ingest(raw, *, project_key, mode, as_of)` accepts
UTF-8 JSON bytes (128 KiB maximum), at most 128 records, an explicit
synthetic project label and canonical UTC evaluation time. Exact envelope
fields: version, mode, project_key and records. Mode: offline_fixture.

Each row contains fixture_id, media, content, source_fixture, source_ref
and observed_at. The ID, media and content must exactly match a specimen
in the fixed catalog before any metadata interpretation. The source
fixture must be one of the specimen's explicitly allowed fictional
M14 page labels. These labels are supplied evidence, not observed live
pages or runtime authorization. Evidence labels must match the M05
synthetic label grammar, and timestamps must be valid UTC and not future.

Only the known JavaScript specimens have full-line fixture comment
annotations. The module records ordered annotation labels, ignoring the
comment-like string literal in the reviewed example and comment-like text
in the plain-text specimen. This is deliberately not a general JS lexer.

## Output

Immutable, sorted artifact records contain specimen ID, media label,
SHA-256 digest of the exact ASCII fixture bytes, byte and line counts,
ordered annotation labels and grouped evidence IDs. No full script
content is returned. Record identity is project-bound; evidence identity
includes source fixture, reference and timestamp. Exact duplicate
evidence is counted; distinct provenance survives. All records are
not_authorized. Invalid input fails atomically without reflecting input.

The golden fixture supplies six rows: three unique artifacts, five unique
evidence records, one duplicate. M16 (parameter, API and identity maps)
is not started.
