"""M21: redacted, project-isolated exports of a fixed fictional corpus.

No live assessment data, credential storage, network or report generation.
"""
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile

from . import observation as model

VERSION = 1
MODE = model.MODE
MAX_BYTES = 128 * 1024
MAX_RECORDS = 128
FILENAME = "fixture-evidence.json"
# Two reviewed projects; a label can intentionally overlap across projects.
# Markers are plain fictional strings, not credentials.
_CATALOG = (
    ("fixture-project-alpha", "fixture-document", "fixture-title-alpha",
     "SYNTHETIC ALPHA - NOT PRIVATE DATA", ("fixture-alpha-one", "fixture-alpha-two")),
    ("fixture-project-alpha", "fixture-note", "fixture-note-alpha",
     None, ("fixture-alpha-one",)),
    ("fixture-project-beta", "fixture-document", "fixture-title-beta",
     "SYNTHETIC BETA - NOT PRIVATE DATA", ("fixture-beta-one", "fixture-beta-two")),
    ("fixture-project-beta", "fixture-note", "fixture-note-beta",
     None, ("fixture-beta-one",)),
)
_PROJECTS = ("fixture-project-alpha", "fixture-project-beta")


@dataclass(frozen=True, slots=True)
class Export:
    status: str
    reason: str
    data: bytes = b""
    checksum: str = ""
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


def _stamp(value):
    _require(type(value) is str and re.fullmatch(model.UTC_PATTERN, value) is not None,
             "invalid_timestamp")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        raise _Invalid("invalid_timestamp") from None


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":")).encode("ascii")


def _id(kind, fields):
    return kind + "_" + hashlib.sha256(_canonical([VERSION, kind, fields])).hexdigest()


def build(raw, *, project_key, mode, as_of):
    """Build canonical redacted bytes; checksum covers only deduplicated payload."""
    try:
        _require(mode == MODE, "offline_fixture_required")
        _require(type(project_key) is str and project_key in _PROJECTS, "unknown_project")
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
        _require(type(data["version"]) is int and data["version"] == VERSION, "unsupported_version")
        _require(data["mode"] == MODE and data["project_key"] == project_key, "context_mismatch")
        rows = data["records"]
        _require(type(rows) is list and len(rows) <= MAX_RECORDS, "record_limit")
        grouped, evidence = {}, {}
        duplicates = 0
        for row in rows:
            _fields(row, ("project_key", "label", "title", "marker", "source_ref", "observed_at"))
            _require(row["project_key"] == project_key, "project_mismatch")
            label, title, marker, source = (row[k] for k in ("label", "title", "marker", "source_ref"))
            _require(all(type(x) is str for x in (label, title, source)) and
                     (marker is None or type(marker) is str), "invalid_metadata")
            approved = next((x for x in _CATALOG if x[:4] == (project_key,label,title,marker)), None)
            _require(approved is not None and source in approved[4], "unapproved_specimen")
            stamp = row["observed_at"]
            _require(_stamp(stamp) <= now, "future_timestamp")
            status = "redacted" if marker is not None else "not_supplied"
            # No raw marker or marker hash is part of record or evidence identity.
            rid = _id("record", (project_key,label,title,status))
            eid = _id("evidence", (rid,source,stamp))
            if eid in evidence:
                duplicates += 1
            else:
                evidence[eid] = dict(id=eid,record_id=rid,source_ref=source,observed_at=stamp)
            grouped.setdefault(rid, (label,title,status,set()))[3].add(eid)
        records = [
            dict(id=rid,label=label,title=title,value_status=status,authorization="not_authorized",
                 evidence_ids=sorted(ids))
            for rid,(label,title,status,ids) in sorted(grouped.items())
        ]
        payload = dict(version=VERSION,mode=MODE,project_key=project_key,records=records,
                       evidence=[evidence[k] for k in sorted(evidence)])
        checksum = hashlib.sha256(_canonical(payload)).hexdigest()
        bundle = _canonical(dict(payload=payload,semantic_sha256=checksum)) + b"\n"
        return Export("accepted","fixture_export",bundle,checksum,duplicates)
    except _Invalid as exc:
        return Export("rejected",str(exc))


def _private(path, directory):
    info = path.lstat()
    valid_type = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)
    _require(valid_type and info.st_uid == os.getuid() and not info.st_mode & 0o077
             and (directory or info.st_nlink == 1), "unsafe_vault")


def _same(path, data):
    _private(path, False)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as stream:
        _require(stream.read(len(data)+1) == data, "vault_conflict")


def publish(root, raw, *, project_key, mode, as_of):
    """Publish one immutable redacted bundle under an existing private root.

    Trusted local owner and ancestors; no protection from hostile same-UID races.
    A conflicting existing bundle is never overwritten.
    """
    result = build(raw, project_key=project_key, mode=mode, as_of=as_of)
    if result.status != "accepted":
        return result
    try:
        root = Path(root)
        _private(root, True)
        workspace = root.resolve(strict=True) / project_key
        try:
            workspace.mkdir(mode=0o700)
        except FileExistsError:
            pass
        _private(workspace, True)
        dest = workspace / FILENAME
        if dest.exists() or dest.is_symlink():
            _same(dest, result.data)
            return result
        fd, temp_name = tempfile.mkstemp(prefix=".fixture-", dir=workspace)
        temp = Path(temp_name)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(result.data)
                stream.flush()
                os.fsync(stream.fileno())
            # Publish without overwrite; no partial output is intentionally exposed.
            try:
                os.link(temp, dest, follow_symlinks=False)
            except FileExistsError:
                # The temporary filename is removed in the finally clause.
                _same(dest, result.data)
        finally:
            temp.unlink()
        _same(dest, result.data)
        return result
    except _Invalid as exc:
        return Export("rejected",str(exc))
    except (OSError, TypeError, ValueError, RuntimeError):
        return Export("rejected","unsafe_vault")
