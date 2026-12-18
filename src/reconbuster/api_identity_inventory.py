"""M16: fixed fictional contract and HAR metadata; no request replay or discovery."""
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import re

from . import observation as model

VERSION = 1
MODE = model.MODE
MAX_BYTES = 128 * 1024
MAX_RECORDS = 128

# These reviewed miniature specimens are the entire supported input universe.
# Structural matching happens before any metadata interpretation.
_CONTRACT = """{"openapi":"3.0.3","info":{"title":"Fixture catalog","version":"1"},"paths":{"/fixture-items":{"get":{"operationId":"fixture-list","parameters":[{"name":"fixture-filter","in":"query","required":false,"schema":{"type":"string"}}],"security":[{"fixture-session":[]}],"responses":{"200":{"description":"Fixture only"}}}}},"components":{"securitySchemes":{"fixture-session":{"type":"apiKey","in":"header","name":"fixture-session"}}}}"""
_HAR = """{"log":{"version":"1.2","creator":{"name":"fixture-review","version":"1"},"entries":[{"startedDateTime":"2026-01-01T00:00:00Z","time":1,"request":{"method":"GET","url":"https://api.example.test/fixture-items?fixture-filter=fixture-value-one","httpVersion":"HTTP/1.1","headers":[{"name":"fixture-session","value":"fixture-private-marker"}],"queryString":[{"name":"fixture-filter","value":"fixture-value-one"}],"cookies":[],"headersSize":-1,"bodySize":0},"response":{"status":200,"statusText":"OK","httpVersion":"HTTP/1.1","headers":[],"cookies":[],"content":{"size":0,"mimeType":"text/plain"},"redirectURL":"","headersSize":-1,"bodySize":0},"cache":{},"timings":{"send":0,"wait":1,"receive":0}}]}}"""


@dataclass(frozen=True, slots=True)
class Parameter:
    name: str
    location: str
    required: bool | None
    value_status: str


@dataclass(frozen=True, slots=True)
class Identity:
    label: str
    location: str
    status: str
    value_status: str


@dataclass(frozen=True, slots=True)
class Evidence:
    id: str
    record_id: str
    source_ref: str
    observed_at: str


@dataclass(frozen=True, slots=True)
class MapRecord:
    id: str
    kind: str
    operation: str
    method: str
    path: str
    parameters: tuple[Parameter, ...]
    identity: tuple[Identity, ...]
    evidence_ids: tuple[str, ...]
    authorization: str = "not_authorized"


@dataclass(frozen=True, slots=True)
class Inventory:
    status: str
    reason: str
    records: tuple[MapRecord, ...] = ()
    evidence: tuple[Evidence, ...] = ()
    duplicates: int = 0


class _Invalid(ValueError):
    pass


def _require(condition, code):
    if not condition:
        raise _Invalid(code) from None


def _fields(value, keys):
    _require(type(value) is dict and set(value) == set(keys), "invalid_fields")


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, "duplicate_field")
        result[key] = value
    return result


def _constant(_):
    raise _Invalid("invalid_json")


def _label(value):
    _require(type(value) is str and re.fullmatch(model.FIXTURE_PATTERN, value) is not None,
             "invalid_fixture_label")
    return value


def _stamp(value):
    _require(type(value) is str and re.fullmatch(model.UTC_PATTERN, value) is not None,
             "invalid_timestamp")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        raise _Invalid("invalid_timestamp") from None


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":"))


def _id(kind, fields):
    raw = _canonical([VERSION, kind, fields]).encode("ascii")
    return kind + "_" + hashlib.sha256(raw).hexdigest()


def _metadata(kind, document):
    # Match exact typed JSON content; no configurable target or general parser.
    _require(kind in ("contract", "har"), "invalid_kind")
    reviewed = json.loads(_CONTRACT if kind == "contract" else _HAR)
    try:
        matches = _canonical(document) == _canonical(reviewed)
    except (ValueError, RecursionError):
        matches = False
    _require(matches, "specimen_mismatch")
    if kind == "contract":
        operation = reviewed["paths"]["/fixture-items"]["get"]
        parameter = operation["parameters"][0]
        scheme = reviewed["components"]["securitySchemes"]["fixture-session"]
        return ("fixture-list", "GET", "/fixture-items",
                (Parameter(parameter["name"], parameter["in"], parameter["required"], "not_supplied"),),
                (Identity(scheme["name"], scheme["in"], "declared_only", "not_supplied"),))
    # The fixed HAR entry has exactly one reviewed query name and one header.
    # Supplied values and the full URL are deliberately never copied or hashed.
    request = reviewed["log"]["entries"][0]["request"]
    return ("fixture-list", request["method"], "/fixture-items",
            (Parameter(request["queryString"][0]["name"], "query", None, "redacted"),),
            (Identity(request["headers"][0]["name"], "header", "presence_only", "redacted"),))


def ingest(raw, *, project_key, mode, as_of):
    """Accept only the reviewed synthetic documents; never send any requests."""
    try:
        _require(mode == MODE, "offline_fixture_required")
        _label(project_key)
        now = _stamp(as_of)
        _require(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, "input_limit")
        try:
            data = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                              parse_constant=_constant)
        except _Invalid:
            raise
        except (ValueError, RecursionError):
            raise _Invalid("invalid_json") from None
        _fields(data, ("version", "mode", "project_key", "records"))
        _require(type(data["version"]) is int and data["version"] == VERSION,
                 "unsupported_version")
        _require(data["mode"] == MODE and data["project_key"] == project_key,
                 "context_mismatch")
        rows = data["records"]
        _require(type(rows) is list and len(rows) <= MAX_RECORDS, "record_limit")
        grouped, evidence = {}, {}
        duplicates = 0
        for row in rows:
            _fields(row, ("kind", "document", "source_ref", "observed_at"))
            kind = row["kind"]
            fields = _metadata(kind, row["document"])
            ref, stamp = _label(row["source_ref"]), row["observed_at"]
            _require(_stamp(stamp) <= now, "future_timestamp")
            # Identity excludes supplied values and raw documents.
            rid = _id("map", (project_key, kind, fields[:3]))
            eid = _id("evidence", (rid, ref, stamp))
            if eid in evidence:
                duplicates += 1
            else:
                evidence[eid] = Evidence(eid, rid, ref, stamp)
            grouped.setdefault(rid, (kind, fields, set()))[2].add(eid)
        records = tuple(MapRecord(rid, kind, *fields, tuple(sorted(ids)))
                        for rid, (kind, fields, ids) in sorted(grouped.items()))
        return Inventory("accepted", "fixture_inventory", records,
                         tuple(evidence[k] for k in sorted(evidence)), duplicates)
    except _Invalid as exc:
        return Inventory("rejected", str(exc))
