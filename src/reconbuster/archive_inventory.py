"""M13: deterministic inventory of supplied fictional archive URL metadata.

No archive service, network, fetching, crawling, authorization or dispatch.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import re

from . import observation as model

VERSION = 1
MODE = model.MODE
MAX_BYTES = 256 * 1024
MAX_RECORDS = 256
MAX_URL = 1024
MAX_QUERY_FIELDS = 16
HOSTS = ("example.test", "app.example.test", "alias.example.test")
PORTS = (80, 443, 8443)
SOURCES = ("archive", "current_fixture")
_URL = re.compile(r"(https?)://([A-Za-z0-9.]+)(?::([1-9][0-9]{0,4}))?(/[^?]*)?(?:\?(.+))?\Z", re.ASCII | re.IGNORECASE)
_SEGMENT = re.compile(r"[A-Za-z0-9._~-]{1,64}\Z", re.ASCII)
_QUERY = re.compile(model.FIXTURE_PATTERN)


@dataclass(frozen=True, slots=True)
class Capture:
    id: str
    url_id: str
    normalized_url: str
    source_kind: str
    source_ref: str
    observed_at: str
    temporal_status: str


@dataclass(frozen=True, slots=True)
class URLRecord:
    id: str
    normalized_url: str
    capture_ids: tuple[str, ...]
    temporal_coverage: str
    review_state: str = "unreviewed"
    authorization: str = "not_authorized"


@dataclass(frozen=True, slots=True)
class Inventory:
    status: str
    reason: str
    captures: tuple[Capture, ...] = ()
    urls: tuple[URLRecord, ...] = ()
    duplicates: int = 0


class _Invalid(ValueError):
    pass


def _require(condition, code):
    if not condition:
        raise _Invalid(code) from None


def _fields(value, keys):
    _require(type(value) is dict and set(value) == set(keys), "invalid_fields")


def _unique(pairs):
    d = {}
    for key, value in pairs:
        _require(key not in d, "duplicate_field")
        d[key] = value
    return d


def _no_constant(value):
    raise _Invalid("invalid_json")


def _stamp(value):
    _require(type(value) is str and re.fullmatch(model.UTC_PATTERN, value) is not None,
             "invalid_timestamp")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        raise _Invalid("invalid_timestamp") from None


def _normalize(url):
    # Deliberately narrow fixture grammar: no network URLs from real assets,
    # credentials, encodings, fragments, untrusted query values or dot segments.
    _require(type(url) is str and 0 < len(url) <= MAX_URL and url.isascii(),
             "invalid_url")
    match = _URL.fullmatch(url)
    _require(match is not None, "invalid_url")
    scheme, host, port_text, path, query = match.groups()
    scheme, host = scheme.lower(), host.lower()
    _require(host in HOSTS, "outside_fixture_namespace")
    default_port = 80 if scheme == "http" else 443
    port = default_port if port_text is None else int(port_text)
    _require(port in PORTS, "unsupported_fixture_port")
    path = path or "/"
    if path != "/":
        segments = path[1:].removesuffix("/").split("/")
        _require(all(_SEGMENT.fullmatch(s) and s not in (".", "..") for s in segments),
                 "invalid_path")
    if query is not None:
        pairs = query.split("&")
        _require(len(pairs) <= MAX_QUERY_FIELDS, "query_limit")
        for pair in pairs:
            _require(pair.count("=") == 1, "invalid_query")
            key, value = pair.split("=")
            _require(_QUERY.fullmatch(key) is not None
                     and (value == "" or _QUERY.fullmatch(value) is not None), "invalid_query")
    authority = host if port == default_port else host + ":" + str(port)
    return scheme + "://" + authority + path + ("" if query is None else "?" + query)


def _identity(prefix, fields):
    material = json.dumps({"version": VERSION, "kind": prefix, "fields": fields},
                          sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return prefix + "_" + hashlib.sha256(material).hexdigest()


def _capture(row, project_key, now):
    _fields(row, ("url", "source_kind", "source_ref", "observed_at"))
    normalized = _normalize(row["url"])
    kind, source, observed_at = row["source_kind"], row["source_ref"], row["observed_at"]
    _require(type(kind) is str and kind in SOURCES, "invalid_source_kind")
    _require(type(source) is str and re.fullmatch(model.FIXTURE_PATTERN, source) is not None,
             "invalid_source")
    _require(_stamp(observed_at) <= now, "future_capture")
    url_id = _identity("archive_url", [project_key, normalized])
    capture_id = _identity("archive_capture", [project_key, url_id, kind, source, observed_at])
    # Even a recent archive capture remains historical. "current_fixture"
    # is a supplied synthetic assertion, never a live status check.
    return Capture(capture_id, url_id, normalized, kind, source, observed_at,
                   "historical" if kind == "archive" else "current_fixture")


def ingest(raw, *, project_key, mode, as_of):
    """Atomically import one bounded fixture. No partial results on rejection."""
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
        _fields(obj, ("version", "mode", "project_key", "records"))
        _require(type(obj["version"]) is int and obj["version"] == VERSION,
                 "unsupported_version")
        _require(obj["mode"] == MODE and obj["project_key"] == project_key, "context_mismatch")
        rows = obj["records"]
        _require(type(rows) is list, "invalid_records")
        if len(rows) > MAX_RECORDS:
            return Inventory("oversized", "record_limit")
        accepted = {}
        duplicates = 0
        for row in rows:
            capture = _capture(row, project_key, now)
            if capture.id in accepted:
                duplicates += 1
            else:
                accepted[capture.id] = capture
    except _Invalid as exc:
        return Inventory("oversized" if str(exc) == "query_limit" else "malformed", str(exc))
    except (ValueError, RecursionError):
        return Inventory("malformed", "invalid_json")
    if not accepted:
        return Inventory("empty", "no_records")
    captures = tuple(accepted[k] for k in sorted(accepted))
    groups = {}
    for capture in captures:
        groups.setdefault(capture.url_id, []).append(capture)
    urls = []
    for url_id, evidence in sorted(groups.items()):
        coverage = {item.temporal_status for item in evidence}
        temporal = "mixed" if len(coverage) > 1 else (
            "historical_only" if "historical" in coverage else "current_fixture_only")
        urls.append(URLRecord(url_id, evidence[0].normalized_url,
                              tuple(item.id for item in evidence), temporal))
    return Inventory("accepted", "archive_metadata", captures, tuple(urls), duplicates)
