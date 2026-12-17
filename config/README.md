# Configuration

M04 documents the versioned [offline scope policy](../docs/scope-policy.md).
The [synthetic example](../tests/fixtures/scope/policy.json) is fictional; it
must not be treated as real permission. Private program policies, target data,
provider keys and proxy settings must stay outside public source control.

M07 publishes the [fixture capability catalog](fixture-capabilities.json); it
mirrors the fixed offline registry and is not a plugin or executable config.

M08 documents [offline route configuration](../docs/network-policy.md) and
fictional examples under tests/fixtures/routing. These are opaque in-process
fixtures, not real proxy settings or authorization.

M09 publishes the [fixture provider catalog](fixture-providers.json); no live
providers, API keys or provider endpoints are supported. See [provider replay](../docs/provider-replay.md).

No live runtime, real authorization verification, transport, or real provider/proxy
configuration exists.
