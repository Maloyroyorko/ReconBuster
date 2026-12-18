"""M15: inventory of a fixed, fictional offline artifact corpus only.

No file loading, network, arbitrary script parsing, execution or discovery.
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

# Exact reviewed fixture content; callers cannot add artifacts or sources.
CATALOG = (
    ("fixture-script-alpha", "fixture-javascript",
     '// fixture-note-alpha\nconst label = "// fixture-not-a-comment";\n/* fixture-block-alpha */\n',
     ("fixture-home", "fixture-guide")),
    ("fixture-script-beta", "fixture-javascript",
     '/* fixture-block-beta */\nconst sample = 7;\n// fixture-note-beta\n',
     ("fixture-guide",)),
    ("fixture-text-alpha", "fixture-text",
     "Sample fictional note.\n// fixture-not-a-comment\n",
     ("fixture-about",)),
)
_NOTE = re.compile(r"(?:// (fixture-[a-z0-9-]+)|/\* (fixture-[a-z0-9-]+) \*/)\Z")


@dataclass(frozen=True, slots=True)
class Evidence:
    id: str
    artifact_id: str
    source_fixture: str
    source_ref: str
    observed_at: str


@dataclass(frozen=True, slots=True)
class Artifact:
    id: str
    fixture_id: str
    media: str
    sha256: str
    byte_length: int
    line_count: int
    comment_labels: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    authorization: str = "not_authorized"


@dataclass(frozen=True, slots=True)
class Inventory:
    status: str
    reason: str
    artifacts: tuple[Artifact, ...] = ()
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
    material = json.dumps([VERSION, kind, fields], ensure_ascii=True,
                          separators=(",", ":")).encode("ascii")
    return kind + "_" + hashlib.sha256(material).hexdigest()


def _metadata(row):
    """Match an exact approved specimen before interpreting its fixed annotations."""
    _fields(row, ("fixture_id", "media", "content", "source_fixture", "source_ref", "observed_at"))
    fixture, media, content, source = (row[k] for k in
                                       ("fixture_id", "media", "content", "source_fixture"))
    _require(all(type(v) is str for v in (fixture, media, content, source)), "invalid_metadata")
    entry = next((e for e in CATALOG if e[0] == fixture), None)
    _require(entry is not None, "unknown_fixture")
    _require((media, content) == entry[1:3], "specimen_mismatch")
    _require(source in entry[3], "unapproved_source")
    # Only exact approved bytes reach this point. This is not a JS lexer.
    raw = content.encode("ascii")
    lines = content.splitlines()
    labels = ()
    if media == "fixture-javascript":
        labels = tuple((m.group(1) or m.group(2)) for line in lines
                       if (m := _NOTE.fullmatch(line)) is not None)
    return fixture, media, hashlib.sha256(raw).hexdigest(), len(raw), len(lines), labels


def ingest(raw, *, project_key, mode, as_of):
    """Inventory controlled specimens without interpreting or running script code."""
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
            source = row["source_fixture"]
            ref, stamp = _label(row["source_ref"]), row["observed_at"]
            _require(_stamp(stamp) <= now, "future_timestamp")
            aid = _id("artifact", (project_key, fields[:3]))
            eid = _id("evidence", (aid, source, ref, stamp))
            if eid in evidence:
                duplicates += 1
            else:
                evidence[eid] = Evidence(eid, aid, source, ref, stamp)
            grouped.setdefault(aid, (fields, set()))[1].add(eid)
        artifacts = tuple(Artifact(aid, *fields, tuple(sorted(ids)))
                          for aid, (fields, ids) in sorted(grouped.items()))
        return Inventory("accepted", "fixture_inventory", artifacts,
                         tuple(evidence[k] for k in sorted(evidence)), duplicates)
    except _Invalid as exc:
        return Inventory("rejected", str(exc))
