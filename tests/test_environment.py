"""Offline tests for dependency manifest and presence reporting."""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "check_environment", ROOT / "scripts/check_environment.py")
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)
MANIFEST = json.loads((ROOT / "environment/tool-manifest.json").read_text())


class EnvironmentBaseline(unittest.TestCase):
    def test_metadata(self):
        self.assertEqual(MANIFEST["schema_version"], 1)
        ids = [t["id"] for t in MANIFEST["tools"]]
        self.assertEqual(len(ids), len(set(ids)))
        for tool in MANIFEST["tools"]:
            for field in ("id", "source", "license", "version_policy", "status"):
                self.assertTrue(tool[field])
            self.assertIsInstance(tool["required"], bool)

    def test_missing_required_executable(self):
        results = CHECK.inspect_tools(MANIFEST, locate=lambda _: None,
                                      python_version=(3, 11, 0), sqlite_version="3.40.1")
        self.assertEqual(CHECK.exit_status(results), 1)
        self.assertEqual(next(r for r in results if r["id"] == "dpkg-query")["status"], "missing")

    def test_missing_optional_executables(self):
        results = CHECK.inspect_tools(MANIFEST,
                                      locate=lambda name: name if name == "dpkg-query" else None,
                                      python_version=(3, 11, 0), sqlite_version="3.40.1")
        self.assertEqual(CHECK.exit_status(results), 0)
        self.assertEqual([r["status"] for r in results if not r["required"]],
                         ["missing", "missing", "missing"])

    def test_incompatible_python(self):
        results = CHECK.inspect_tools(MANIFEST, locate=lambda name: name,
                                      python_version=(3, 10, 9), sqlite_version="3.40.1")
        self.assertEqual(CHECK.exit_status(results), 1)
        self.assertEqual(results[0]["status"], "incompatible")

    def test_kali_platform_gate(self):
        results = CHECK.inspect_tools(MANIFEST, locate=lambda name: name,
                                      python_version=(3, 11, 0), sqlite_version="3.40.1")
        self.assertEqual(CHECK.exit_status(results, True, "kali", "x86_64"), 0)
        self.assertEqual(CHECK.exit_status(results, True, "debian", "x86_64"), 1)
        self.assertEqual(CHECK.exit_status(results, True, "kali", "aarch64"), 1)

    def test_present_tool_not_claimed_validated(self):
        result = CHECK.inspect_tools(MANIFEST, locate=lambda name: name)[-1]
        self.assertEqual(result["status"], "present_unverified")
        self.assertIsNone(result["version"])

    def test_fixture_is_unprivileged(self):
        fixture = (ROOT / "environment/Dockerfile").read_text()
        self.assertIn("USER 65534:65534", fixture)
        self.assertIn("apt-get install -y --no-install-recommends", fixture)

    def test_pinned_base_and_packages(self):
        fixture = (ROOT / "environment/Dockerfile").read_text()
        self.assertRegex(MANIFEST["base_image"]["reference"], r"@sha256:[a-f0-9]{64}$")
        self.assertIn("FROM " + MANIFEST["base_image"]["reference"], fixture)
        self.assertRegex(MANIFEST["package_inventory_sha256"], r"^[a-f0-9]{64}$")
        lock = (ROOT / MANIFEST["added_packages_lock"]).read_text().splitlines()
        self.assertEqual(len(lock), len(set(lock)))
        for entry in lock:
            self.assertRegex(entry, r"^[a-z0-9.+-]+(?::amd64)?=[0-9a-zA-Z.+:~%-]+$")
        for tool in MANIFEST["tools"]:
            if tool.get("package"):
                self.assertIn(tool["package"] + "=" + tool["package_version"], lock)

    def test_exact_fixture_version_drift(self):
        versions = {t["id"]: t.get("observed_version") for t in MANIFEST["tools"]}
        actual = CHECK.inspect_tools(MANIFEST, locate=lambda name: name,
                                     python_version=tuple(map(int, versions["python3"].split("."))),
                                     sqlite_version=versions["sqlite-library"])
        self.assertTrue(CHECK.matches_fixture_versions(actual, MANIFEST))
        actual[0]["version"] = "0.0.0"
        self.assertFalse(CHECK.matches_fixture_versions(actual, MANIFEST))

    def test_offline_container_wrapper(self):
        wrapper = (ROOT / "scripts/verify_fixture.sh").read_text()
        for option in ("--no-cache", "--network none", "--read-only",
                       "--cap-drop ALL", "--security-opt no-new-privileges",
                       "--tmpfs /tmp:rw,noexec,nosuid,nodev,size=32m,mode=1777"):
            self.assertIn(option, wrapper)
        self.assertIn("Package inventory drift", wrapper)
