# M21 — Per-application exports and evidence vault (controlled fixtures)

**Owner:** Maloy Roy Orko — Web Security Insights

This module builds and publishes redacted JSON for two fixed fictional
projects only. It is not a production evidence vault, general exporter,
encrypted storage, reporting engine or real-assessment data collector.
No prior-module data integration, credentials or network are supported.

## Contract v1

`fixture_vault.build(raw, *, project_key, mode, as_of)` accepts UTF-8
JSON bytes up to 128 KiB, at most 128 rows, a fixed project key
(fixture-project-alpha or fixture-project-beta), offline_fixture mode
and canonical UTC evaluation time. Exact envelope fields: version,
mode, project_key and records.

Rows contain project_key, label, title, marker, source_ref and observed_at.
Every row must bind to the selected project and exactly match its fixed
reviewed label, title, fictional non-credential marker and source catalog.
No arbitrary data, external identifiers or mixed projects are accepted.
Source times must be valid UTC and not future. Unknown fields, duplicate
JSON keys and malformed or unapproved inputs fail atomically without
reflecting input.

## Canonical export

The immutable result exposes status, reason, bytes, semantic checksum and
duplicate count. Accepted bytes contain a payload with version, mode,
project key, unique redacted records and distinct evidence records, plus
semantic_sha256. The payload is compact sorted ASCII JSON; its SHA-256
is the semantic checksum, independent of input order, duplicate replay
and evaluation time (if valid). The duplicate count is outside the
serialized bundle. A distinct source or timestamp changes evidence.

Record IDs bind project, catalog label/title and value status; evidence
IDs also bind source and time. No marker value or marker hash is included
in output or identity materials. Value status is redacted or not_supplied.
Records are not_authorized. Both fixtures have four input rows, two
unique records, three evidence records and one duplicate.

## Private fixture workspace

`fixture_vault.publish(root, raw, *, project_key, mode, as_of)`
validates before creating anything. It writes the same canonical bundle
to a fixed filename in the selected project child of an existing private
local root. Root, project directory and files must be owned by the local
user and not accessible to group/others; symlinks and hardlinked existing
bundles are rejected. A directory is created with mode 0700 and file
with mode 0600 (subject to restrictive umask).

The file is staged privately and fsynced before non-overwriting publication.
The same bundle may be replayed; a different or tampered bundle conflicts
and is never overwritten. A root and ancestors trusted to the same user
are assumed; hostile same-UID activity, concurrent filesystem replacement,
crash recovery and durable directory synchronization are outside scope.
There is no encryption, authentication, multi-user access control,
migration, update or recovery interface. The checksum is reproducibility
evidence, not a signature or authenticated integrity proof.

No general-purpose vault, report/dashboard generation or M22 work.
