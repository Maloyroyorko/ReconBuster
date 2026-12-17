"""M10: controlled DNS metadata fixtures; no resolver, probing or authorization."""

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import ipaddress
import json
import re

from . import observation as model

VERSION = 1
MODE = model.MODE
MAX_BYTES = 256 * 1024
MAX_RECORDS = 128
MAX_TTL = 2**31 - 1
TYPES = ("A", "AAAA", "CNAME", "MX", "NS", "TXT")
_BASE = "example.test"
_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")
_V4 = tuple(ipaddress.ip_network(s) for s in
            ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24"))
_V6 = ipaddress.ip_network("2001:db8::/32")
_TXT = re.compile(r"fixture-txt-[a-z0-9][a-z0-9-]{0,39}\Z")


@dataclass(frozen=True, slots=True)
class Record:
    id: str
    owner: str
    rrtype: str
    value: str
    priority: int | None
    ttl: int
    observed_at: str
    source_ref: str
    classification: str
    freshness: str


@dataclass(frozen=True, slots=True)
class Candidate:
    id: str
    kind: str
    value: str
    evidence_ids: tuple[str, ...]
    freshness: str
    review_state: str = "unreviewed"
    authorization: str = "not_authorized"


@dataclass(frozen=True, slots=True)
class Inventory:
    status: str
    reason: str
    records: tuple[Record, ...] = ()
    candidates: tuple[Candidate, ...] = ()
    duplicates: int = 0


class _Invalid(ValueError):
    pass


def _require(condition, code):
    if not condition:
        raise _Invalid(code) from None


def _fields(obj, keys):
    _require(type(obj) is dict and set(obj) == set(keys), "invalid_fields")


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        _require(key not in obj, "duplicate_field")
        obj[key] = value
    return obj


def _no_constant(value):
    raise _Invalid("invalid_json")


def _stamp(value):
    _require(type(value) is str and re.fullmatch(model.UTC_PATTERN, value) is not None,
             "invalid_timestamp")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        raise _Invalid("invalid_timestamp") from None


def _name(value, wildcard=False):
    _require(type(value) is str and value.isascii() and 1 <= len(value) <= 254,
             "invalid_name")
    name = value.lower().removesuffix(".")
    explicit = name.startswith("*.")
    _require(not explicit or wildcard, "invalid_name")
    host = name[2:] if explicit else name
    _require(len(name) <= 253 and all(_LABEL.fullmatch(s) and not s.startswith("xn--")
                                     for s in host.split(".")), "invalid_name")
    _require(host == _BASE or host.endswith("." + _BASE), "outside_fixture_namespace")
    return name


def _address(value, rrtype):
    _require(type(value) is str and value.isascii() and len(value) <= 45 and "%" not in value,
             "invalid_address")
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        raise _Invalid("invalid_address") from None
    _require((rrtype == "A" and ip.version == 4) or
             (rrtype == "AAAA" and ip.version == 6), "address_family_mismatch")
    _require(any(ip in net for net in _V4) if ip.version == 4 else ip in _V6,
             "outside_fixture_address_range")
    return str(ip)


def _identity(prefix, fields):
    encoded = json.dumps({"version": VERSION, "kind": prefix, "fields": fields},
                         sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return prefix + "_" + hashlib.sha256(encoded).hexdigest()


def _record(obj, project, source, now):
    _fields(obj, ("owner", "rrtype", "value", "priority", "ttl", "observed_at"))
    name = _name(obj["owner"], wildcard=True)
    rrtype = obj["rrtype"]
    _require(type(rrtype) is str and rrtype in TYPES, "unsupported_record_type")
    value = obj["value"]
    priority = obj["priority"]
    _require((type(priority) is int and 0 <= priority <= 65535) if rrtype == "MX"
             else priority is None, "invalid_priority")
    if rrtype in ("A", "AAAA"):
        value = _address(value, rrtype)
    elif rrtype in ("CNAME", "MX", "NS"):
        value = _name(value)
    else:
        _require(type(value) is str and _TXT.fullmatch(value) is not None, "invalid_txt_fixture")
    ttl = obj["ttl"]
    _require(type(ttl) is int and 0 <= ttl <= MAX_TTL, "invalid_ttl")
    observed_at = obj["observed_at"]
    observed = _stamp(observed_at)
    _require(observed <= now, "future_record")
    freshness = "stale" if (now - observed).total_seconds() >= ttl else "within_ttl"
    classification = "explicit_wildcard" if name.startswith("*.") else "literal"
    identity = _identity("dns_record", [project, source, name, rrtype, value, priority, ttl, observed_at])
    return Record(identity, name, rrtype, value, priority, ttl, observed_at,
                  source, classification, freshness)


def _candidates(project, records):
    evidence = {}
    for record in records:
        # Explicit wildcard data is retained as evidence, but does not
        # establish a specific existing host or usable network destination.
        if record.classification == "explicit_wildcard":
            continue
        links = {("domain", record.owner)}
        if record.rrtype in ("A", "AAAA"):
            links.add(("address", record.value))
        elif record.rrtype in ("CNAME", "MX", "NS"):
            links.add(("domain", record.value))
        for key in links:
            evidence.setdefault(key, []).append(record)
    output = []
    for (kind, value), linked in evidence.items():
        freshness = {r.freshness for r in linked}
        output.append(Candidate(_identity("dns_candidate", [project, kind, value]), kind, value,
                                tuple(sorted(r.id for r in linked)),
                                next(iter(freshness)) if len(freshness) == 1 else "mixed"))
    return tuple(sorted(output, key=lambda item: item.id))


def ingest(raw, *, project_key, mode, as_of):
    """Ingest one bounded fixture, atomically; never accept actual DNS targets."""
    if type(mode) is not str or mode != MODE:
        return Inventory("blocked", "mode_not_eligible")
    if type(project_key) is not str or re.fullmatch(model.FIXTURE_PATTERN, project_key) is None:
        return Inventory("blocked", "invalid_project")
    try:
        now = _stamp(as_of)
    except _Invalid:
        return Inventory("blocked", "invalid_evaluation_time")
    if type(raw) is not bytes:
        return Inventory("malformed", "invalid_input_type")
    if len(raw) > MAX_BYTES:
        return Inventory("oversized", "input_limit")
    try:
        obj = json.loads(raw.decode("utf-8", errors="strict"),
                         object_pairs_hook=_unique, parse_constant=_no_constant)
        _fields(obj, ("version", "mode", "project_key", "source_ref", "records"))
        _require(type(obj["version"]) is int and obj["version"] == VERSION,
                 "unsupported_version")
        _require(obj["mode"] == mode and obj["project_key"] == project_key, "context_mismatch")
        source = obj["source_ref"]
        _require(type(source) is str and re.fullmatch(model.FIXTURE_PATTERN, source) is not None,
                 "invalid_source")
        rows = obj["records"]
        _require(type(rows) is list, "invalid_records")
        if len(rows) > MAX_RECORDS:
            return Inventory("oversized", "record_limit")
        accepted = {}
        duplicates = 0
        for row in rows:
            item = _record(row, project_key, source, now)
            if item.id in accepted:
                duplicates += 1
            else:
                accepted[item.id] = item
        records = tuple(accepted[k] for k in sorted(accepted))
    except _Invalid as exc:
        return Inventory("malformed", str(exc))
    except (ValueError, RecursionError):
        return Inventory("malformed", "invalid_json")
    if not records:
        return Inventory("empty", "no_records")
    return Inventory("valid", "fixture_accepted", records, _candidates(project_key, records), duplicates)
