"""Check development metadata locally; never install or execute external tools."""

import argparse
import json
import platform
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "environment/tool-manifest.json"


def inspect_tools(manifest, locate=shutil.which, python_version=None,
                  sqlite_version=None):
    """Return stable presence and version observations, not compatibility claims."""
    if python_version is None:
        python_version = sys.version_info[:3]
    if sqlite_version is None:
        sqlite_version = sqlite3.sqlite_version
    records = []
    for tool in manifest["tools"]:
        item = {"id": tool["id"], "required": tool["required"]}
        if tool["kind"] == "runtime":
            item["version"] = ".".join(map(str, python_version))
            item["status"] = "present" if tuple(python_version[:2]) >= (3, 11) else "incompatible"
        elif tool["kind"] == "stdlib":
            item["version"] = sqlite_version or None
            item["status"] = "present" if sqlite_version else "missing"
        elif tool["kind"] == "executable":
            item["version"] = None
            item["status"] = "present_unverified" if locate(tool["executable"]) else "missing"
        else:
            raise ValueError("unknown dependency kind")
        records.append(item)
    return records


def exit_status(records, require_kali=False, system=None, machine=None):
    if require_kali:
        if (system or platform.freedesktop_os_release().get("ID")) != "kali":
            return 1
        if (machine or platform.machine()) not in ("x86_64", "amd64"):
            return 1
    return int(any(r["required"] and r["status"] in ("missing", "incompatible")
                   for r in records))


def matches_fixture_versions(records, manifest):
    expected = {t["id"]: t["observed_version"] for t in manifest["tools"]
                if t["required"] and t.get("observed_version")}
    actual = {r["id"]: r["version"] for r in records}
    return all(actual.get(name) == version for name, version in expected.items())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-kali", action="store_true")
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    records = inspect_tools(manifest)
    print(json.dumps({"schema_version": manifest["schema_version"],
                      "dependencies": records}, indent=2, sort_keys=True))
    if args.require_kali and not matches_fixture_versions(records, manifest):
        print("Fixture version drift; check pinned manifest.", file=sys.stderr)
        return 1
    return exit_status(records, args.require_kali)


if __name__ == "__main__":
    raise SystemExit(main())
