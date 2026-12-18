"""M14: inventory of pre-authored, closed-world fictional content metadata.

No URL input, HTML parsing, fetching, navigation, scheduling or dispatch.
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
# Closed lab catalog, not an extensible target list. Paths are labels only.
CATALOG = (
    ("fixture-home", "/", "GET"),
    ("fixture-home", "/", "HEAD"),
    ("fixture-guide", "/guide", "GET"),
    ("fixture-guide", "/guide", "HEAD"),
    ("fixture-about", "/about", "GET"),
)
LINKS = (
    ("fixture-home", "fixture-guide", "/guide", "GET"),
    ("fixture-home", "fixture-about", "/about", "GET"),
    ("fixture-guide", "fixture-home", "/", "GET"),
    ("fixture-guide", "fixture-home", "/", "HEAD"),
)
MEDIA = ("fixture-document", "fixture-text")


@dataclass(frozen=True, slots=True)
class Evidence:
    id: str
    record_id: str
    source_ref: str
    observed_at: str


@dataclass(frozen=True, slots=True)
class Record:
    id: str
    kind: str
    fixture_id: str
    path: str
    method: str
    source_fixture: str | None
    media: str | None
    evidence_ids: tuple[str, ...]
    authorization: str = "not_authorized"


@dataclass(frozen=True, slots=True)
class Inventory:
    status: str
    reason: str
    records: tuple[Record, ...] = ()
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
    value = {}
    for key, item in pairs:
        _require(key not in value, "duplicate_field")
        value[key] = item
    return value


def _constant(_):
    raise _Invalid("invalid_json")


def _label(value):
    _require(type(value) is str and re.fullmatch(model.FIXTURE_PATTERN, value) is not None,
             "invalid_fixture_label")
    return value


def _time(value):
    _require(type(value) is str and re.fullmatch(model.UTC_PATTERN, value) is not None,
             "invalid_timestamp")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        raise _Invalid("invalid_timestamp") from None


def _id(kind, fields):
    material = json.dumps([VERSION, kind, fields], ensure_ascii=True,
                          separators=(",", ":")).encode("ascii")
    return kind + "_" + hashlib.sha256(material).hexdigest()


def ingest(raw, *, project_key, mode, as_of):
    """Group supplied synthetic page and link observations without traversing them."""
    try:
        _require(mode == MODE, "offline_fixture_required")
        _label(project_key)
        now = _time(as_of)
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
        grouped, evidence, pages = {}, {}, set()
        duplicates = 0
        for row in rows:
            _require(type(row) is dict, "invalid_fields")
            kind = row.get("kind")
            common = ("kind", "fixture_id", "path", "method", "source_ref", "observed_at")
            if kind == "page":
                _fields(row, (*common, "media"))
            elif kind == "link":
                _fields(row, (*common, "source_fixture"))
            else:
                raise _Invalid("invalid_kind")
            fixture, path, method = row["fixture_id"], row["path"], row["method"]
            _require(all(type(x) is str for x in (fixture, path, method))
                     and (fixture, path, method) in CATALOG, "unapproved_fixture_pair")
            source = row.get("source_fixture")
            media = row.get("media")
            if kind == "page":
                _require(media in MEDIA, "invalid_media")
                if method == "GET":
                    pages.add(fixture)
            else:
                _require((source, fixture, path, method) in LINKS, "unapproved_fixture_link")
            ref, stamp = _label(row["source_ref"]), row["observed_at"]
            _require(_time(stamp) <= now, "future_timestamp")
            fields = (kind, fixture, path, method, source, media)
            record_id = _id("content", (project_key, fields))
            evidence_id = _id("evidence", (record_id, ref, stamp))
            if evidence_id in evidence:
                duplicates += 1
            else:
                evidence[evidence_id] = Evidence(evidence_id, record_id, ref, stamp)
            grouped.setdefault(record_id, (fields, set()))[1].add(evidence_id)
        _require(all(f[4] in pages for f, _ in grouped.values() if f[0] == "link"),
                 "missing_source_page")
        records = tuple(Record(rid, *fields, tuple(sorted(ids)))
                        for rid, (fields, ids) in sorted(grouped.items()))
        return Inventory("accepted", "fixture_inventory", records,
                         tuple(evidence[k] for k in sorted(evidence)), duplicates)
    except _Invalid as exc:
        return Inventory("rejected", str(exc))
