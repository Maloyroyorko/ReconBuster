# M09 — Public provider ingestion (synthetic replay)

Owner: **Maloy Roy Orko — Web Security Insights**

[providers.py](../src/reconbuster/providers.py) ingests already supplied
synthetic fixture responses entirely offline. It models public-provider
response handling without making any API requests, opening sockets,
resolving keys, selecting routes or collecting real target data. The
[fixture provider catalog](../config/fixture-providers.json) is versioned,
fixed and tested against the runtime registry. No real service is supported.

| Fixture provider | M07 capability | Simulated key required | Max requests per replay |
| --- | --- | --- | --- |
| fixture-provider-coverage | fixture-coverage | No | 4 |
| fixture-provider-metadata | fixture-metadata | Yes | 8 |

## Replay contract

`replay(provider_id, project_key, *, mode, as_of, max_age_seconds, quota,
key_available, responses)` accepts only the two registered fixture providers,
a synthetic M05 project key, and offline_fixture mode. Every other mode is
blocked. The explicit UTC evaluation time is canonical, no ambient clock.
Age threshold is an integer 0–31,536,000 seconds. Quota is an integer from
zero to the provider's fixed maximum; strings, floats and booleans are
invalid. key_available is a boolean simulation, never an API key or
credential reference. A missing required simulated key blocks before
consuming any quota. Responses is a tuple (up to 16) of already supplied
bytes; each examined response consumes one unit, including empty, malformed,
oversized and failed responses. Zero budget with remaining responses blocks
before examining the next entry; no retries, backoff, sleep or fallback.

The response is UTF-8 JSON of at most 262,144 bytes, with exactly these fields:

| Field | Requirement |
| --- | --- |
| version | Integer 1. |
| provider_id | Selected fixture provider. |
| mode | offline_fixture. |
| project_key | Selected fixture project. |
| status | ok, rate_limited, unavailable, auth_failed, timeout or error. |
| records | Array of at most 64 strings, each a serialized M05 v2 record. |

A failed response must have an empty records array. Invalid UTF-8/JSON,
duplicate/unknown/missing fields, wrong context or unsupported status
are rejected. There are no arbitrary error messages or header values.
The [golden response](../tests/fixtures/providers/metadata.json) is fabricated
synthetic data, not provider output. Each record is bounded by M05's
65,536-character limit, validated using M07 and bound to the selected
provider's capability, project, mode and exact provenance source_ref.
No migration is performed by ingestion.

## Freshness and duplicates

Collect time and observation time must not be later than the supplied
evaluation time. Records with age (as_of minus observed_at) strictly greater
than the configured threshold are placed in the separate stale bucket;
equal age is within_age. Original temporal_status, provenance, sensitivity
and IDs remain unchanged: within_age does not mean current or accurate.
Neither stale nor within_age records are authorization for any operation.

Exact typed records sharing an observation ID are counted once, including
within or across batches; formatting differences do not matter. Same-ID
records with conflicting fields (including different sensitivity) fail
closed rather than silently merging or downgrading. Each batch is atomic;
if any record fails, none of that batch's records/counts are accepted,
but previously accepted batches are retained. Up to 256 unique records
are retained per replay, sorted by observation ID within each age bucket.
Cross-replay deduplication and durable quotas are not implemented here;
M06 provides explicit fixture persistence and M20 is later correlation.

## Result states

The immutable Replay includes status/reason, used and remaining simulated
quota (remaining is null for invalid settings), batch summaries, within_age
and stale typed records. Batch counts report newly accepted and duplicate
records separately. Empty and duplicate-only batches consume quota and
are distinct from failure. Replay stops at the first failed/invalid batch
or exhausted quota, retaining prior accepted records. Status values:
complete, blocked, quota_exhausted, rate_limited, failed, malformed,
oversized and conflict. Failure reasons are fixed constants; no raw
response, key, free-text error or credentials are returned or logged.
Successful records can be explicitly encoded and staged via M06, but
there is no automatic persistence, dispatch, authorization or network use.

## Verification

```sh
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
```

Tests cover fixed catalog, golden replay, missing keys, keyless fixture,
quota exact boundary, all failure outcomes, stale boundary, future records,
within/across batch duplicates, conflict rollback, deterministic ordering,
malformed/oversized output, M07 provenance and M06 compatibility, mock
credential redaction, no socket/DNS/subprocess or key lookup.

Limits apply after responses have been supplied; no streaming transport,
persistent quota, actual credential manager or timeout is implemented.
No real provider endpoints, API keys, proxy connections, DNS candidate
enumeration or M10 work. The locked Kali environment is unchanged.
