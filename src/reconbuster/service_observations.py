"""M11: scope-gated, budgeted synthetic DNS and service fixture observations.

Only in-memory response lookup. No sockets, resolver, scanner or real transport.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import re
from types import MappingProxyType

from . import dns_inventory, observation as model, routing, scope

VERSION = 1
MODE = model.MODE
MAX_REQUESTS = 16
MAX_BUDGET = 8
MAX_RESPONSE_BYTES = dns_inventory.MAX_BYTES
OPERATIONS = ("dns", "service")
FAILURES = ("unavailable", "timeout", "error")


@dataclass(frozen=True, slots=True)
class Target:
    id: str
    scope_selector: str
    method: str
    dns_owner: str | None
    port: int


# This is a fixed fictional catalog, not a user-controlled destination list.
_TARGETS = (
    Target("fixture-app", "https://app.example.test/public", "HEAD", "app.example.test", 443),
    Target("fixture-private", "https://app.example.test/public/private", "HEAD", "app.example.test", 443),
    Target("fixture-alias", "https://alias.example.test/public", "HEAD", "alias.example.test", 443),
    Target("fixture-blocked", "https://blocked.lab.example.test/", "HEAD", "blocked.lab.example.test", 443),
    Target("fixture-ipv4", "http://192.0.2.10/", "HEAD", None, 80),
    Target("fixture-ipv6", "https://[2001:db8:1::10]/", "GET", None, 443),
)
TARGETS = MappingProxyType({t.id: t for t in _TARGETS})


@dataclass(frozen=True, slots=True)
class Request:
    target_id: str
    operation: str


@dataclass(frozen=True, slots=True)
class FixtureResponse:
    target_id: str
    operation: str
    payload: bytes = field(repr=False)


@dataclass(frozen=True, slots=True)
class ServiceMetadata:
    target_id: str
    port: int
    transport: str
    state: str
    classification: str
    observed_at: str
    source_ref: str


@dataclass(frozen=True, slots=True)
class Step:
    status: str
    reason: str
    target_id: str | None = None
    operation: str | None = None
    dns_records: tuple[dns_inventory.Record, ...] = ()
    service: ServiceMetadata | None = None


@dataclass(frozen=True, slots=True)
class Run:
    status: str
    reason: str
    used: int = 0
    remaining: int | None = None
    steps: tuple[Step, ...] = ()


class _Invalid(ValueError):
    pass


def _require(condition, reason):
    if not condition:
        raise _Invalid(reason) from None


def _fields(value, keys):
    _require(type(value) is dict and set(value) == set(keys), "invalid_fields")


def _unique(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, "duplicate_field")
        result[key] = value
    return result


def _no_constant(value):
    raise _Invalid("invalid_json")


def _stamp(value):
    _require(type(value) is str and re.fullmatch(model.UTC_PATTERN, value) is not None,
             "invalid_timestamp")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        raise _Invalid("invalid_timestamp") from None


def _key(target_id, operation):
    _require(type(target_id) is str and target_id in TARGETS, "unknown_target")
    _require(type(operation) is str and operation in OPERATIONS, "unsupported_operation")
    return (target_id, operation)


def _table(responses):
    _require(type(responses) is tuple and len(responses) <= MAX_REQUESTS, "invalid_response_table")
    table = {}
    for item in responses:
        _require(type(item) is FixtureResponse, "invalid_response_table")
        key = _key(item.target_id, item.operation)
        _require(key not in table and type(item.payload) is bytes, "invalid_response_table")
        table[key] = item.payload
    return table


def _read(raw, target, operation, project_key, as_of, now):
    if len(raw) > MAX_RESPONSE_BYTES:
        return Step("oversized", "response_limit", target.id, operation)
    try:
        obj = json.loads(raw.decode("utf-8", errors="strict"),
                         object_pairs_hook=_unique, parse_constant=_no_constant)
        _fields(obj, ("version", "mode", "project_key", "target_id", "operation", "status", "data"))
        _require(type(obj["version"]) is int and obj["version"] == VERSION, "unsupported_version")
        _require(obj["mode"] == MODE and obj["project_key"] == project_key
                 and obj["target_id"] == target.id and obj["operation"] == operation, "context_mismatch")
        status, data = obj["status"], obj["data"]
        _require(type(status) is str, "invalid_status")
        if status in FAILURES:
            _require(data is None, "failure_with_data")
            return Step("failed", "fixture_" + status, target.id, operation)
        _require(status == "ok", "invalid_status")
        if operation == "dns":
            # Validate the full M10 contract and exact owner. Candidate data
            # is deliberately not returned, scheduled, followed or authorized.
            _require(type(data) is dict, "invalid_dns_data")
            raw_dns = json.dumps(data, ensure_ascii=True).encode("ascii")
            inventory = dns_inventory.ingest(raw_dns, project_key=project_key, mode=MODE, as_of=as_of)
            if inventory.status == "oversized":
                return Step("oversized", "dns_limit", target.id, operation)
            _require(inventory.status in ("valid", "empty"), "invalid_dns_data")
            _require(all(r.owner == target.dns_owner and r.classification == "literal"
                         for r in inventory.records), "dns_owner_mismatch")
            return Step("accepted" if inventory.records else "empty",
                        "dns_metadata" if inventory.records else "no_records",
                        target.id, operation, inventory.records)
        _fields(data, ("port", "transport", "state", "classification", "observed_at", "source_ref"))
        _require(type(data["port"]) is int and data["port"] == target.port
                 and data["transport"] == "tcp", "service_endpoint_mismatch")
        _require(type(data["state"]) is str and data["state"] in ("observed", "not_observed"),
                 "invalid_service_state")
        _require(data["classification"] in ("fixture_web", "unknown")
                 and (data["state"] == "observed" or data["classification"] == "unknown"),
                 "invalid_classification")
        _require(type(data["source_ref"]) is str
                 and re.fullmatch(model.FIXTURE_PATTERN, data["source_ref"]) is not None,
                 "invalid_source")
        _require(_stamp(data["observed_at"]) <= now, "future_record")
        service = ServiceMetadata(target.id, data["port"], data["transport"], data["state"],
                                  data["classification"], data["observed_at"], data["source_ref"])
        return Step("accepted", "service_metadata", target.id, operation, service=service)
    except _Invalid as exc:
        return Step("malformed", str(exc), target.id, operation)
    except (ValueError, RecursionError):
        return Step("malformed", "invalid_json", target.id, operation)


def observe(requests, responses, *, project_key, mode, as_of, budget,
            policy_text, route_config, routes=()):
    """Run one bounded synthetic plan. Stop at first denial or failure.

    A request consumes one unit only after fresh scope eligibility and
    before M08 mock route evaluation. Every such attempt counts, even if
    routing or response lookup fails. No network operation can occur.
    """
    if type(mode) is not str or mode != MODE:
        return Run("blocked", "mode_not_eligible")
    if type(project_key) is not str or re.fullmatch(model.FIXTURE_PATTERN, project_key) is None:
        return Run("blocked", "invalid_project")
    if type(budget) is not int or not 0 <= budget <= MAX_BUDGET:
        return Run("blocked", "invalid_budget")
    try:
        now = _stamp(as_of)
        _require(type(requests) is tuple and len(requests) <= MAX_REQUESTS, "invalid_request_plan")
        table = _table(responses)
    except _Invalid as exc:
        return Run("blocked", str(exc), remaining=budget)

    steps = []
    used = 0

    def finish(status, reason):
        return Run(status, reason, used, budget - used, tuple(steps))

    for request in requests:
        if used >= budget:
            return finish("quota_exhausted", "request_budget_exhausted")
        try:
            _require(type(request) is Request, "invalid_request")
            key = _key(request.target_id, request.operation)
            target = TARGETS[key[0]]
            operation = key[1]
            _require(operation != "dns" or target.dns_owner is not None, "dns_target_not_supported")
        except _Invalid as exc:
            steps.append(Step("blocked", str(exc)))
            return finish("blocked", str(exc))
        decision = scope.evaluate(policy_text, target=target.scope_selector, method=target.method,
                                  mode=MODE, as_of=as_of)
        if not decision.fixture_eligible:
            steps.append(Step("blocked", "scope_not_eligible", target.id, operation))
            return finish("blocked", "scope_not_eligible")
        used += 1
        route = routing.evaluate_fixture(route_config, policy_text,
                                         capability_id="fixture-inventory" if operation == "dns" else "fixture-metadata",
                                         target=target.scope_selector, method=target.method,
                                         mode=MODE, as_of=as_of, fixtures=routes)
        if route.status != "fixture_success":
            steps.append(Step("blocked", "route_not_eligible", target.id, operation))
            return finish("blocked", "route_not_eligible")
        if key not in table:
            steps.append(Step("failed", "missing_response", target.id, operation))
            return finish("failed", "missing_response")
        result = _read(table[key], target, operation, project_key, as_of, now)
        steps.append(result)
        if result.status not in ("accepted", "empty"):
            return finish(result.status, result.reason)
    return finish("complete", "fixture_plan_complete")
