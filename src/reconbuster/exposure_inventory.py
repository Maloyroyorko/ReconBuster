"""M17: pre-labeled fictional exposure metadata, not secret detection.

No repository access, file reading, scanning, credential validation or dispatch.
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

# Entire fixed reviewed corpus; the final fields are intentionally fictional
# annotations and non-credential marker values, not secret formats or rules.
_CATALOG = (
    ("fixture-repository-alpha", "fixture-revision-one", "fixture-script-alpha",
     "fixture-javascript", "synthetic_indicator", "SYNTHETIC ONLY - NOT A CREDENTIAL"),
    ("fixture-repository-alpha", "fixture-revision-two", "fixture-script-beta",
     "fixture-javascript", "no_indicator_supplied", None),
    ("fixture-repository-beta", "fixture-revision-one", "fixture-text-alpha",
     "fixture-text", "synthetic_indicator", "SYNTHETIC NOTE - NOT A CREDENTIAL"),
)


@dataclass(frozen=True, slots=True)
class Evidence:
    id: str
    record_id: str
    source_ref: str
    observed_at: str


@dataclass(frozen=True, slots=True)
class ExposureRecord:
    id: str
    repository_label: str
    revision_label: str
    artifact_label: str
    media: str
    indicator_status: str
    value_status: str
    evidence_ids: tuple[str, ...]
    verification: str = "not_verified"
    authorization: str = "not_authorized"


@dataclass(frozen=True, slots=True)
class Inventory:
    status: str
    reason: str
    records: tuple[ExposureRecord, ...] = ()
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
    keys = ("repository_label", "revision_label", "artifact_label", "media",
            "indicator_status", "marker")
    _fields(row, (*keys, "source_ref", "observed_at"))
    fields = tuple(row[k] for k in keys)
    _require(all(type(x) is str for x in fields[:5]) and
             (fields[5] is None or type(fields[5]) is str), "invalid_metadata")
    _require(fields in _CATALOG, "unapproved_specimen")
    # Do not propagate or hash marker values, even fictional ones.
    return (*fields[:5], "redacted" if fields[5] is not None else "not_supplied")


def ingest(raw, *, project_key, mode, as_of):
    """Accept only fixed pre-labeled specimens; emit redacted metadata."""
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
            # Identity uses fixed non-sensitive labels and classification only.
            rid = _id("exposure", (project_key, fields))
            eid = _id("evidence", (rid, ref, stamp))
            if eid in evidence:
                duplicates += 1
            else:
                evidence[eid] = Evidence(eid, rid, ref, stamp)
            grouped.setdefault(rid, (fields, set()))[1].add(eid)
        records = tuple(ExposureRecord(rid, *fields, tuple(sorted(ids)))
                        for rid, (fields, ids) in sorted(grouped.items()))
        return Inventory("accepted", "fixture_inventory", records,
                         tuple(evidence[k] for k in sorted(evidence)), duplicates)
    except _Invalid as exc:
        return Inventory("rejected", str(exc))
