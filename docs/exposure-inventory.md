# M17 — Exposure and repository metadata (closed-world fixtures)

**Owner:** Maloy Roy Orko — Web Security Insights

This module processes only three exact, reviewed fictional metadata
specimens associated with fictional repository, revision and artifact
labels. Indicators are supplied pre-labeled, not detected. There is no
repository discovery, Git access, code or secret scanning, real
credential handling, file loading, credential validation or network.

## Contract v1

`exposure_inventory.ingest(raw, *, project_key, mode, as_of)` accepts
UTF-8 JSON bytes (128 KiB maximum), at most 128 records, explicit
synthetic project label and canonical UTC evaluation time. Exact
envelope fields: version, mode, project_key and records. Mode is
offline_fixture.

Rows contain repository_label, revision_label, artifact_label, media,
indicator_status, marker, source_ref and observed_at. The first six
fields must exactly match one of the three approved catalog specimens.
Repository/revision/artifact labels are fictional, not actual sources,
paths or Git revisions. The positive specimens contain plain non-secret
test markers explicitly labeled synthetic_indicator. The negative
specimen supplies no marker and is labeled no_indicator_supplied.
Source references use the M05 synthetic label grammar; timestamps
must be valid UTC and not future. Unsupported values, content, fields,
duplicate JSON keys and invalid provenance cause whole-input rejection.

## Outputs and safety

Immutable records contain fixed labels, media, pre-labeled classification,
value status (redacted or not_supplied), evidence IDs and explicit
not_verified/not_authorized statuses. A supplied indicator is not
confirmation of real exposure; absence of a supplied indicator is
not a finding of safety. Raw marker values, their hashes, file
contents and external repository references never enter the output.
Record IDs use non-sensitive labels, classification and project only.
Evidence IDs bind record, source label and timestamp. Exact duplicates
are counted; distinct evidence preserved. Output sorted by stable ID,
invalid inputs fail atomically without reflecting raw input.

The golden fixture contains five rows, three records, four unique
evidence records and one duplicate. No M18 cloud, contacts or advisory
work is included.
