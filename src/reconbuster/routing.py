"""M08: fail-closed, offline route policy and in-process fixture simulation.

No socket, DNS, endpoint, credential resolution, tool invocation or transport.
A fixture success is not authorization or proof of a real proxy connection.
"""

from dataclasses import dataclass, field
import json
import re

from . import adapters, scope

VERSION = 1
MODE = "offline_fixture"
DISABLED = "disabled"
DIRECT = "direct_fixture"
REQUIRED = "required_proxy_fixture"
PROTOCOLS = ("http", "https", "socks5")
MAX_CONFIG_CHARS = 8192
MAX_FIXTURES = 8
OUTCOMES = ("success", "unavailable", "timeout", "tls_failed", "auth_failed")
_ROUTE = re.compile(r"fixture-route-[a-z0-9][a-z0-9-]{0,39}\Z")
_CREDENTIAL = re.compile(r"fixture-credential-[a-z0-9][a-z0-9-]{0,39}\Z")


class _Invalid(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class FixtureRoute:
    """An in-memory mock response, not a proxy or a credential store."""

    kind: str
    route_id: str | None = field(repr=False)
    protocol: str | None
    credential_ref: str | None = field(repr=False)
    outcome: str


@dataclass(frozen=True, slots=True)
class RouteDecision:
    status: str
    reason: str
    attempts: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True, repr=False)
class _Config:
    routing: str
    route_id: str | None = None
    protocol: str | None = None
    credential_ref: str | None = None


def _require(condition):
    if not condition:
        raise _Invalid("invalid_fixture_configuration")


def _fields(obj, names):
    _require(type(obj) is dict and set(obj) == set(names))


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        _require(key not in obj)
        obj[key] = value
    return obj


def _no_constant(value):
    raise _Invalid("invalid_constant")


def _label(value, pattern):
    return type(value) is str and pattern.fullmatch(value) is not None


def _credential(value):
    return value is None or _label(value, _CREDENTIAL)


def _parse_config(text):
    if text is None:
        return _Config(DISABLED)
    _require(type(text) is str and len(text) <= MAX_CONFIG_CHARS)
    obj = json.loads(text, object_pairs_hook=_unique, parse_constant=_no_constant)
    _fields(obj, ("version", "mode", "routing", "verify_tls", "route"))
    _require(type(obj["version"]) is int and obj["version"] == VERSION)
    _require(type(obj["mode"]) is str and obj["mode"] == MODE)
    _require(obj["verify_tls"] is True)
    kind, route = obj["routing"], obj["route"]
    _require(type(kind) is str and kind in (DISABLED, DIRECT, REQUIRED))
    if kind != REQUIRED:
        _require(route is None)
        return _Config(kind)
    _fields(route, ("id", "protocol", "owner_approved", "credential_ref"))
    _require(route["owner_approved"] is True)
    _require(_label(route["id"], _ROUTE))
    _require(type(route["protocol"]) is str and route["protocol"] in PROTOCOLS)
    _require(_credential(route["credential_ref"]))
    return _Config(kind, route["id"], route["protocol"], route["credential_ref"])


def _fixture_table(fixtures):
    _require(type(fixtures) is tuple and len(fixtures) <= MAX_FIXTURES)
    table = {}
    for item in fixtures:
        _require(type(item) is FixtureRoute)
        _require(type(item.kind) is str and item.kind in (DIRECT, REQUIRED))
        _require(type(item.outcome) is str and item.outcome in OUTCOMES)
        if item.kind == DIRECT:
            _require(item.route_id is None and item.protocol is None
                     and item.credential_ref is None and item.outcome != "auth_failed")
        else:
            _require(_label(item.route_id, _ROUTE))
            _require(type(item.protocol) is str and item.protocol in PROTOCOLS)
            _require(_credential(item.credential_ref))
        key = (item.kind, item.route_id, item.protocol)
        _require(key not in table)
        table[key] = item
    return table


def evaluate_fixture(config_text, policy_text, *, capability_id, target,
                     method, mode, as_of, fixtures=()):
    """Evaluate fresh scope and one selected in-process route fixture.

    The only attempted operation is a mock table lookup. A required proxy
    never selects direct or a different route, even when present in fixtures.
    Results contain only fixed reason/status/attempt labels, never raw input.
    """
    if type(mode) is not str or mode != MODE:
        return RouteDecision("blocked", "mode_not_eligible")
    if (type(capability_id) is not str or capability_id not in adapters.REGISTRY
            or adapters.REGISTRY[capability_id].mode != MODE):
        return RouteDecision("blocked", "capability_not_eligible")
    try:
        config = _parse_config(config_text)
    except (ValueError, RecursionError):
        return RouteDecision("blocked", "invalid_configuration")
    if config.routing == DISABLED:
        return RouteDecision("blocked", "routing_disabled")
    decision = scope.evaluate(policy_text, target=target, method=method,
                              mode=mode, as_of=as_of)
    if not decision.fixture_eligible:
        # Do not propagate policy IDs, target, authority or raw reason details.
        return RouteDecision("blocked", "scope_not_eligible")
    try:
        table = _fixture_table(fixtures)
    except _Invalid:
        return RouteDecision("blocked", "invalid_route_fixture")
    attempts = (config.routing,)
    item = table.get((config.routing, config.route_id, config.protocol))
    if item is None:
        return RouteDecision("blocked", "route_unavailable", attempts)
    if config.credential_ref != item.credential_ref:
        return RouteDecision("blocked", "credential_reference_mismatch", attempts)
    if item.outcome != "success":
        return RouteDecision("blocked", "route_" + item.outcome, attempts)
    return RouteDecision("fixture_success", "fixture_route_matched", attempts)
