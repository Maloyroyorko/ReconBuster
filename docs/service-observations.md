# M11 — Authorized DNS and service observations (controlled fixtures)

Owner: **Maloy Roy Orko — Web Security Insights**

[service_observations.py](../src/reconbuster/service_observations.py)
implements an offline, scope-gated fixture plan with a request budget.
It performs no DNS resolution, socket connection, port scan, external
tool call, HTTP request, service fingerprinting or real proxy I/O.

## Fixed local fixture catalog

The catalog is immutable and contains only fictional selectors under
example.test and documentation IP addresses. The selectors are used
solely by M04/M08 mock policy decisions; they are not network requests.
Requests are fixed target IDs and one of dns or service. There is no
arbitrary destination, port, payload, method or executable command.

| Fixture target | Selector | Method | DNS owner |
| --- | --- | --- | --- |
| fixture-app | https://app.example.test/public | HEAD | app.example.test |
| fixture-private | https://app.example.test/public/private | HEAD | app.example.test |
| fixture-alias | https://alias.example.test/public | HEAD | alias.example.test |
| fixture-blocked | https://blocked.lab.example.test/ | HEAD | blocked.lab.example.test |
| fixture-ipv4 | http://192.0.2.10/ | HEAD | none |
| fixture-ipv6 | https://[2001:db8:1::10]/ | GET | none |

The existing fictional M04 scope policy permits app/IPv4/IPv6 and denies
private, alias and blocked entries. DNS is eligible only for a catalog
domain with an exact owner, not IP targets. A selector is a compatibility
key for this offline scope gate, not a DNS permission protocol.

## Plan and budget

`observe(requests, responses, *, project_key, mode, as_of, budget,
policy_text, route_config, routes)` accepts bounded tuples of Request
and FixtureResponse (at most 16 each). The latter contains target ID,
operation and supplied bytes; duplicates and invalid table keys are
rejected. Project and time use the M05 synthetic label and canonical
UTC grammar. Only offline_fixture mode. Budget is an exact integer 0–8
per invocation, not a persisted or live request limit.

For each request:

1. Stop before the next request if the budget is exhausted.
2. Validate fixed request target and operation. Evaluate M04 scope
   freshly; deny or review stops before route evaluation or payload lookup.
3. Debit one unit for the eligible attempt; recheck scope and M08 route
   through the fixed fixture-inventory or fixture-metadata capability.
   Any routing failure stops, with no direct fallback or retry.
4. Read exactly the keyed mock response after route success. Missing,
   oversized, malformed or failed responses count as attempted requests
   and stop with no partial records from the failed response.
5. Retain successful prior steps; never schedule follow-up requests from
   DNS RDATA, candidates or service metadata.

The plan does not trust a caller-provided eligible result or modify
scope. A successful mock route is not a connection or proof of permission.

## Metadata-only response contract

Response bytes are UTF-8 JSON, at most 262,144 bytes, with exactly
version (integer 1), mode, project_key, target_id, operation, status and
data. The first five fields must match the selected context. Status
is ok, unavailable, timeout or error. Non-ok requires null data. JSON
duplicates, unexpected fields and invalid context are rejected.

- DNS data is one structured M10 fixture envelope, checked again by M10,
  with every record owner exactly the selected literal DNS owner. Empty
  DNS data is a valid empty observation. Explicit wildcard or different
  owners are rejected. Stale TTL metadata is retained as stale. Only
  typed DNS records are returned, not candidates.
- Service data has exactly port, transport, state, classification,
  observed_at and source_ref. Port must be an integer matching the
  fixed selector port, transport tcp; state observed or not_observed;
  classification fixture_web or unknown (not_observed requires unknown).
  The timestamp cannot be in the future, source is a synthetic label.
  No headers, bodies, product banners, versions, credential values,
  vulnerability or service fingerprint claims.

[DNS response](../tests/fixtures/service/dns.json) and
[service response](../tests/fixtures/service/service.json) are fabricated
examples, not captured traffic. Step and Run values are immutable.
Allowed states include complete, blocked, quota_exhausted, failed,
malformed and oversized; individual successful steps are accepted or
empty. Only fixed reason labels, selected fixture IDs and validated
metadata appear in outcomes; no raw bytes or untrusted diagnostics.

## Verification

```sh
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
```

Tests prove scope rejection before response processing, fresh scope
checks, route rejection, zero/exact/exhausted budget, failed or missing
responses, DNS owner binding, metadata-only service shape, IPv4/IPv6
selectors, synthetic failures, no candidate follow-up and no socket,
resolver or subprocess calls. No dependencies or CI policy changed.
No operational network enforcement, live resolver/service observations,
real authorization verification, durable budget or M12 fingerprinting
is implemented. M12 is a separate owner-started gate.
