# M12 — HTTP and edge fingerprint inventory (controlled fixtures)

Owner: **Maloy Roy Orko — Web Security Insights**

[http_inventory.py](../src/reconbuster/http_inventory.py) inspects exactly
one already supplied fictional HTTP metadata response. It has no HTTP
client, live vendor signature database, network or external tools. It
does not collect actual headers, cookies, bodies, banners, origins,
WAF bypass techniques or vulnerabilities.

## Scope and routing

`inspect(raw, *, target_id, project_key, mode, as_of, policy_text,
route_config, routes)` accepts M11's immutable fictional target catalog,
M05 fixture project labels and explicit UTC time, offline_fixture mode
only. Fresh M04 scope and M08 route decisions must succeed before response
processing. Unknown/excluded/expired targets or route failures are blocked
with fixed reasons. No actual route is opened; no caller-supplied
authorization decision is trusted.

## Versioned metadata contract

The raw bytes must be UTF-8 JSON, at most 65,536 bytes, with exactly
version (integer 1), mode, project_key, target_id, status and data.
The selected context must match. Status is ok, unavailable, timeout or
error; failures require null data and return no metadata. Reject
duplicate, unknown, missing fields, malformed JSON and invalid context.

For ok, data has exactly eight fields:

| Field | Requirement |
| --- | --- |
| status_code | Integer 200–599; final status only, no interim 1xx. |
| redirect_target | null or bounded string; only 301, 302, 303, 307, 308 may specify a destination. Recognized destinations are fixed M11 fixture IDs, never URLs. |
| headers | Exact allowlist of six header names, each present/absent/unknown; no values. |
| content_kind | html, json, text, binary or unknown. |
| content_length | null or integer 0–2,147,483,647; metadata only. |
| observed_at | Canonical UTC time, not later than as_of. |
| source_ref | Synthetic M05 label. |
| edge_hints | Array of up to 32 strictly validated fictional categorical hints. |

Header allowlist: content-security-policy, strict-transport-security,
x-frame-options, x-content-type-options, referrer-policy and
permissions-policy. Presence does not imply a secure configuration;
absence or unknown does not establish a vulnerability.

Status classes are success (2xx), redirection (3xx), client_error (4xx),
server_error (5xx). They are status classifications, not confirmation of
an actual service. 304 and other 3xx outside the explicit redirect code
set are not-followed, non-redirect observations under this contract.

For an explicit redirect status, missing/unknown destination blocks.
For a known catalog destination, re-evaluate M04 scope with the **origin
fixture method** (HEAD/GET); an off-scope result blocks. A matching
destination is eligible_not_followed. No redirect is followed, no route
is selected for a redirect or response fetched; no automatic task is
created. Validated origin metadata remains on a blocked redirect
result, but the destination value is not returned. Malformed origin
responses return no partial metadata.

## Edge and technology uncertainty

Each hint contains exactly kind, provider and source. Categories:
cdn, waf, reverse_proxy, load_balancer and technology. Providers are
fixed fictional labels fixture-provider-alpha/beta/gamma. Source
is fixture_header_tag or fixture_metadata_tag, not a real header value.
Each category reports unknown when no hints exist, unverified_hint when
one provider label occurs, ambiguous when different labels occur.
Multiple hints never establish a verified vendor or technology; identical
hints are deduplicated and counted. Evidence and labels are sorted;
record and result types are immutable. No vulnerability, real provider
identity, backend IP or protection effectiveness is inferred.

[Golden metadata](../tests/fixtures/http/metadata.json) and
[blocked redirect](../tests/fixtures/http/redirect.json) are fictional
examples; neither is captured network traffic.

## Verification and boundaries

```sh
python3 -I -B -m unittest discover -s tests -p 'test_*.py' -v
```

Tests exercise final status classes, explicit redirect codes, original
method scope check, unknown/off-scope/missing destinations, no redirect
follow, origin scope and route failure, presence-only headers,
content/freshness limits, fictional edge hints and uncertainty,
duplicate handling, blocked/malformed/oversized responses and no
socket/DNS/subprocess calls. Kali pin and CI policy unchanged.

M12 is a local fixture inventory only. No actual HTTP/TLS connection,
live WAF/CDN fingerprinting, origin probing, header value analysis,
network enforcement or M13 archive work. The local selector is not
an authorization token. M13 requires separate owner instruction.
