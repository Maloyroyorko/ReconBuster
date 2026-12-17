"""M05: validated offline observation records and explicit schema migration.

Only synthetic fixture metadata is supported. No collection, filesystem IO,
network, storage, workflow state, authorization, or raw evidence payloads.
"""

from dataclasses import dataclass, fields
from datetime import datetime, timezone
import hashlib
import json
import re

LEGACY_VERSION = 1
CURRENT_VERSION = 2
MODE = "offline_fixture"
MAX_RECORD_CHARS = 65536
MAX_JSON_DEPTH = 8
MAX_EVIDENCE_BYTES = 65536
SENSITIVITIES = ("public", "internal", "restricted")
ASSET_KINDS = ("application", "domain", "address", "endpoint", "artifact", "unknown")
OBS_KINDS = ("asset_inventory", "metadata", "coverage")
STATES = ("observed", "not_observed", "not_assessed", "unavailable", "ambiguous")
CONFIDENCES = ("unknown", "low", "medium", "high")
TEMPORAL_STATES = ("current", "historical", "unknown")
FIXTURE_PATTERN = r"^fixture-[a-z0-9][a-z0-9-]{0,54}$"
DIGEST_PATTERN = r"^[0-9a-f]{64}$"
UTC_PATTERN = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$"


class ObservationError(ValueError):
    """Safe reason code, never the raw input or evidence."""

    def __init__(self, code):
        self.code = code
        super().__init__(code)


def _fail(code):
    raise ObservationError(code) from None


@dataclass(frozen=True, slots=True)
class Asset:
    kind: str
    key: str
    sensitivity: str
    id: str


@dataclass(frozen=True, slots=True)
class Evidence:
    ref: str
    sha256: str
    sensitivity: str
    id: str


@dataclass(frozen=True, slots=True)
class Provenance:
    source_kind: str
    source_ref: str
    collected_at: str
    evidence: Evidence


@dataclass(frozen=True, slots=True)
class Observation:
    kind: str
    state: str
    confidence: str
    temporal_status: str
    observed_at: str
    sensitivity: str
    id: str


@dataclass(frozen=True, slots=True)
class ObservationRecord:
    schema_version: int
    mode: str
    project_key: str
    sensitivity: str
    asset: Asset
    observation: Observation
    provenance: Provenance


def _string(pattern=None, values=None):
    result = {"type": "string"}
    if pattern is not None:
        result["pattern"] = pattern
    if values is not None:
        result["enum"] = list(values)
    return result


def _object(properties):
    return {"type": "object", "additionalProperties": False,
            "required": list(properties), "properties": properties}


def schema_document(version):
    """Return a fresh JSON Schema document for one explicit supported version."""
    if type(version) is not int or version not in (LEGACY_VERSION, CURRENT_VERSION):
        _fail("unsupported_version")
    asset = {"kind": _string(values=ASSET_KINDS),
             "key": _string(pattern=FIXTURE_PATTERN),
             "sensitivity": _string(values=SENSITIVITIES)}
    observation = {"kind": _string(values=OBS_KINDS),
                   "state": _string(values=STATES),
                   "confidence": _string(values=CONFIDENCES),
                   "temporal_status": _string(values=TEMPORAL_STATES),
                   "observed_at": _string(pattern=UTC_PATTERN),
                   "sensitivity": _string(values=SENSITIVITIES)}
    evidence = {"ref": _string(pattern=FIXTURE_PATTERN),
                "sha256": _string(pattern=DIGEST_PATTERN),
                "sensitivity": _string(values=SENSITIVITIES)}
    if version == CURRENT_VERSION:
        asset["id"] = _string(pattern=r"^asset_[0-9a-f]{64}$")
        observation["id"] = _string(pattern=r"^observation_[0-9a-f]{64}$")
        evidence["id"] = _string(pattern=r"^evidence_[0-9a-f]{64}$")
    properties = {
        "schema_version": {"type": "integer", "const": version},
        "mode": _string(values=(MODE,)),
        "project_key": _string(pattern=FIXTURE_PATTERN),
        "sensitivity": _string(values=SENSITIVITIES),
        "asset": _object(asset),
        "observation": _object(observation),
        "provenance": _object({
            "source_kind": _string(values=("synthetic_fixture",)),
            "source_ref": _string(pattern=FIXTURE_PATTERN),
            "collected_at": _string(pattern=UTC_PATTERN),
            "evidence": _object(evidence),
        }),
    }
    return {"$schema": "https://json-schema.org/draft/2020-12/schema",
            "$id": f"urn:reconbuster:observation:v{version}",
            "title": f"ReconBuster synthetic observation v{version}",
            "description": "Offline fixture metadata only; semantic constraints require ReconBuster validation.",
            **_object(properties)}


def _validate(value, schema):
    """Validate the fixed subset of schema keywords emitted by schema_document."""
    kind = schema["type"]
    if kind == "object":
        if type(value) is not dict or set(value) != set(schema["required"]):
            _fail("invalid_fields")
        for name, child in schema["properties"].items():
            _validate(value[name], child)
    elif kind == "string":
        if type(value) is not str:
            _fail("invalid_type")
        if "enum" in schema and value not in schema["enum"]:
            _fail("invalid_enum")
        if "pattern" in schema and re.fullmatch(schema["pattern"], value) is None:
            _fail("invalid_format")
    elif kind == "integer":
        if type(value) is not int:
            _fail("invalid_type")
        if value != schema["const"]:
            _fail("unsupported_version")
    else:
        _fail("invalid_schema")


def _no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            _fail("duplicate_field")
        result[key] = value
    return result


def _bounded_nesting(text):
    """Reject deeply nested input before the interpreter JSON parser runs."""
    depth = 0
    quoted = False
    escaped = False
    for char in text:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in "[{":
            depth += 1
            if depth > MAX_JSON_DEPTH:
                _fail("record_too_deep")
        elif char in "]}":
            depth -= 1
            if depth < 0:
                _fail("invalid_json")


def _load(text):
    if type(text) is not str:
        _fail("invalid_type")
    if len(text) > MAX_RECORD_CHARS:
        _fail("record_too_large")
    _bounded_nesting(text)
    try:
        value = json.loads(text, object_pairs_hook=_no_duplicate_keys)
    except ObservationError:
        raise
    except (ValueError, RecursionError):
        _fail("invalid_json")
    if type(value) is not dict:
        _fail("invalid_fields")
    version = value.get("schema_version")
    if type(version) is not int or version not in (LEGACY_VERSION, CURRENT_VERSION):
        _fail("unsupported_version")
    _validate(value, schema_document(version))
    _semantic_checks(value)
    return value


def _stamp(value):
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        _fail("invalid_timestamp")


def _semantic_checks(value):
    observation = value["observation"]
    provenance = value["provenance"]
    evidence = provenance["evidence"]
    if _stamp(observation["observed_at"]) > _stamp(provenance["collected_at"]):
        _fail("timestamp_order")
    classifications = [value["asset"]["sensitivity"], observation["sensitivity"],
                       evidence["sensitivity"]]
    if SENSITIVITIES.index(value["sensitivity"]) < max(map(SENSITIVITIES.index, classifications)):
        _fail("sensitivity_downgrade")
    if observation["state"] in ("not_assessed", "unavailable"):
        if (observation["confidence"] != "unknown"
                or observation["temporal_status"] != "unknown"):
            _fail("inconsistent_state")
    if observation["state"] == "ambiguous" and observation["confidence"] == "high":
        _fail("inconsistent_state")


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _identity(prefix, value):
    # Domain separation and an identity revision protect future format changes.
    material = {"identity_version": 1, "kind": prefix, "fields": value}
    return prefix + "_" + hashlib.sha256(_canonical(material).encode("ascii")).hexdigest()


def _ids(value):
    project = value["project_key"]
    asset = value["asset"]
    observation = value["observation"]
    provenance = value["provenance"]
    evidence = provenance["evidence"]
    asset_id = _identity("asset", {"project": project, "kind": asset["kind"], "key": asset["key"]})
    evidence_id = _identity("evidence", {
        "project": project, "source_kind": provenance["source_kind"],
        "source_ref": provenance["source_ref"], "collected_at": provenance["collected_at"],
        "ref": evidence["ref"], "sha256": evidence["sha256"],
    })
    observation_id = _identity("observation", {
        "project": project, "asset_id": asset_id, "evidence_id": evidence_id,
        **{k: observation[k] for k in ("kind", "state", "confidence", "temporal_status", "observed_at")},
    })
    return asset_id, evidence_id, observation_id


def _current_record(value):
    asset_id, evidence_id, observation_id = _ids(value)
    asset, observation = value["asset"], value["observation"]
    provenance = value["provenance"]
    evidence = provenance["evidence"]
    if (asset["id"], evidence["id"], observation["id"]) != (asset_id, evidence_id, observation_id):
        _fail("identity_mismatch")
    return ObservationRecord(
        schema_version=CURRENT_VERSION, mode=value["mode"],
        project_key=value["project_key"], sensitivity=value["sensitivity"],
        asset=Asset(**asset), observation=Observation(**observation),
        provenance=Provenance(source_kind=provenance["source_kind"],
                              source_ref=provenance["source_ref"],
                              collected_at=provenance["collected_at"],
                              evidence=Evidence(**evidence)),
    )


def parse_record(text):
    """Strictly validate and decode a current v2 record; never auto-migrate."""
    value = _load(text)
    if value["schema_version"] != CURRENT_VERSION:
        _fail("migration_required")
    return _current_record(value)


def migrate_record(text):
    """Explicit v1 -> v2 migration, or validated v2 identity operation.

    The legacy format is a synthetic input contract, not existing released data.
    It contains all required semantic fields and only lacks derived IDs.
    """
    value = _load(text)
    if value["schema_version"] == LEGACY_VERSION:
        asset_id, evidence_id, observation_id = _ids(value)
        value["schema_version"] = CURRENT_VERSION
        value["asset"]["id"] = asset_id
        value["provenance"]["evidence"]["id"] = evidence_id
        value["observation"]["id"] = observation_id
    _validate(value, schema_document(CURRENT_VERSION))
    _semantic_checks(value)
    return _current_record(value)


def encode_record(record):
    """Canonical JSON; revalidate even records constructed directly."""
    if (type(record) is not ObservationRecord or type(record.asset) is not Asset
            or type(record.observation) is not Observation
            or type(record.provenance) is not Provenance
            or type(record.provenance.evidence) is not Evidence):
        _fail("invalid_type")
    # Do not deepcopy arbitrary objects supplied in place of primitive fields.
    def values(obj):
        return {field.name: getattr(obj, field.name) for field in fields(obj)}

    value = values(record)
    value["asset"] = values(record.asset)
    value["observation"] = values(record.observation)
    value["provenance"] = values(record.provenance)
    value["provenance"]["evidence"] = values(record.provenance.evidence)
    _validate(value, schema_document(CURRENT_VERSION))
    _semantic_checks(value)
    _current_record(value)
    return _canonical(value)


def verify_fixture_evidence(record, content):
    """Compare a bounded in-memory synthetic artifact to its declared digest.

    No reads, writes, or external requests. This is integrity only, not source
    authentication or a secret detector.
    """
    validated = parse_record(encode_record(record))
    if type(content) is not bytes or len(content) > MAX_EVIDENCE_BYTES:
        _fail("invalid_evidence_bytes")
    return hashlib.sha256(content).hexdigest() == validated.provenance.evidence.sha256
