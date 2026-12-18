# M20 — Correlation, asset graph and coverage (closed-world fixtures)

**Owner:** Maloy Roy Orko — Web Security Insights

The module demonstrates deterministic correlation using a fixed fictional
catalog: four nodes, three pre-authored relationships and six expected
checks. It does not ingest or join arbitrary targets, earlier module
outputs, or real assessment data. It neither discovers nor infers graph
relationships, traverses the graph, prioritizes targets, or schedules
follow-up checks.

## Contract v1

`correlation_inventory.ingest(raw, *, project_key, mode, as_of)` accepts
UTF-8 JSON bytes up to 128 KiB, at most 128 records, an explicit synthetic
project label and canonical UTC evaluation time. Envelope fields are
exactly version, mode, project_key and records. Mode is offline_fixture.

Rows have kind, source_ref and observed_at plus exact kind-specific
fields: node has label and node_kind; edge has source_label,
relationship and target_label; check has asset_label, check_label and
state. Every node, relationship and check must match the immutable
fictional catalog. No real identifiers or arbitrary relationships are
accepted. Source and project labels follow the M05 synthetic grammar;
timestamps must be valid canonical UTC and not future.

Edges require both endpoints supplied as node records. Supplied check
evidence requires its asset node supplied. Relationships never create
nodes or other edges. Unknown fields, duplicate JSON keys, wrong types,
invalid states, missing endpoints and unapproved specimens fail atomically
with fixed reason codes and no input reflection.

## Correlation and coverage

Project-bound stable IDs identify nodes, explicit relationships and
expected checks. Evidence IDs bind record, source reference, timestamp
and supplied state when applicable. Each unique record groups its
evidence IDs; exact duplicate evidence is counted. Distinct source
references, times and states survive. Edge endpoint IDs refer to existing
nodes. Output records and evidence are immutable and sorted by ID.

Every expected catalog check is represented even if no evidence exists.
Absent evidence yields not_run with no evidence IDs. Supplied labels
recorded, unavailable, not_applicable and not_run are preserved;
different supplied states produce conflicting with all evidence retained.
No state indicates verified vulnerability, authorization, completeness of
a real assessment, or an instruction to run a check. All nodes remain
not_authorized.

The golden fixture has fourteen rows, four nodes, three edges, six
coverage records, thirteen distinct evidence records and one duplicate.
No network or dispatch, no general cross-module integration, and no
M21 export/evidence-vault work are included.
