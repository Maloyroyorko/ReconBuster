"""M12: scope-gated HTTP and edge metadata replay; no HTTP client or signatures."""

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import re

from . import observation as model, routing, scope, service_observations

VERSION = 1
MODE = model.MODE
MAX_BYTES = 64 * 1024
MAX_HINTS = 32
MAX_CONTENT_LENGTH = 2**31 - 1
REDIRECT_CODES = (301, 302, 303, 307, 308)
HEADERS = ("content-security-policy", "strict-transport-security", "x-frame-options",
           "x-content-type-options", "referrer-policy", "permissions-policy")
HEADER_STATES = ("present", "absent", "unknown")
CONTENT_KINDS = ("html", "json", "text", "binary", "unknown")
EDGE_KINDS = ("cdn", "waf", "reverse_proxy", "load_balancer", "technology")
PROVIDERS = ("fixture-provider-alpha", "fixture-provider-beta", "fixture-provider-gamma")
HINT_SOURCES = ("fixture_header_tag", "fixture_metadata_tag")
FAILURES = ("unavailable", "timeout", "error")


@dataclass(frozen=True, slots=True)
class Indicator:
    kind: str
    conclusion: str
    providers: tuple[str, ...] = ()
    evidence: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class Metadata:
    target_id: str
    status_code: int
    status_class: str
    headers: tuple[tuple[str, str], ...]
    content_kind: str
    content_length: int | None
    observed_at: str
    source_ref: str
    indicators: tuple[Indicator, ...]
    duplicate_hints: int


@dataclass(frozen=True, slots=True)
class Inventory:
    status: str
    reason: str
    metadata: Metadata | None = None
    redirect_state: str = "not_assessed"
    redirect_target_id: str | None = None


class _Invalid(ValueError):
    pass


def _require(condition, code):
    if not condition:
        raise _Invalid(code) from None


def _fields(value, keys):
    _require(type(value) is dict and set(value) == set(keys), "invalid_fields")


def _unique(pairs):
    d = {}
    for k, v in pairs:
        _require(k not in d, "duplicate_field")
        d[k] = v
    return d


def _no_constant(value):
    raise _Invalid("invalid_json")


def _stamp(value):
    _require(type(value) is str and re.fullmatch(model.UTC_PATTERN, value) is not None,
             "invalid_timestamp")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        raise _Invalid("invalid_timestamp") from None


def _indicators(hints):
    _require(type(hints) is list, "invalid_hints")
    _require(len(hints) <= MAX_HINTS, "hint_limit")
    groups = {kind: set() for kind in EDGE_KINDS}
    duplicates = 0
    for hint in hints:
        _fields(hint, ("kind", "provider", "source"))
        kind, provider, source = hint["kind"], hint["provider"], hint["source"]
        _require(type(kind) is str and kind in EDGE_KINDS, "invalid_hint_kind")
        _require(type(provider) is str and provider in PROVIDERS, "invalid_hint_provider")
        _require(type(source) is str and source in HINT_SOURCES, "invalid_hint_source")
        item = (provider, source)
        if item in groups[kind]:
            duplicates += 1
        groups[kind].add(item)
    indicators = []
    for kind in EDGE_KINDS:
        evidence = tuple(sorted(groups[kind]))
        providers = tuple(sorted({provider for provider, _ in evidence}))
        conclusion = "unknown" if not providers else "unverified_hint" if len(providers) == 1 else "ambiguous"
        indicators.append(Indicator(kind, conclusion, providers, evidence))
    return tuple(indicators), duplicates


def inspect(raw, *, target_id, project_key, mode, as_of, policy_text,
            route_config, routes=()):
    """Read exactly one supplied synthetic response after fresh policy gates.

    Redirects are evaluated as metadata only and are never followed. Scope
    eligibility uses the original fixture method, not arbitrary input.
    """
    if type(mode) is not str or mode != MODE:
        return Inventory("blocked", "mode_not_eligible")
    if type(project_key) is not str or re.fullmatch(model.FIXTURE_PATTERN, project_key) is None:
        return Inventory("blocked", "invalid_project")
    if type(target_id) is not str or target_id not in service_observations.TARGETS:
        return Inventory("blocked", "unknown_target")
    try:
        now = _stamp(as_of)
    except _Invalid:
        return Inventory("blocked", "invalid_evaluation_time")
    target = service_observations.TARGETS[target_id]
    decision = scope.evaluate(policy_text, target=target.scope_selector, method=target.method,
                              mode=MODE, as_of=as_of)
    if not decision.fixture_eligible:
        return Inventory("blocked", "scope_not_eligible")
    route = routing.evaluate_fixture(route_config, policy_text, capability_id="fixture-metadata",
                                     target=target.scope_selector, method=target.method,
                                     mode=MODE, as_of=as_of, fixtures=routes)
    if route.status != "fixture_success":
        return Inventory("blocked", "route_not_eligible")
    if type(raw) is not bytes:
        return Inventory("malformed", "invalid_input_type")
    if len(raw) > MAX_BYTES:
        return Inventory("oversized", "response_limit")
    try:
        obj = json.loads(raw.decode("utf-8", errors="strict"),
                         object_pairs_hook=_unique, parse_constant=_no_constant)
        _fields(obj, ("version", "mode", "project_key", "target_id", "status", "data"))
        _require(type(obj["version"]) is int and obj["version"] == VERSION, "unsupported_version")
        _require(obj["mode"] == MODE and obj["project_key"] == project_key
                 and obj["target_id"] == target.id, "context_mismatch")
        status, data = obj["status"], obj["data"]
        _require(type(status) is str, "invalid_status")
        if status in FAILURES:
            _require(data is None, "failure_with_data")
            return Inventory("failed", "fixture_" + status)
        _require(status == "ok", "invalid_status")
        _fields(data, ("status_code", "redirect_target", "headers", "content_kind",
                       "content_length", "observed_at", "source_ref", "edge_hints"))
        code = data["status_code"]
        _require(type(code) is int and 200 <= code <= 599, "invalid_status_code")
        redirect = data["redirect_target"]
        _require(redirect is None or (type(redirect) is str and len(redirect) <= 256),
                 "invalid_redirect")
        _require(code in REDIRECT_CODES or redirect is None, "unexpected_redirect")
        headers = data["headers"]
        _fields(headers, HEADERS)
        _require(all(type(state) is str and state in HEADER_STATES
                     for state in headers.values()), "invalid_header_state")
        kind, length = data["content_kind"], data["content_length"]
        _require(type(kind) is str and kind in CONTENT_KINDS, "invalid_content_kind")
        _require(length is None or (type(length) is int and 0 <= length <= MAX_CONTENT_LENGTH),
                 "invalid_content_length")
        source = data["source_ref"]
        _require(type(source) is str and re.fullmatch(model.FIXTURE_PATTERN, source) is not None,
                 "invalid_source")
        observed_at = data["observed_at"]
        _require(_stamp(observed_at) <= now, "future_record")
        indicators, duplicates = _indicators(data["edge_hints"])
        status_class = {2: "success", 3: "redirection", 4: "client_error", 5: "server_error"}[code // 100]
        metadata = Metadata(target.id, code, status_class, tuple(sorted(headers.items())),
                            kind, length, observed_at, source, indicators, duplicates)
    except _Invalid as exc:
        return Inventory("oversized" if str(exc) == "hint_limit" else "malformed", str(exc))
    except (ValueError, RecursionError):
        return Inventory("malformed", "invalid_json")

    # Only origin metadata survived validation; no response is read for a
    # redirect target. No authorization or verified vendor claim is implied.
    if code not in REDIRECT_CODES:
        return Inventory("accepted", "http_metadata", metadata, "not_redirect")
    if redirect is None or redirect not in service_observations.TARGETS:
        return Inventory("blocked", "redirect_not_eligible", metadata,
                         "missing_destination" if redirect is None else "unknown_destination")
    destination = service_observations.TARGETS[redirect]
    decision = scope.evaluate(policy_text, target=destination.scope_selector, method=target.method,
                              mode=MODE, as_of=as_of)
    if not decision.fixture_eligible:
        return Inventory("blocked", "redirect_not_eligible", metadata, "off_scope")
    return Inventory("accepted", "http_metadata", metadata, "eligible_not_followed", destination.id)
