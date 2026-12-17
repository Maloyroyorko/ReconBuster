# M08 — Network policy and proxy configuration

Owner: **Maloy Roy Orko — Web Security Insights**

M08 implements a versioned, fail-closed **offline fixture routing policy** in
[routing.py](../src/reconbuster/routing.py). The local route fixture is an
in-process table of simulated responses, not an HTTP/SOCKS server or client.
There are no sockets, DNS queries, external processes, real proxy endpoints,
credentials, remote connections or network authorization. The M03 pinned
dependency inventory and network-disabled Kali CI remain unchanged.

## Configuration contract v1

The fictional examples are [disabled](../tests/fixtures/routing/disabled.json),
[direct fixture](../tests/fixtures/routing/direct.json) and
[required proxy fixture](../tests/fixtures/routing/required.json).
Absent configuration defaults to disabled, not direct. Provided config must be
a JSON string of at most 8,192 characters with exactly the following fields:

| Field | Requirement |
| --- | --- |
| version | Integer 1, not bool or float. |
| mode | Exactly offline_fixture. |
| routing | disabled, direct_fixture, or required_proxy_fixture. |
| verify_tls | Exactly true; no insecure toggle. This is a fixture policy flag, not a TLS implementation. |
| route | null except in required_proxy_fixture mode. |

A required route is an object with exactly four fields:

| Field | Requirement |
| --- | --- |
| id | Opaque fixture-route-* label (lowercase ASCII letters, digits and hyphens, suffix 1–40 characters beginning with alphanumeric). |
| protocol | http, https or socks5, only simulated labels. |
| owner_approved | Boolean true, a fictional fixture assertion, not proof of approval. |
| credential_ref | null or opaque fixture-credential-* label with the same suffix grammar; no credential value. |

Unknown/missing/duplicate fields, nonstandard JSON constants, unsupported
protocols/modes, unapproved routes, real addresses/URLs, and credential values
are rejected. There is no list of proxies, automatic selection, public proxy
ingestion, bypass, fallback, route rotation or authentication implementation.
The ambient proxy environment is ignored; private real proxy configuration
must not be committed. References are only compared with the fixture table,
never dereferenced, loaded from disk/environment, transmitted or resolved.

## Evaluation sequence

1. Reject modes other than offline_fixture and unknown M07 capabilities.
2. Validate configuration; absent/disabled/invalid configuration blocks.
3. Re-evaluate M04 scope for the supplied target, method and explicit time.
   Only synthetic eligible decisions proceed. Denied/review/expired decisions
   block before route lookup; no caller-supplied authorization token is trusted.
4. Validate a bounded immutable tuple (up to 8 entries) of FixtureRoute mock
   responses. Duplicate route keys, unsupported outcomes and invalid entries
   block. A direct entry has null ID, protocol and credential reference. A
   required entry has a fixture route ID and protocol. Entries do not contain
   actual addresses or credentials.
5. Look up exactly the selected tuple (kind, route ID, protocol), once.
   Credential references must match (including null). Missing or mismatched
   entries block. A required route never tries a direct route or another proxy
   even if a successful alternate exists in the table.
6. Return an immutable RouteDecision with status, fixed reason and a tuple
   of attempted **mock route kinds** (zero or one). No raw configuration,
   scope policy, target, route IDs, credential references or free-text errors.

The fixture outcome enum is success, unavailable, timeout, tls_failed or
auth_failed (auth_failed is proxy-only). All non-success outcomes block.
A fixture_success indicates only a successful in-memory match, not connection
success, certificate verification, authenticated routing, authorization,
or actual timeout enforcement.

## Verification

Run from the repository root:

```sh
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
```

The regression tests exercise explicit direct and required routes; all three
protocol labels; unavailable/timeout/TLS/auth failures with a successful
alternate direct fixture; route and reference mismatch; default disabled;
approval/TLS validation; malformed/duplicate config and fixture tables;
M04/M07 integration; credential/reference and output redaction; ignored
ambient proxy environment; no socket/DNS/subprocess access. No real
assessment, public proxy, credentials, or M09 provider ingestion is performed.

## Remaining boundaries

No transport, protocol handshake, proxy speed/reliability measurement,
real TLS validation, secret store, credential retrieval, real timeout,
network enforcement, or live provider integration is implemented. No
decision from this module can be used as permission to make a real
connection. Later gates must independently validate transport and policy
enforcement before any operational capability is considered.
