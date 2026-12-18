"""M19: fixed fictional header, TLS and DNS posture review metadata.

No live checks, provider fingerprints, takeover detection, resource claims,
network access, mutation or task dispatch.
"""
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

# Exact reviewed fictional specimens; no targets or inference rules.
_CATALOG = (
    ("header", "fixture-header-one", "header_review_fixture",
     (("control_label", "fixture-content-policy"), ("observation", "control_present"))),
    ("header", "fixture-header-two", "header_review_fixture",
     (("control_label", "fixture-content-policy"), ("observation", "control_missing"))),
    ("header", "fixture-header-three", "header_review_fixture",
     (("control_label", "fixture-content-policy"), ("observation", "unknown"))),
    ("tls", "fixture-tls-one", "tls_review_fixture",
     (("control_label", "fixture-certificate-review"), ("observation", "control_present"))),
    ("tls", "fixture-tls-two", "tls_review_fixture",
     (("control_label", "fixture-certificate-review"), ("observation", "unknown"))),
    ("dns", "fixture-dns-one", "dns_review_fixture",
     (("review_label", "fixture-ownership-review"), ("observation", "manual_review_requested"))),
    ("dns", "fixture-dns-two", "dns_review_fixture",
     (("review_label", "fixture-ownership-review"), ("observation", "no_review_label_supplied"))),
)


@dataclass(frozen=True, slots=True)
class Evidence:
    id: str
    record_id: str
    source_kind: str
    source_ref: str
    observed_at: str


@dataclass(frozen=True, slots=True)
class PostureRecord:
    id: str
    kind: str
    label: str
    source_kind: str
    metadata: tuple[tuple[str, str], ...]
    evidence_ids: tuple[str, ...]
    verification: str = "not_verified"
    takeover_assessment: str = "not_assessed"
    authorization: str = "not_authorized"


@dataclass(frozen=True, slots=True)
class Inventory:
    status: str
    reason: str
    records: tuple[PostureRecord, ...] = ()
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
    for key, val in pairs:
        _require(key not in result, "duplicate_field")
        result[key] = val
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


def _id(kind, fields):
    raw = json.dumps([VERSION, kind, fields], ensure_ascii=True,
                     separators=(",", ":")).encode("ascii")
    return kind + "_" + hashlib.sha256(raw).hexdigest()


def _metadata(row):
    _fields(row, ("kind", "label", "source_kind", "metadata", "source_ref", "observed_at"))
    kind, label, source_kind = (row[k] for k in ("kind", "label", "source_kind"))
    _require(all(type(x) is str for x in (kind, label, source_kind)), "invalid_metadata")
    approved = next((x for x in _CATALOG if x[:3] == (kind, label, source_kind)), None)
    _require(approved is not None, "unapproved_specimen")
    metadata = row["metadata"]
    _require(type(metadata) is dict and
             all(type(v) is str for v in metadata.values()) and
             metadata == dict(approved[3]), "unapproved_metadata")
    # Only fixed reviewed labels; no interpretation of external data.
    return approved


def ingest(raw, *, project_key, mode, as_of):
    """Inventory pre-labeled fictional posture observations without live actions."""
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
            fields = _metadata(row)
            ref, stamp = _label(row["source_ref"]), row["observed_at"]
            _require(_stamp(stamp) <= now, "future_timestamp")
            rid = _id("posture", (project_key, fields))
            eid = _id("evidence", (rid, fields[2], ref, stamp))
            if eid in evidence:
                duplicates += 1
            else:
                evidence[eid] = Evidence(eid, rid, fields[2], ref, stamp)
            grouped.setdefault(rid, (fields, set()))[1].add(eid)
        records = tuple(PostureRecord(rid, *fields, tuple(sorted(ids)))
                        for rid, (fields, ids) in sorted(grouped.items()))
        return Inventory("accepted", "fixture_inventory", records,
                         tuple(evidence[k] for k in sorted(evidence)), duplicates)
    except _Invalid as exc:
        return Inventory("rejected", str(exc))
