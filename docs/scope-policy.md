# M04 — Offline authorization and scope policy v1

Owner: **Maloy Roy Orko — Web Security Insights**

ReconBuster's [scope evaluator](../src/reconbuster/scope.py) is a pure Python
standard-library component. It does not perform DNS resolution, HTTP requests,
adapter execution, scanning, network interception, or real authorization
verification. An eligible result is a **synthetic fixture eligibility decision**,
not a token, proof of permission, or live egress authorization. Every mode
other than `offline_fixture` is denied. Network integration requires separate
later gates and explicit owner authorization.

## Policy contract

The [sample policy](../tests/fixtures/scope/policy.json) is fictional and uses
reserved example names and documentation IP ranges. Do not commit actual
program policies, targets or sensitive authorization records to public GitHub.

| Field | Contract |
| --- | --- |
| version | Integer 1, not a boolean or string; unknown versions fail closed. |
| policy_id | Non-sensitive identifier; 1–64 ASCII letters, digits, dot, underscore or hyphen; starts with an alphanumeric. |
| authority_ref | Non-sensitive reference to the synthetic permission record, same identifier grammar. This reference is not authenticated. |
| mode | Exactly `offline_fixture`. |
| valid_from, valid_until | Canonical UTC timestamps `YYYY-MM-DDTHH:MM:SSZ`; start inclusive, end exclusive; start must precede end. |
| allow | Explicit rules with id, host, scheme, ports, methods and paths; empty means default deny. |
| exclude | Explicit rules with id, host and paths; all schemes/ports/methods excluded when matched. |

All fields are required. No unknown keys, duplicate JSON keys, duplicate
rule IDs or duplicate rule-list entries are accepted. Inputs are bounded
(65,536 characters per policy; up to 128 entries per allow/exclude list;
32 path prefixes or ports per rule; target length at most 2,048 characters).
Invalid or unsupported policy content results in denial.

Rules use structured host matching:

| Host kind | Meaning |
| --- | --- |
| dns_exact | One canonical ASCII DNS name only, not its descendants. |
| dns_descendants | Explicit descendant labels under the specified DNS name; excludes the apex. Not an ownership assertion or public-suffix check. |
| ip_exact | One canonical IPv4 or IPv6 literal. |
| ip_network | Strict canonical IPv4 or IPv6 CIDR; host bits and universal /0 networks are rejected. |

ASCII host labels are normalized case-insensitively, and IP literals are parsed
using the Python standard library. The evaluator does not treat a hostname as
authorized merely because it resolves to an IP from a rule, or create rules from
candidate discoveries. Actual DNS, endpoint ownership, changing resolutions,
redirects, public-suffix boundaries, routing and time-source trust remain
unverified in this fixture-only stage.

Allows require an explicit HTTP or HTTPS scheme, one or more integer ports, and
GET and/or HEAD. Unsupported methods are denied. An empty path in a target is
normalized to root. Paths are case-sensitive and match by segment boundary:
a prefix matches itself and descendants, not other same-prefix labels.
The root prefix matches all otherwise-valid paths. Policy prefixes cannot
end in slash except root. Exclusions always override allows, even overlapping
rules and different rule order.

The v1 URL grammar is deliberately conservative. It rejects or requires review
for ambiguous/noncanonical input, including credentials, Unicode/IDNA, legacy
numeric host forms, query or fragment components, percent encoding, backslashes,
dot segments, repeated slashes, noncanonical ports, and IPv6 zones or mapped
IPv4 addresses. Ambiguous inputs are not automatically normalized to an
allowed destination. This avoids assuming a general URL parser is a validator;
see [Python URL parsing security notes](https://docs.python.org/3/library/urllib.parse.html#url-parsing-security).
A wider syntax requires reviewed fixtures and a later policy revision.

## Decision contract

`evaluate(policy_text, target=..., method=..., mode=..., as_of=...)`
is deterministic and has no ambient-clock or network dependency.
Supply an explicit canonical UTC evaluation time. A supplied timestamp does
not prove the current time or the policy's legal validity.

| Status | Meaning | Fixture dispatch |
| --- | --- | --- |
| eligible | An active policy matches host, path, scheme, port and method, with no exclusion. | Allowed to the synthetic mock only. |
| deny | No valid authorization or eligible rule, explicit exclusion, expired/not-yet-active policy, or unsupported mode/method. | Blocked. |
| review | Target or evaluation time is ambiguous under this deliberately narrow grammar. | Blocked pending a clarified fixture. |

Stable reason codes: `mode_not_supported`, `missing_policy`,
`invalid_policy`, `ambiguous_evaluation_time`, `policy_not_yet_valid`,
`policy_expired`, `method_not_supported`, `ambiguous_target`,
`explicit_exclusion`, `no_matching_allow`, `fixture_scope_match`.

Results have status, reason, validated policy ID and version (when a valid
policy exists), policy SHA-256 of canonical JSON, and sorted matched rule IDs.
Raw target, credentials, raw policy, authority reference and private data are
not included in decision records. The digest binds the decision to a policy
representation; it is not a signature. Key order/whitespace do not change the
digest, but list order is represented. A caller-supplied identifier must not
contain confidential data.

## Verification

Run from the repository root; no live facilities or dependencies are needed:

```sh
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
```

The scope suite tests fictional policy cases and invalid policy mutations.
The matrix contains 48 requests, of which nine are eligible and 39 must be
blocked (18 deny, 21 review). Tests assert that only eligible decisions reach
a mock dispatch sentinel; socket creation, DNS resolution and subprocess
execution are patched to fail. The Kali CI wrapper also disables container
networking. This verifies the local decision boundary and mock dispatch only,
not enforcement by a future real transport.

There is no runnable reconnaissance command, connection layer, permission
signature verification, observation schema, provider ingestion or report
pipeline in M04. Never connect based only on this result. M05 is the next
separate owner-started gate.
