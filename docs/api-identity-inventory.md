# M16 — Parameter, API and identity maps (closed-world fixtures)

**Owner:** Maloy Roy Orko — Web Security Insights

This module accepts exactly two reviewed fictional specimens: a tiny
OpenAPI-shaped contract and one HAR-shaped recording. It is not a
general-purpose OpenAPI/HAR parser. No external documents, real URLs,
requests, authentication attempts, replay, parameter discovery, credential
collection, or dispatch are supported.

## Contract v1

`api_identity_inventory.ingest(raw, *, project_key, mode, as_of)` accepts
UTF-8 JSON bytes (128 KiB maximum) containing version, mode, project_key
and records (up to 128). Mode is offline_fixture. Project and source
labels use the M05 synthetic label grammar; evaluation and observation
times must be valid canonical UTC, with observation not in the future.

Each record has exactly kind (contract or har), document, source_ref and
observed_at. Canonical, type-sensitive JSON comparison checks against the
fixed reviewed specimens before mapping any metadata. Unknown material,
extra fields, duplicate keys, bad timestamps and unapproved documents
fail closed with a fixed reason code. No configurable target catalog.

## Output

Two distinct record types represent declarations and recorded fixture
observations of one fictional GET operation. Parameter metadata includes
the fixed name, location, declared required flag (unknown for HAR) and
value status. Identity metadata distinguishes declared_only from
presence_only; neither means an identity was authenticated. Contract
values are not_supplied; HAR values are redacted. No raw values, URLs,
documents, full headers, credentials or raw-value hashes are exported.
Every record is not_authorized.

Stable record IDs bind project, kind and fixed operation metadata; evidence
IDs bind record, source label and timestamp. Identical evidence is counted
as a duplicate, distinct provenance retained. Output is immutable and
sorted; invalid input rejects the entire batch without reflecting input.

The golden fixture contains four supplied rows, two map records, three
unique evidence records and one duplicate. No live API action or M17
exposure/repository metadata work is present.
