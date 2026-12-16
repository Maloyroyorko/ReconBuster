"""M04: pure, local authorization-policy decisions for synthetic fixtures.

No DNS resolution, network I/O, adapter invocation, or credential handling.
An eligible decision permits only a synthetic fixture operation.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import ipaddress
import json
import re

VERSION = 1
MODE = "offline_fixture"
MAX_POLICY = 65536
MAX_RULES = 128
MAX_TARGET = 2048
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")
_TLD = re.compile(r"[a-z]{2,63}\Z")
_SEGMENT = re.compile(r"[A-Za-z0-9._~-]+\Z")
_URI = re.compile(r"(https?)://([^/]+)(/.*)?\Z")
_PORT = re.compile(r"[1-9][0-9]{0,4}\Z")
_UTC = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")


class PolicyError(ValueError):
    """Invalid policy; details must not include policy contents."""


@dataclass(frozen=True)
class Decision:
    status: str
    reason: str
    policy_id: str | None = None
    policy_version: int | None = None
    policy_digest: str | None = None
    rule_ids: tuple[str, ...] = ()

    @property
    def fixture_eligible(self) -> bool:
        return self.status == "eligible"


@dataclass(frozen=True)
class _Host:
    kind: str
    value: str


@dataclass(frozen=True)
class _Rule:
    id: str
    host: _Host
    paths: tuple[str, ...]
    scheme: str | None = None
    ports: tuple[int, ...] = ()
    methods: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Policy:
    id: str
    digest: str
    valid_from: datetime
    valid_until: datetime
    allow: tuple[_Rule, ...]
    exclude: tuple[_Rule, ...]


@dataclass(frozen=True)
class _Target:
    scheme: str
    host: _Host
    port: int
    path: str


def _require(ok):
    if not ok:
        raise PolicyError("invalid policy or ambiguous identifier")


def _fields(value, expected):
    _require(type(value) is dict and set(value) == set(expected))


def _list(value, maximum=MAX_RULES):
    _require(type(value) is list and len(value) <= maximum)
    return value


def _identifier(value):
    _require(type(value) is str and _ID.fullmatch(value) is not None)
    return value


def _stamp(value):
    _require(type(value) is str and _UTC.fullmatch(value) is not None)
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise PolicyError("invalid UTC timestamp") from exc


def _dns(value):
    _require(type(value) is str and value.isascii() and len(value) <= 253)
    canonical = value.lower()
    labels = canonical.split(".")
    _require(len(labels) >= 2 and _TLD.fullmatch(labels[-1]) is not None)
    _require(all(_LABEL.fullmatch(label) and not label.startswith("xn--")
                 for label in labels))
    return canonical


def _ip(value):
    _require(type(value) is str and value.isascii() and "%" not in value)
    try:
        result = ipaddress.ip_address(value)
    except ValueError as exc:
        raise PolicyError("invalid IP literal") from exc
    _require(not (result.version == 6 and result.ipv4_mapped is not None))
    return str(result)


def _host_rule(value):
    _fields(value, {"kind", "value"})
    kind, raw = value["kind"], value["value"]
    _require(type(kind) is str and type(raw) is str)
    if kind in ("dns_exact", "dns_descendants"):
        return _Host(kind, _dns(raw))
    if kind == "ip_exact":
        return _Host(kind, _ip(raw))
    if kind == "ip_network":
        _require(raw.isascii() and "%" not in raw and raw.count("/") == 1)
        _require(re.fullmatch(r"[1-9][0-9]{0,2}", raw.split("/")[1]) is not None)
        try:
            net = ipaddress.ip_network(raw, strict=True)
        except ValueError as exc:
            raise PolicyError("invalid IP network") from exc
        _require(net.prefixlen > 0)
        # IPv4-mapped IPv6 addresses are intentionally unsupported.
        if net.version == 6:
            _require(not net.overlaps(ipaddress.ip_network("::ffff:0:0/96")))
        return _Host(kind, str(net))
    raise PolicyError("unsupported host rule")


def _path(value, prefix=False):
    _require(type(value) is str and value.startswith("/") and len(value) <= MAX_TARGET)
    if value == "/":
        return value
    _require("//" not in value)
    if prefix:
        _require(not value.endswith("/"))
    segments = value.strip("/").split("/")
    _require(all(_SEGMENT.fullmatch(seg) and seg not in (".", "..") for seg in segments))
    return value


def _unique(values):
    _require(len(values) == len(set(values)))
    return tuple(values)


def _rule(value, exclusion):
    expected = {"id", "host", "paths"}
    if not exclusion:
        expected |= {"scheme", "ports", "methods"}
    _fields(value, expected)
    name = _identifier(value["id"])
    host = _host_rule(value["host"])
    paths = _unique([_path(path, prefix=True) for path in _list(value["paths"], 32)])
    _require(bool(paths))
    if exclusion:
        return _Rule(name, host, paths)
    scheme = value["scheme"]
    _require(type(scheme) is str and scheme in ("http", "https"))
    ports = _list(value["ports"], 32)
    methods = _list(value["methods"], 2)
    _require(bool(ports) and all(type(port) is int and 1 <= port <= 65535 for port in ports))
    _require(bool(methods) and all(type(method) is str and method in ("GET", "HEAD")
                                  for method in methods))
    return _Rule(name, host, paths, scheme, _unique(ports), _unique(methods))


def _no_duplicate_keys(pairs):
    output = {}
    for key, value in pairs:
        _require(key not in output)
        output[key] = value
    return output


def _policy(text):
    _require(type(text) is str and len(text) <= MAX_POLICY)
    try:
        value = json.loads(text, object_pairs_hook=_no_duplicate_keys)
    except (ValueError, RecursionError) as exc:
        raise PolicyError("invalid policy JSON") from exc
    _fields(value, {"version", "policy_id", "authority_ref", "mode",
                    "valid_from", "valid_until", "allow", "exclude"})
    _require(type(value["version"]) is int and value["version"] == VERSION)
    _require(value["mode"] == MODE)
    name = _identifier(value["policy_id"])
    _identifier(value["authority_ref"])
    start, end = _stamp(value["valid_from"]), _stamp(value["valid_until"])
    _require(start < end)
    allowed = tuple(_rule(rule, False) for rule in _list(value["allow"]))
    excluded = tuple(_rule(rule, True) for rule in _list(value["exclude"]))
    _unique([rule.id for rule in allowed + excluded])
    # Stable for whitespace/key-order changes; list ordering is part of the policy.
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    digest = hashlib.sha256(canonical.encode("ascii")).hexdigest()
    return _Policy(name, digest, start, end, allowed, excluded)


def _target(url):
    # Use a deliberately narrow, ASCII-only grammar rather than relying on a
    # permissive general URL parser. Noncanonical forms require human review.
    _require(type(url) is str and 0 < len(url) <= MAX_TARGET and url.isascii())
    _require(all(33 <= ord(char) <= 126 for char in url))
    _require(not any(char in url for char in ("%", "\\", "@", "?", "#")))
    match = _URI.fullmatch(url)
    _require(match is not None)
    scheme, authority, path = match.groups()
    path = _path(path or "/")
    if authority.startswith("["):
        bracket = re.fullmatch(r"\[([^\]]+)\](?::([0-9]+))?", authority)
        _require(bracket is not None)
        literal, port_text = bracket.groups()
        canonical = _ip(literal)
        _require(":" in canonical)
        host = _Host("ip_exact", canonical)
    else:
        ordinary = re.fullmatch(r"([^:]+)(?::([0-9]+))?", authority)
        _require(ordinary is not None)
        literal, port_text = ordinary.groups()
        try:
            address = _ip(literal)
        except PolicyError:
            host = _Host("dns_exact", _dns(literal))
        else:
            _require(":" not in address)
            host = _Host("ip_exact", address)
    if port_text is None:
        port = 443 if scheme == "https" else 80
    else:
        _require(_PORT.fullmatch(port_text) is not None)
        port = int(port_text)
        _require(port <= 65535)
    return _Target(scheme, host, port, path)


def _host_matches(rule, target):
    if rule.kind == "dns_exact":
        return target.kind == "dns_exact" and target.value == rule.value
    if rule.kind == "dns_descendants":
        return target.kind == "dns_exact" and target.value.endswith("." + rule.value)
    if rule.kind == "ip_exact":
        return target.kind == "ip_exact" and target.value == rule.value
    if rule.kind == "ip_network" and target.kind == "ip_exact":
        address = ipaddress.ip_address(target.value)
        network = ipaddress.ip_network(rule.value)
        return address.version == network.version and address in network
    return False


def _path_matches(prefix, path):
    return prefix == "/" or prefix == path or path.startswith(prefix + "/")


def _matches(rule, target):
    return _host_matches(rule.host, target.host) and any(
        _path_matches(prefix, target.path) for prefix in rule.paths)


def evaluate(policy_text, *, target, method, mode, as_of):
    """Return a deterministic, redacted eligibility decision for an offline fixture.

    No ambient time lookup; caller must supply an explicit canonical UTC time.
    Neither an eligible result nor policy metadata authorizes actual egress.
    """
    if type(mode) is not str or mode != MODE:
        return Decision("deny", "mode_not_supported")
    if policy_text is None:
        return Decision("deny", "missing_policy")
    try:
        policy = _policy(policy_text)
    except PolicyError:
        return Decision("deny", "invalid_policy")

    def decision(status, reason, rules=()):
        return Decision(status, reason, policy.id, VERSION, policy.digest, tuple(sorted(rules)))

    try:
        now = _stamp(as_of)
    except PolicyError:
        return decision("review", "ambiguous_evaluation_time")
    if now < policy.valid_from:
        return decision("deny", "policy_not_yet_valid")
    if now >= policy.valid_until:
        return decision("deny", "policy_expired")
    if type(method) is not str or method not in ("GET", "HEAD"):
        return decision("deny", "method_not_supported")
    try:
        parsed = _target(target)
    except PolicyError:
        return decision("review", "ambiguous_target")
    # Explicit exclusions dominate all allows, independent of rule order.
    exclusions = [rule.id for rule in policy.exclude if _matches(rule, parsed)]
    if exclusions:
        return decision("deny", "explicit_exclusion", exclusions)
    allowed = [rule.id for rule in policy.allow if _matches(rule, parsed)
               and rule.scheme == parsed.scheme and parsed.port in rule.ports
               and method in rule.methods]
    if not allowed:
        return decision("deny", "no_matching_allow")
    return decision("eligible", "fixture_scope_match", allowed)
