# M18 — Cloud, contacts and advisory maps (closed-world fixtures)

**Owner:** Maloy Roy Orko — Web Security Insights

This inventory accepts six exact reviewed fictional records: two synthetic
cloud owner-export records, two synthetic role-only contact records, and
two fictional advisory-context records. It does not collect real cloud
assets, contacts, credentials, advisory data or perform applicability
matching. No provider integration, resource mutation or contact dispatch
is supported.

## Contract v1

`cloud_context_inventory.ingest(raw, *, project_key, mode, as_of)` accepts
UTF-8 JSON bytes (128 KiB maximum), at most 128 records, explicit synthetic
project label and canonical UTC evaluation time. Exact envelope fields:
version, mode, project_key and records. Mode is offline_fixture.

Rows contain kind, label, source_kind, metadata, source_ref and observed_at.
The first four fields must exactly match one of the six reviewed catalog
records, including the type and exact values of each metadata field.
The cloud entries use owner_export_fixture provenance and fictional
provider, resource type and region labels. The role contact entries use
public_role_fixture and the reserved example.test domain with fixed
security/privacy roles, not individual persons. Advisory entries use
advisory_context_fixture and fictional component/advisory labels with
applicability not_assessed. No real resource IDs, personal contact details,
arbitrary URLs, credentials or live CVE data are accepted.

Source reference and project labels follow the M05 synthetic grammar.
Observation times must be valid canonical UTC and not future. Unknown
fields, duplicate JSON keys, mismatched source kinds, unapproved
metadata and malformed input fail atomically with fixed reason codes.

## Outputs

Immutable records preserve only approved fixed metadata, category,
source kind, record ID, and grouped evidence IDs. Every record is
not_verified and not_authorized. Advisory context does not establish
vulnerability, cloud inventory does not establish permission or
ownership, and a role label is not confirmation that a mailbox exists.

Record IDs bind project and approved metadata; evidence IDs additionally
bind source kind, reference and time. Identical evidence is counted as
duplicate; distinct evidence survives. Output order is stable by ID.
No network, cloud access, resource modification, messaging, advisory
lookup, eligibility promotion or automatic follow-up occurs.

The golden fixture supplies eight rows, six context records, seven
unique evidence records and one duplicate. M19 is not started.
