"""Tests of .github/scripts/sbom_report (SBOM reporting of a VI package). Run from the
repository root: python -m unittest discover -s tests/python -p "test_*.py" -v"""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
import zipfile

SCRIPT = pathlib.Path(__file__).resolve().parents[2] / ".github" / "scripts" / "sbom-report.py"


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


class SbomReport(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.temp.name)
        self.vip = self.dir / "bench_demo-1.2.3.4.vip"
        with zipfile.ZipFile(self.vip, "w") as archive:
            archive.writestr("spec", 'Name="bench_demo"\nVersion="1.2.3.4"\nRequires="bench_core>=1.0.0, bench_io"\n')
            archive.writestr("File Group 0/vi.lib/bench_demo/Thing.vi", b"RSRC not a real vi")
        self.inventory = self.dir / "inventory.json"
        self.inventory.write_text(json.dumps({"dependencies": [
            {"name": "bench_core", "display_name": "Bench Core", "installed_version": "1.0.0.1", "status": "installed", "kind": "registry"},
            {"name": "bench_io", "display_name": "Bench IO", "installed_version": "2.0.0.0", "status": "installed", "kind": "registry"},
            {"name": "bench_extra", "display_name": "Bench Extra", "installed_version": "3.0.0.0", "status": "installed", "kind": "registry"},
        ]}), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_read_vip_names_the_spec(self):
        answer = run("read-vip", str(self.vip))
        self.assertEqual(answer.returncode, 0, answer.stderr)
        self.assertEqual(answer.stdout.splitlines(), ["name=bench_demo", "version=1.2.3.4", "requires=bench_core", "requires=bench_io"])

    REQUIRED = ["bench_core", "bench_io"]  # the Requires line of the spec written in setUp

    def test_build_then_check_passes_and_records_the_package(self):
        output = self.dir / "bench_demo.cdx.json"
        built = run("build", "--vip", str(self.vip), "--inventory", str(self.inventory), "--vipm-version", "2026.3.2", "--output", str(output))
        self.assertEqual(built.returncode, 0, built.stderr)
        checked = run("check", str(output))
        self.assertEqual(checked.returncode, 0, checked.stdout)
        self.assertNotIn("FAIL", checked.stdout)
        doc = json.loads(output.read_text(encoding="utf-8"))
        root = doc["metadata"]["component"]
        self.assertEqual(root["bom-ref"], "pkg:vipm/bench_demo@1.2.3.4")
        self.assertEqual(root["hashes"][0]["content"], __import__("hashlib").sha256(self.vip.read_bytes()).hexdigest())
        self.assertEqual(doc["metadata"]["tools"], [{"vendor": "JKI", "name": "vipm", "version": "2026.3.2"}])
        inventory = {entry["name"]: entry for entry in json.loads(self.inventory.read_text(encoding="utf-8"))["dependencies"]}
        by_name = {component["name"]: component for component in doc["components"]}
        self.assertEqual(sorted(by_name), self.REQUIRED)  # bench_extra is installed but not required: not a component
        for name in self.REQUIRED:
            entry = inventory[name]
            component = by_name[name]
            identifier = f"pkg:vipm/{name}@{entry['installed_version']}"
            self.assertEqual((component["bom-ref"], component["purl"], component["version"]), (identifier, identifier, entry["installed_version"]))
            self.assertEqual(component["properties"][2], {"name": "vipm:requirement", "value": {"bench_core": "bench_core>=1.0.0", "bench_io": "bench_io"}[name]})
        identifiers = [by_name[name]["bom-ref"] for name in self.REQUIRED]
        self.assertEqual(doc["dependencies"], [{"ref": root["bom-ref"], "dependsOn": identifiers}] + [{"ref": identifier, "dependsOn": []} for identifier in identifiers])

    def test_build_refuses_a_required_package_missing_from_the_inventory(self):
        absent = self.dir / "absent.json"
        absent.write_text(json.dumps({"dependencies": []}), encoding="utf-8")
        answer = run("build", "--vip", str(self.vip), "--inventory", str(absent), "--output", str(self.dir / "x.cdx.json"))
        self.assertEqual(answer.returncode, 1)
        self.assertIn("required packages not in the inventory", answer.stderr)
        self.assertFalse((self.dir / "x.cdx.json").exists())

    def assert_check_refuses(self, output, message):
        """check ends with exit 1, names the failed rule alone (the rule's text,
        without the counts that follow it in parentheses), writes nothing to
        stderr and leaves the document it read unchanged."""
        before = output.read_bytes()
        answer = run("check", str(output))
        self.assertEqual(answer.returncode, 1)
        failed = [line for line in answer.stdout.splitlines() if line.startswith("FAIL")]
        self.assertEqual(len(failed), 1)
        self.assertTrue(failed[0].startswith(f"FAIL {message}"), failed)
        self.assertEqual(answer.stderr, "")
        self.assertEqual(output.read_bytes(), before)

    def test_check_refuses_a_reference_outside_the_document(self):
        output = self.dir / "broken.cdx.json"
        run("build", "--vip", str(self.vip), "--inventory", str(self.inventory), "--output", str(output))
        doc = json.loads(output.read_text(encoding="utf-8"))
        doc["dependencies"][1]["dependsOn"] = ["pkg:vipm/nowhere@1.0.0"]
        output.write_text(json.dumps(doc), encoding="utf-8")
        self.assert_check_refuses(output, "dependencies: every ref and dependsOn entry is a bom-ref of the document")

    def test_check_refuses_a_component_without_a_node(self):
        output = self.dir / "orphan.cdx.json"
        run("build", "--vip", str(self.vip), "--inventory", str(self.inventory), "--output", str(output))
        doc = json.loads(output.read_text(encoding="utf-8"))
        doc["dependencies"] = [node for node in doc["dependencies"] if node["ref"] != "pkg:vipm/bench_io@2.0.0.0"]
        output.write_text(json.dumps(doc), encoding="utf-8")
        self.assert_check_refuses(output, "dependencies: the root and every component have a node")


if __name__ == "__main__":
    unittest.main()
