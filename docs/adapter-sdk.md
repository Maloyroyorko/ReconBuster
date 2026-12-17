# M07 — Adapter SDK and capability registry

Owner: **Maloy Roy Orko — Web Security Insights**

M07 implements an offline mock result boundary, not an external tool runner.
[adapters.py](../src/reconbuster/adapters.py) has a fixed immutable registry and
validates already supplied synthetic result bytes. It performs no network,
command execution, dynamic imports, adapter callbacks or automatic workflow
dispatch. No AI or runtime dependency is introduced.

## Capabilities and modes

The versioned [fixture catalog](../config/fixture-capabilities.json) mirrors
the runtime registry, checked by tests. Only the following capabilities are
eligible, all in the M05 `offline_fixture` mode:

| ID | M05 observation kind |
| --- | --- |
| fixture-coverage | coverage |
| fixture-inventory | asset_inventory |
| fixture-metadata | metadata |

Offline import, public provider and authorized active modes are recorded as
deferred. Every other mode and every unknown capability is blocked. No
external tools are marked supported by this registry. The M03 dependency
manifest remains unchanged. Configuration is descriptive, not executable.
The immutable registry prevents ordinary accidental mutation; it is not a
sandbox against malicious code in the same Python process.

## Mock result contract v1

`validate_result(capability_id, mode, project_key, raw)` accepts bytes only,
with a fixed fixture capability and a synthetic M05 project identifier.
The envelope is UTF-8 JSON, with exactly seven fields:

| Field | Contract |
| --- | --- |
| contract_version | Integer 1 (not a boolean or float). |
| capability_id | Must equal the selected registry ID. |
| mode | Must equal offline_fixture. |
| project_key | Must equal the selected synthetic project. |
| status | ok or failed. |
| reason | null for ok; fixed failure code for failed. |
| records | Array of strings; each is one M05 v2 record serialized as JSON. |

The string boundary keeps envelope nesting at two levels and delegates
record validation to M05 without changing its limits or migration rules.
Duplicate envelope keys, extra/missing fields, invalid UTF-8 or JSON, and
nonstandard JSON constants are rejected. The envelope is bounded to
262,144 bytes and 64 records; each record is bounded to 65,536 characters.
Exact size limits are inclusive. Failure codes are fixture_unavailable,
fixture_timeout and fixture_error; these are simulated outcomes and not
actual watchdog or timeout implementation.

An empty successful envelope is explicitly empty, not missing data or
failure. For example:

```json
{
  "contract_version": 1,
  "capability_id": "fixture-metadata",
  "mode": "offline_fixture",
  "project_key": "fixture-project-alpha",
  "status": "ok",
  "reason": null,
  "records": []
}
```

## Result states

| Status | Meaning |
| --- | --- |
| valid | Every record accepted, sorted by stable observation ID. |
| empty | Valid envelope, zero records. |
| failed | Valid mock failure, fixed reason, no records. |
| malformed | Invalid contract, context, records or duplicate identity. |
| oversized | Envelope, count or record exceeds its limit. |
| blocked | Ineligible mode, unknown capability or invalid project. |

Returns immutable Result(status, reason, records) values. Raw output,
free-text error messages and partially accepted records are never returned
on failure. Context mismatch is rejected even for empty or failed results.
Record kind, project, mode, provenance and stable IDs are validated;
legacy records require explicit M05 migration outside this boundary.
Duplicate semantic IDs within a batch are rejected, including identical
records. Across batches, storage and later correlation remain separate.
Success records are typed M05 records and can be explicitly encoded and
staged in M06 storage. No adapter is automatically called and no result
is automatically persisted. M04 scope decisions are not bypassed or
converted into live authorization by this interface.

## Verification and boundaries

Run the standard offline suite:

```sh
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
```

Tests verify every registered capability, the catalog, all result states,
exact bounds, unknown/deferred modes, malformed/duplicate fields, scope
binding, versioning, all-or-nothing output, ordering, M06 compatibility
and no socket/DNS/subprocess use during validation.

This is a fixture result SDK, not a live runner, timeout manager, plugin
sandbox, scanner or transport. It validates supplied bytes after receipt;
it is not an upstream streaming memory budget. No route/proxy handling
or M08 work is included.
