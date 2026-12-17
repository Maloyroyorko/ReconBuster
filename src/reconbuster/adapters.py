"""M07: offline fixture adapter result SDK; no dispatch or plugin execution."""

from dataclasses import dataclass
import json
import re
from types import MappingProxyType

from . import observation as model

CONTRACT_VERSION = 1
MAX_OUTPUT_BYTES = 256 * 1024
MAX_RECORDS = 64
MAX_ENVELOPE_DEPTH = 2
ELIGIBLE_MODE = model.MODE
DEFERRED_MODES = ("offline_import", "public_provider", "authorized_active")
FAILURE_REASONS = ("fixture_unavailable", "fixture_timeout", "fixture_error")


@dataclass(frozen=True, slots=True)
class Capability:
    id: str
    observation_kind: str
    mode: str = ELIGIBLE_MODE


_CAPABILITIES = (
    Capability("fixture-coverage", "coverage"),
    Capability("fixture-inventory", "asset_inventory"),
    Capability("fixture-metadata", "metadata"),
)
REGISTRY = MappingProxyType({item.id: item for item in _CAPABILITIES})


def catalog():
    """Fresh machine-readable contract and eligible/deferred modes."""
    return {
        "contract_version": CONTRACT_VERSION,
        "observation_schema_version": model.CURRENT_VERSION,
        "eligible_modes": [ELIGIBLE_MODE],
        "deferred_modes": list(DEFERRED_MODES),
        "limits": {"output_bytes": MAX_OUTPUT_BYTES, "records": MAX_RECORDS},
        "capabilities": [
            {"id": item.id, "observation_kind": item.observation_kind,
             "mode": item.mode} for item in _CAPABILITIES
        ],
    }


@dataclass(frozen=True, slots=True)
class Result:
    status: str
    reason: str
    records: tuple[model.ObservationRecord, ...] = ()


def _reject(status, reason):
    return Result(status, reason)


def _unique_fields(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate_field")
        obj[key] = value
    return obj


def _no_constant(value):
    raise ValueError("invalid_constant")


def _bounded_envelope(text):
    # Record JSON is conveyed as a string, so envelope nesting is only
    # object -> array. Count structural characters outside quoted strings.
    depth = 0
    quoted = False
    escaped = False
    for c in text:
        if quoted:
            if escaped:
                escaped = False
            elif c == "\\":
                escaped = True
            elif c == '"':
                quoted = False
        elif c == '"':
            quoted = True
        elif c in "[{":
            depth += 1
            if depth > MAX_ENVELOPE_DEPTH:
                raise ValueError("envelope_depth")
        elif c in "]}":
            depth -= 1
            if depth < 0:
                raise ValueError("envelope_depth")


def validate_result(capability_id, mode, project_key, raw):
    """Validate supplied mock bytes, not an executable adapter invocation.

    Only fixed capability IDs and synthetic project labels are eligible.
    Return a closed set of states/reasons, with no raw bytes or partial records
    in a rejection. Even an empty/failed envelope must match its context.
    """
    if type(mode) is not str or mode != ELIGIBLE_MODE:
        return _reject("blocked", "mode_not_eligible")
    if type(capability_id) is not str or capability_id not in REGISTRY:
        return _reject("blocked", "unknown_capability")
    capability = REGISTRY[capability_id]
    if type(project_key) is not str or re.fullmatch(model.FIXTURE_PATTERN, project_key) is None:
        return _reject("blocked", "invalid_project")
    if type(raw) is not bytes:
        return _reject("malformed", "invalid_output_type")
    if len(raw) > MAX_OUTPUT_BYTES:
        return _reject("oversized", "output_limit")
    if not raw:
        return _reject("malformed", "missing_envelope")
    try:
        text = raw.decode("utf-8", errors="strict")
        _bounded_envelope(text)
        obj = json.loads(text, object_pairs_hook=_unique_fields,
                         parse_constant=_no_constant)
    except (UnicodeError, ValueError, RecursionError):
        return _reject("malformed", "invalid_envelope")
    if type(obj) is not dict or set(obj) != {
            "contract_version", "capability_id", "mode", "project_key",
            "status", "reason", "records"}:
        return _reject("malformed", "invalid_fields")
    if type(obj["contract_version"]) is not int or obj["contract_version"] != CONTRACT_VERSION:
        return _reject("malformed", "unsupported_contract")
    if (type(obj["capability_id"]) is not str or obj["capability_id"] != capability_id
            or type(obj["mode"]) is not str or obj["mode"] != mode
            or type(obj["project_key"]) is not str or obj["project_key"] != project_key):
        return _reject("malformed", "context_mismatch")
    records = obj["records"]
    if type(records) is not list:
        return _reject("malformed", "invalid_records")
    if len(records) > MAX_RECORDS:
        return _reject("oversized", "record_limit")
    if obj["status"] == "failed":
        if records or type(obj["reason"]) is not str or obj["reason"] not in FAILURE_REASONS:
            return _reject("malformed", "invalid_failure")
        return _reject("failed", obj["reason"])
    if obj["status"] != "ok" or obj["reason"] is not None:
        return _reject("malformed", "invalid_status")
    if not records:
        return _reject("empty", "no_records")

    accepted = {}
    for record_text in records:
        if type(record_text) is not str:
            return _reject("malformed", "invalid_record")
        if len(record_text) > model.MAX_RECORD_CHARS:
            return _reject("oversized", "record_size_limit")
        try:
            record = model.parse_record(record_text)
        except model.ObservationError:
            return _reject("malformed", "invalid_record")
        if (record.project_key != project_key
                or record.mode != capability.mode
                or record.observation.kind != capability.observation_kind):
            return _reject("malformed", "record_context_mismatch")
        identity = record.observation.id
        if identity in accepted:
            return _reject("malformed", "duplicate_observation")
        accepted[identity] = record
    return Result("valid", "accepted", tuple(accepted[key] for key in sorted(accepted)))
