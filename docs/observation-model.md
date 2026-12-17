# M05 — Observation model and versioned schemas

Owner: **Maloy Roy Orko — Web Security Insights**

The [model](../src/reconbuster/observation.py) provides immutable, typed,
standard-library Python records for deterministic **offline synthetic fixture
metadata**. It performs no collection, network access, filesystem I/O, persistent
storage, real authorization, vulnerability confirmation, or workflow execution.
The M04 scope decision is separate; recording an asset never authorizes it.

## Contracts and versioning

| Version | Contract | Use |
| --- | --- | --- |
| 1 | [observation-v1.json](../schemas/observation-v1.json) | Synthetic legacy/input format containing all semantic metadata but no derived IDs. |
| 2 | [observation-v2.json](../schemas/observation-v2.json) | Current canonical format requiring derived asset, evidence and observation IDs. |

V1 is an intentionally introduced synthetic migration fixture, not an existing
released data format. Both documents use JSON Schema Draft 2020-12. The model
generates these documents and validates their fixed structural subset in memory.
The runtime additionally checks duplicate JSON keys, bounded record size/depth,
calendar dates/order, classification dominance, state consistency and exact derived
IDs. An external JSON Schema validator by itself does not enforce these semantic
invariants. No new runtime dependency is needed.

A record is one JSON object with exactly these required fields:

| Field | Purpose |
| --- | --- |
| schema_version | Explicit supported integer; bool, string and unknown versions rejected. |
| mode | Exactly `offline_fixture`. |
| project_key | Non-sensitive, opaque synthetic project identifier. |
| sensitivity | Envelope classification, at least the most restrictive child. |
| asset | Opaque asset key, kind and classification; v2 requires ID. |
| observation | Category, state, confidence, temporal status, observation timestamp and classification; v2 requires ID. |
| provenance | Source kind, source reference, collection timestamp and evidence reference/digest/classification; v2 evidence requires ID. |

The asset categories are application, domain, address, endpoint, artifact and
unknown. They are labels for fixture objects, not actual target addresses or
authorization status. An asset key is not a URL, file path, IP or credential.
Observation kinds are asset_inventory, metadata and coverage. More detailed
record families require future reviewed schemas, not free-form payloads.

Observations explicitly distinguish state (observed, not_observed, not_assessed,
unavailable or ambiguous), confidence (unknown, low, medium, high) and temporal
status (current, historical, unknown). A missing or not-observed item never proves
security; unavailable/not-assessed observations require unknown confidence and
temporal status. Ambiguous observations cannot be high confidence. All timestamps
are explicit canonical UTC second-resolution timestamps; observation time may
not be after collection time. There is no ambient-clock or implicit recency
calculation.

## Provenance, evidence and classification

Every record requires provenance from `synthetic_fixture`, a non-sensitive
source reference and collection timestamp, plus an evidence reference and SHA-256
of a known synthetic evidence artifact. Reference values are opaque fixture
labels, ASCII `fixture-` followed by lower-case alphanumerics and optional hyphens,
at most 63 characters. They must not contain actual target identifiers, passwords
or personal data. There are no arbitrary raw fields, raw values, evidence contents,
real source URLs, filesystem paths or generic payload objects. The supplied example
artifact is fictional text.

Classification is mandatory at the envelope, asset, observation and evidence
levels. The ordered levels are public, internal and restricted; the envelope may
be more restrictive, never less restrictive, than a child. Lowering a supplied
classification is not inferred or performed by migration. The model does not
classify arbitrary content or discover secrets. These labels are validated metadata,
not encryption, access control, or export authorization. Do not hash actual secrets
as an anonymization technique. The bounded in-memory evidence verification method
compares SHA-256 only; it does not authenticate the source or retrieve files.

## Stable identifiers

IDs are type-prefixed SHA-256 hashes of canonical ASCII JSON with sorted object
keys and compact separators. The identity material is domain-separated by an
`identity_version` (1) and object kind:

| Identifier | Identity fields |
| --- | --- |
| asset_… | Project key, asset category, asset key. |
| evidence_… | Project key, source kind/ref, collection timestamp, evidence ref and SHA-256. |
| observation_… | Project key, asset ID, evidence ID, kind, state, confidence, temporal status and observed timestamp. |

The canonical identity object is `identity_version`, `kind`, and `fields`.
Whitespace and object key ordering do not affect identity. A different project
produces different IDs even when fixture keys/evidence match. Changes to provenance
or semantic observation fields produce new observation IDs. Changes solely to
classification do not alter IDs; downstream storage/export must retain the most
restrictive relevant classification when correlating records. No deduplication
store currently exists. V2 parsing recomputes IDs and rejects mismatches. IDs are
not signatures, security tokens or proof that observations are true.

## Public model interface

- `parse_record(text)`: validate and decode current v2 only.
- `migrate_record(text)`: explicitly validate v1 and produce v2 derived IDs;
  valid v2 is an idempotent validated operation. No semantic metadata invented,
  dropped or upgraded; invalid versions or missing fields fail closed.
- `encode_record(record)`: validate and output canonical JSON (one record, no
  trailing newline); direct dataclass construction is not validation.
- `verify_fixture_evidence(record, content)`: compare a bounded synthetic bytes
  object to the evidence digest without reading or writing a file.
- `schema_document(version)`: return a fresh structural contract.

Invalid input raises `ObservationError` with a stable reason code, not raw values.
Input is limited to 65,536 characters and eight JSON nesting levels; fixture bytes
are limited to 65,536 bytes. Unknown fields and duplicate JSON keys are rejected.
Other reason codes include invalid type, enum, format, timestamps/order, unsupported
version, migration required, inconsistent state, sensitivity downgrade and identity
mismatch. Unknown or ambiguous data must not be silently manufactured.

## Verification and ownership

The [legacy fixture](../tests/fixtures/observations/legacy-v1.json),
[current fixture](../tests/fixtures/observations/current-v2.json), fictional
evidence text and [tests](../tests/test_observation.py) are versioned regression
vectors. Run from the repository root:

```sh
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
```

The new scope of M05 is exactly the data contract, deterministic identities,
migration and validation. Tests use synthetic data only, and Kali CI runs in
the unchanged network-disabled development fixture. M06 storage/workflow,
adapters, real-target data and reporting remain unimplemented and separately
gated.
