# SPDX-License-Identifier: GPL-3.0-or-later

import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import test_offline_package as fixtures


VALIDATOR = fixtures.load_script("validate-synthetic-artifact-layout")
PACKAGE = VALIDATOR.PACKAGE
LOCK = fixtures.LOCK


class SyntheticArtifactLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workspace = tempfile.TemporaryDirectory()
        cls.addClassCleanup(workspace.cleanup)
        directory = Path(workspace.name)
        (directory / "vmlinux").write_bytes(fixtures.synthetic_elf())
        (directory / "synthetic-validation.dtb").write_bytes(fixtures.synthetic_dtb())
        PACKAGE.run_script("synthetic-initramfs.py", "build", "--output", directory / "synthetic-validation.cpio")
        cls.baseline = directory
        input_hashes = {name: PACKAGE.file_identity(PACKAGE.ROOT / name)["sha256"] for name in PACKAGE.PROJECT_INPUTS}
        cls.manifest = {
            **PACKAGE.PACKAGE_SCOPE,
            "artifacts": PACKAGE.inspect_artifacts(directory, LOCK),
            "project_input_sha256": input_hashes,
            "configuration": {
                "fragment": PACKAGE.FRAGMENT, "fragment_sha256": input_hashes[PACKAGE.FRAGMENT],
                "effective_config_sha256": "0" * 64,
                "selected_architecture": "ARMv7 with generic multiplatform support",
                "selected_machine_or_platform": None,
            },
            "dependency_pins": PACKAGE.dependency_pins(LOCK, "0" * 64),
            "observed_build_tools": {
                "kernel_host_tools": {"python": LOCK["python_runtime"]["version"]},
                "arm_cross_compiler": "synthetic fixture GCC 14.2.1",
                "dtc": f"Version: DTC {LOCK['device_tree_compiler']['upstream_version']}",
            },
        }
        (directory / "provenance.json").write_bytes(PACKAGE.canonical_json(cls.manifest))

    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.directory = shutil.copytree(self.baseline, self.root / "replica-a")

    def write_manifest(self, manifest):
        (self.directory / "provenance.json").write_bytes(PACKAGE.canonical_json(manifest))

    def run_cli(self, directory, seed):
        return subprocess.run(
            [sys.executable, VALIDATOR.__file__, str(directory)],
            env={**os.environ, "PYTHONHASHSEED": seed}, capture_output=True, check=False,
        )

    def assert_rejected(self, code):
        report = VALIDATOR.validate_package_layout(self.directory)
        self.assertIs(report["valid"], False)
        self.assertIn(code, {error["code"] for error in report["errors"]})
        return report

    def test_valid_package_reports_same_bytes_across_directories_and_hash_seeds(self):
        second = shutil.copytree(self.baseline, self.root / "replica-b")
        results = [self.run_cli(directory, seed) for directory, seed in ((self.directory, "1"), (second, "2"))]
        for result in results:
            self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.assertEqual(results[0].stdout, results[1].stdout)
        report = json.loads(results[0].stdout)
        self.assertIs(report["valid"], True)
        self.assertIs(report["deployable"], False)
        self.assertEqual(report["profile"], "synthetic")
        self.assertEqual(report["layout_summary"], {"regions": 3, "reservations": 3, "elf_images": 0, "load_segments": 0})
        self.assertEqual(report["package_manifest_sha256"], PACKAGE.file_identity(self.directory / "provenance.json")["sha256"])
        for name in PACKAGE.ARTIFACTS:
            self.assertEqual(report["artifacts"][name], PACKAGE.file_identity(self.directory / name))

    def test_invalid_packages_report_deterministic_failure_and_exit_status(self):
        second = shutil.copytree(self.baseline, self.root / "replica-b")
        for directory in (self.directory, second):
            (directory / "vmlinux").unlink()
        results = [self.run_cli(directory, seed) for directory, seed in ((self.directory, "1"), (second, "2"))]
        for result in results:
            self.assertEqual(result.returncode, 1, result.stderr.decode())
        self.assertEqual(results[0].stdout, results[1].stdout)
        self.assertEqual(json.loads(results[0].stdout)["errors"][0]["code"], "invalid_package")

    def test_layout_validator_rejects_overlap_overflow_and_unknown_evidence(self):
        for mutation, code in (("overlap", "overlap"), ("overflow", "integer_overflow"), ("evidence", "untrusted_evidence")):
            config = VALIDATOR.synthetic_config(self.manifest["artifacts"])
            if mutation == "overlap":
                config["reservations"][1].update(start=config["reservations"][0]["start"], within="test-region-1")
            elif mutation == "overflow":
                config["regions"][0]["start"] = (1 << 32) - 1
            else:
                config["regions"][0]["evidence"] = "unknown"
            with self.subTest(mutation=mutation), patch.object(VALIDATOR, "synthetic_config", return_value=config):
                self.assert_rejected(code)

    def test_verified_artifact_larger_than_its_test_region_is_out_of_bounds(self):
        path = self.directory / "vmlinux"
        with path.open("r+b") as stream:
            stream.truncate(VALIDATOR.TEST_REGION_BYTES)
        manifest = copy.deepcopy(self.manifest)
        manifest["artifacts"]["vmlinux"].update(PACKAGE.file_identity(path))
        self.write_manifest(manifest)
        self.assertIs(VALIDATOR.validate_package_layout(self.directory)["valid"], True)

        with path.open("ab") as stream:
            stream.write(b"\0")
        manifest["artifacts"]["vmlinux"].update(PACKAGE.file_identity(path))
        self.write_manifest(manifest)
        self.assert_rejected("out_of_bounds")

    def test_malformed_manifest_and_missing_manifest_are_rejected(self):
        path = self.directory / "provenance.json"
        path.write_bytes(b'{"schema_version":1,"schema_version":1}')
        self.assert_rejected("invalid_package")
        path.unlink()
        self.assert_rejected("invalid_package")

    def test_missing_inconsistent_and_wrongly_typed_artifact_metadata_are_rejected(self):
        for field in ("validation", "sha256", "size_bytes"):
            manifest = copy.deepcopy(self.manifest)
            record = manifest["artifacts"]["synthetic-validation.dtb"]
            if field == "validation":
                del record[field]
            elif field == "sha256":
                record[field] = "0" * 64
            else:
                record[field] = float(record[field])
            with self.subTest(field=field):
                self.write_manifest(manifest)
                self.assert_rejected("invalid_package")

    def test_corrupted_artifact_is_rejected_even_with_updated_digest(self):
        path = self.directory / "synthetic-validation.cpio"
        path.write_bytes(b"corrupt")
        manifest = copy.deepcopy(self.manifest)
        manifest["artifacts"][path.name].update(PACKAGE.file_identity(path))
        self.write_manifest(manifest)
        self.assert_rejected("invalid_package")

    def test_missing_and_inconsistent_provenance_fields_are_rejected(self):
        for field, mutator in (
            ("dependency_pins", lambda m: m["dependency_pins"]["linux"].update(commit="0" * 40)),
            ("configuration", lambda m: m["configuration"].update(fragment_sha256="0" * 64)),
            ("project_input_sha256", lambda m: m["project_input_sha256"].update({PACKAGE.LOCK: "0" * 64})),
            ("observed_build_tools", lambda m: m.pop("observed_build_tools")),
        ):
            manifest = copy.deepcopy(self.manifest)
            mutator(manifest)
            with self.subTest(field=field):
                self.write_manifest(manifest)
                self.assert_rejected("inconsistent_provenance")


if __name__ == "__main__":
    unittest.main()
