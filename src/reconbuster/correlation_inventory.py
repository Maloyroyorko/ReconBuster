"""M20: correlation of a fixed fictional graph and supplied coverage labels.

No external identifiers, graph discovery, inference, traversal, prioritization,
network, or task scheduling. Relationships are pre-authored fixtures.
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
_NODES = (
    ("fixture-application", "application"),
    ("fixture-document", "document"),
    ("fixture-artifact", "artifact"),
    ("fixture-review", "review"),
)
_EDGES = (
    ("fixture-application", "contains", "fixture-document"),
    ("fixture-document", "references", "fixture-artifact"),
    ("fixture-application", "has_review", "fixture-review"),
)
_CHECKS = (
    ("fixture-application", "fixture-inventory-review"),
    ("fixture-document", "fixture-content-review"),
    ("fixture-artifact", "fixture-artifact-review"),
    ("fixture-review", "fixture-context-review"),
    ("fixture-review", "fixture-posture-review"),
    ("fixture-application", "fixture-provenance-review"),
)
_STATES = ("recorded", "unavailable", "not_applicable", "not_run")


@dataclass(frozen=True, slots=True)
class Evidence:
    id: str
    record_id: str
    source_ref: str
    observed_at: str
    state: str | None


@dataclass(frozen=True, slots=True)
class Node:
    id: str
    label: str
    kind: str
    evidence_ids: tuple[str, ...]
    authorization: str = "not_authorized"


@dataclass(frozen=True, slots=True)
class Edge:
    id: str
    source_id: str
    relationship: str
    target_id: str
    evidence_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Coverage:
    id: str
    asset_label: str
    check_label: str
    state: str
    evidence_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Inventory:
    status: str
    reason: str
    nodes: tuple[Node, ...] = ()
    edges: tuple[Edge, ...] = ()
    coverage: tuple[Coverage, ...] = ()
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


def _specimen(row):
    _require(type(row) is dict, "invalid_fields")
    kind = row.get("kind")
    common = ("kind", "source_ref", "observed_at")
    if kind == "node":
        _fields(row, (*common, "label", "node_kind"))
        fields = (row["label"], row["node_kind"])
        catalog, state = _NODES, None
    elif kind == "edge":
        _fields(row, (*common, "source_label", "relationship", "target_label"))
        fields = (row["source_label"], row["relationship"], row["target_label"])
        catalog, state = _EDGES, None
    elif kind == "check":
        _fields(row, (*common, "asset_label", "check_label", "state"))
        fields = (row["asset_label"], row["check_label"])
        catalog, state = _CHECKS, row["state"]
        _require(type(state) is str and state in _STATES, "invalid_coverage_state")
    else:
        raise _Invalid("invalid_kind")
    _require(all(type(v) is str for v in fields) and fields in catalog,
             "unapproved_specimen")
    return kind, fields, state


def ingest(raw, *, project_key, mode, as_of):
    """Correlate only pre-authored fictional relationships and check labels."""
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
            kind, fields, state = _specimen(row)
            ref, stamp = _label(row["source_ref"]), row["observed_at"]
            _require(_stamp(stamp) <= now, "future_timestamp")
            rid = _id(kind, (project_key, fields))
            eid = _id("evidence", (rid, ref, stamp, state))
            if eid in evidence:
                duplicates += 1
            else:
                evidence[eid] = Evidence(eid, rid, ref, stamp, state)
            grouped.setdefault((kind, fields), set()).add(eid)
        nodes = tuple(sorted(
            (Node(_id("node", (project_key, fields)), *fields, tuple(sorted(ids)))
             for (kind, fields), ids in grouped.items() if kind == "node"),
            key=lambda x: x.id))
        by_label = {n.label: n.id for n in nodes}
        edges = []
        for (kind, fields), ids in grouped.items():
            if kind != "edge":
                continue
            source, relation, target = fields
            _require(source in by_label and target in by_label, "missing_endpoint")
            edges.append(Edge(_id("edge", (project_key, fields)), by_label[source],
                              relation, by_label[target], tuple(sorted(ids))))
        coverage = []
        for fields in _CHECKS:
            ids = tuple(sorted(grouped.get(("check", fields), ())))
            if ids:
                _require(fields[0] in by_label, "missing_check_asset")
            states = {evidence[eid].state for eid in ids}
            state = "not_run" if not states else next(iter(states)) if len(states) == 1 else "conflicting"
            coverage.append(Coverage(_id("check", (project_key, fields)), *fields, state, ids))
        return Inventory("accepted", "fixture_inventory", nodes,
                         tuple(sorted(edges, key=lambda x: x.id)),
                         tuple(sorted(coverage, key=lambda x: x.id)),
                         tuple(evidence[k] for k in sorted(evidence)), duplicates)
    except _Invalid as exc:
        return Inventory("rejected", str(exc))
