"""M09: bounded replay of synthetic public-provider responses, entirely offline."""

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import re
from types import MappingProxyType

from . import adapters, observation as model

VERSION = 1
MODE = model.MODE
MAX_RESPONSES = 16
MAX_RESPONSE_BYTES = adapters.MAX_OUTPUT_BYTES
MAX_RECORDS = adapters.MAX_RECORDS
MAX_REPLAY_RECORDS = 256
MAX_AGE_SECONDS = 365 * 24 * 60 * 60
FAILURES = ("rate_limited", "unavailable", "auth_failed", "timeout", "error")


@dataclass(frozen=True, slots=True)
class Provider:
    id: str
    capability_id: str
    key_required: bool
    max_requests: int


_PROVIDERS = (
    Provider("fixture-provider-coverage", "fixture-coverage", False, 4),
    Provider("fixture-provider-metadata", "fixture-metadata", True, 8),
)
REGISTRY = MappingProxyType({p.id: p for p in _PROVIDERS})


def catalog():
    return {
        "version": VERSION,
        "mode": MODE,
        "limits": {"responses": MAX_RESPONSES, "response_bytes": MAX_RESPONSE_BYTES,
                   "records_per_response": MAX_RECORDS, "unique_records": MAX_REPLAY_RECORDS,
                   "max_age_seconds": MAX_AGE_SECONDS},
        "providers": [{"id": p.id, "capability_id": p.capability_id,
                       "key_required": p.key_required, "max_requests": p.max_requests}
                      for p in _PROVIDERS],
    }


@dataclass(frozen=True, slots=True)
class Batch:
    status: str
    reason: str
    within_age: int = 0
    stale: int = 0
    duplicates: int = 0


@dataclass(frozen=True, slots=True)
class Replay:
    status: str
    reason: str
    used: int = 0
    remaining: int | None = None
    batches: tuple[Batch, ...] = ()
    within_age: tuple[model.ObservationRecord, ...] = ()
    stale: tuple[model.ObservationRecord, ...] = ()


class _Reject(ValueError):
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status, self.reason = status, reason


def _reject(status, reason):
    raise _Reject(status, reason) from None


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate_field")
        obj[key] = value
    return obj


def _no_constant(value):
    raise ValueError("invalid_constant")


def _stamp(value):
    if type(value) is not str or re.fullmatch(model.UTC_PATTERN, value) is None:
        raise ValueError("invalid_timestamp")
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _parse(raw, provider, project_key):
    if type(raw) is not bytes:
        _reject("malformed", "invalid_response_type")
    if len(raw) > MAX_RESPONSE_BYTES:
        _reject("oversized", "response_limit")
    try:
        text = raw.decode("utf-8", errors="strict")
        # Bounded byte count and caught parser recursion; record JSON strings
        # are validated separately by the M07 boundary.
        obj = json.loads(text, object_pairs_hook=_unique, parse_constant=_no_constant)
    except (ValueError, RecursionError):
        _reject("malformed", "invalid_response")
    if type(obj) is not dict or set(obj) != {
            "version", "provider_id", "mode", "project_key", "status", "records"}:
        _reject("malformed", "invalid_fields")
    if type(obj["version"]) is not int or obj["version"] != VERSION:
        _reject("malformed", "unsupported_version")
    if (obj["provider_id"] != provider.id or obj["mode"] != MODE
            or obj["project_key"] != project_key):
        _reject("malformed", "context_mismatch")
    status, records = obj["status"], obj["records"]
    if type(status) is not str or type(records) is not list:
        _reject("malformed", "invalid_fields")
    if len(records) > MAX_RECORDS:
        _reject("oversized", "record_limit")
    if status in FAILURES:
        if records:
            _reject("malformed", "failure_with_records")
        _reject("rate_limited" if status == "rate_limited" else "failed",
                "provider_" + status)
    if status != "ok":
        _reject("malformed", "invalid_status")
    return records


def _normalize(text, provider, project_key):
    if type(text) is not str:
        _reject("malformed", "invalid_record")
    if len(text) > model.MAX_RECORD_CHARS:
        _reject("oversized", "record_size_limit")
    # M07 is deliberately used on each record separately: M09 detects exact
    # duplicates across and within batches instead of treating them as errors.
    envelope = {
        "contract_version": adapters.CONTRACT_VERSION,
        "capability_id": provider.capability_id, "mode": MODE,
        "project_key": project_key, "status": "ok", "reason": None,
        "records": [text],
    }
    result = adapters.validate_result(
        provider.capability_id, MODE, project_key,
        json.dumps(envelope, ensure_ascii=True).encode("ascii"))
    if result.status != "valid":
        _reject("oversized" if result.status == "oversized" else "malformed",
                "invalid_adapter_record")
    record = result.records[0]
    if record.provenance.source_ref != provider.id:
        _reject("malformed", "provider_provenance_mismatch")
    return record


def replay(provider_id, project_key, *, mode, as_of, max_age_seconds,
           quota, key_available, responses):
    """Replay one bounded sequence, never fetch, retry, sleep or resolve keys.

    Accounting is per invocation, not a durable or live provider quota.
    Every examined response consumes one simulated request, including failures.
    An invalid batch commits nothing; earlier accepted batches are retained.
    """
    if type(mode) is not str or mode != MODE:
        return Replay("blocked", "mode_not_eligible")
    if type(provider_id) is not str or provider_id not in REGISTRY:
        return Replay("blocked", "unknown_provider")
    provider = REGISTRY[provider_id]
    if type(project_key) is not str or re.fullmatch(model.FIXTURE_PATTERN, project_key) is None:
        return Replay("blocked", "invalid_project")
    if (type(quota) is not int or not 0 <= quota <= provider.max_requests
            or type(max_age_seconds) is not int or not 0 <= max_age_seconds <= MAX_AGE_SECONDS
            or type(key_available) is not bool):
        return Replay("blocked", "invalid_replay_settings")
    try:
        now = _stamp(as_of)
    except ValueError:
        return Replay("blocked", "invalid_evaluation_time")
    if type(responses) is not tuple or len(responses) > MAX_RESPONSES:
        return Replay("blocked", "invalid_response_sequence", remaining=quota)
    if provider.key_required and not key_available:
        return Replay("blocked", "missing_key", remaining=quota)
    accepted = {}
    batches = []
    used = 0

    def finish(status, reason):
        ordered = [accepted[k] for k in sorted(accepted)]
        return Replay(status, reason, used, quota - used, tuple(batches),
                      tuple(record for record, stale in ordered if not stale),
                      tuple(record for record, stale in ordered if stale))

    for raw in responses:
        if used >= quota:
            return finish("quota_exhausted", "request_budget_exhausted")
        used += 1
        pending = {}
        duplicates = 0
        try:
            records = _parse(raw, provider, project_key)
            for text in records:
                record = _normalize(text, provider, project_key)
                collected = _stamp(record.provenance.collected_at)
                observed = _stamp(record.observation.observed_at)
                if collected > now or observed > now:
                    _reject("malformed", "future_record")
                identity = record.observation.id
                stale = (now - observed).total_seconds() > max_age_seconds
                previous = pending.get(identity, accepted.get(identity))
                if previous is not None:
                    # Reject classification conflicts instead of weakening or
                    # rewriting M05 labels. A duplicate is exact typed equality.
                    if previous != (record, stale):
                        _reject("conflict", "duplicate_identity_conflict")
                    duplicates += 1
                    continue
                pending[identity] = (record, stale)
                if len(accepted) + len(pending) > MAX_REPLAY_RECORDS:
                    _reject("oversized", "replay_record_limit")
        except _Reject as exc:
            batches.append(Batch(exc.status, exc.reason))
            return finish(exc.status, exc.reason)
        accepted.update(pending)
        stale_count = sum(stale for _, stale in pending.values())
        batches.append(Batch("accepted" if pending else "duplicate_only" if duplicates else "empty",
                             "records_accepted" if pending else "duplicates_only" if duplicates else "no_records",
                             len(pending) - stale_count, stale_count, duplicates))
    return finish("complete", "replay_complete")
