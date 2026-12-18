# M19 — Posture and takeover indicators (closed-world fixtures)

**Owner:** Maloy Roy Orko — Web Security Insights

This inventory accepts exactly seven reviewed fictional header, TLS and
DNS posture records. Observations are supplied pre-labeled. No live
checks, targets, provider fingerprints, takeover detection, eligibility
classification, resource claims, mutation, or network are implemented.

## Contract v1

`posture_inventory.ingest(raw, *, project_key, mode, as_of)` accepts UTF-8
JSON bytes up to 128 KiB, at most 128 records, an explicit synthetic
project label and canonical UTC evaluation time. The envelope contains
exactly version, mode, project_key and records. Mode is offline_fixture.

Rows contain kind, label, source_kind, metadata, source_ref and observed_at.
The first four fields must exactly match one reviewed catalog specimen.
Header fixtures supply fictional control labels with control_present,
control_missing or unknown observations. TLS fixtures supply fictional
certificate-review labels with control_present or unknown. DNS fixtures
supply only fictional ownership-review labels: manual_review_requested
or no_review_label_supplied. The latter two are not derived from DNS
behavior or any provider-specific rules and make no claim about takeover.

Source and project labels follow the M05 synthetic grammar; timestamps
must be valid canonical UTC and not future. Unknown fields, duplicate
JSON keys, mismatched source categories, and unapproved metadata fail
atomically with fixed reason codes, without reflecting input.

## Outputs

Immutable records contain fixed metadata, category, source kind, stable
record ID and grouped evidence IDs. Every record is not_verified,
not_authorized and takeover_assessment not_assessed. Missing controls
are not proof of a vulnerability; present controls are not proof of
safety. Manual ownership review is a supplied label, not proof of
eligibility, and no supplied review label does not imply clearance.

Record IDs bind project and approved metadata; evidence IDs further
bind source category, reference and time. Identical evidence is counted
as duplicate, distinct provenance retained. Sorted output is independent
of input order. No networking, resource access, mutation, follow-up
or task dispatch occurs.

The golden fixture has nine rows, seven records, eight unique evidence
records and one duplicate. M20 remains planned.
