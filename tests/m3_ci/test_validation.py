# SPDX-License-Identifier: GPL-3.0-or-later

import copy
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("validate_m3", ROOT / "scripts/validate-m3.py")
M3 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M3)


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.manifest_digest = "f" * 64
        self.manifest = {
            "schema_version": 1, "scope": "validation-only", "deployable": False,
            "artifacts": {
                name: {"size_bytes": size, "sha256": digest}
                for name, (size, digest) in M3.ARTIFACT_BASELINES.items()
            },
        }
        self.layout = {
            **copy.deepcopy(self.manifest), "profile": "synthetic", "valid": True, "errors": [],
            "package_manifest_sha256": self.manifest_digest, "layout_summary": M3.LAYOUT_COUNTS.copy(),
        }

    def test_test_floor_rejects_empty_or_incomplete_suite(self):
        result = unittest.TestResult()
        for count in (0, 3):
            result.testsRun = count
            with self.subTest(count=count), self.assertRaisesRegex(M3.ValidationError, "fewer than"):
                M3.check_test_result("artifacts", result)
        result.testsRun = 4
        M3.check_test_result("artifacts", result)

    def test_required_suite_rejects_skip_expected_failure_and_failure(self):
        for attr in ("skipped", "expectedFailures", "failures"):
            result = unittest.TestResult()
            result.testsRun = 4
            getattr(result, attr).append((None, "fixture"))
            with self.subTest(result=attr), self.assertRaisesRegex(M3.ValidationError, "must run and pass"):
                M3.check_test_result("artifacts", result)

    def test_firmware_snapshot_tracks_source_and_runtime_harness(self):
        docs = b"040000 tree doc\tdocs\0"
        source = b"100644 blob source\tactions.c\0"
        harness = b"040000 tree runtime\ttests/runtime\0"
        digest = M3.firmware_tree_fingerprint(docs + source, harness)
        self.assertEqual(M3.firmware_tree_fingerprint(source, harness), digest)
        self.assertNotEqual(M3.firmware_tree_fingerprint(source.replace(b"source", b"changed"), harness), digest)
        self.assertNotEqual(M3.firmware_tree_fingerprint(source, b""), digest)

    def test_baseline_accepts_all_artifact_identities_and_bound_layout(self):
        M3.verify_replica_metadata(self.manifest, self.manifest_digest, self.layout)

    def test_equal_but_wrong_artifacts_cannot_pass(self):
        for name in M3.ARTIFACT_BASELINES:
            manifest = copy.deepcopy(self.manifest)
            layout = copy.deepcopy(self.layout)
            for record in (manifest, layout):
                record["artifacts"][name]["sha256"] = "0" * 64
            with self.subTest(artifact=name), self.assertRaisesRegex(M3.ValidationError, "M3 baseline"):
                M3.verify_replica_metadata(manifest, self.manifest_digest, layout)

    def test_wrong_package_scope_is_rejected(self):
        self.manifest["deployable"] = True
        with self.assertRaisesRegex(M3.ValidationError, "scope must be validation-only"):
            M3.verify_replica_metadata(self.manifest, self.manifest_digest, self.layout)

    def test_stale_mismatched_and_failed_layout_reports_are_rejected(self):
        for field, value in (("package_manifest_sha256", "0" * 64), ("artifacts", {}), ("valid", False)):
            layout = {**self.layout, field: value}
            with self.subTest(field=field), self.assertRaisesRegex(M3.ValidationError, "exact package manifest"):
                M3.verify_replica_metadata(self.manifest, self.manifest_digest, layout)

    def test_replica_inputs_require_exact_canonical_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = [root / f"report-{name}" / "report.json" for name in ("a", "b")]
            for path in paths:
                path.parent.mkdir()
                path.write_bytes(M3.canonical_json({"pass": True}))
            self.assertEqual(M3.read_pair(root, "report", "report.json")[0], {"pass": True})
            paths[1].write_bytes(b'{"pass":true}')
            with self.assertRaisesRegex(M3.ValidationError, "files differ"):
                M3.read_pair(root, "report", "report.json")
            paths[0].write_bytes(paths[1].read_bytes())
            with self.assertRaisesRegex(M3.ValidationError, "not canonical"):
                M3.read_pair(root, "report", "report.json")

    def test_identical_component_reports_must_agree_with_package(self):
        records = {
            "vmlinux": {"validation": {"class": "ELF32"}},
            "synthetic-validation.dtb": {"validation": {"fdt_version": 17}},
            "synthetic-validation.cpio": {"validation": {"format": "newc"}},
        }
        elf = {"valid": True, "identity": {"class": "ELF32"}}
        dtb = {"validation": {"fdt_version": 17}}
        cpio = {"valid": True, "format": "newc"}
        reports = [(elf, "elf"), (dtb, "dtb"), (cpio, "cpio")]
        with patch.object(M3, "read_pair", side_effect=reports):
            self.assertEqual(M3.compare_component_reports(Path(), records)["vmlinux"], "elf")
        dtb["validation"]["fdt_version"] = 16
        with patch.object(M3, "read_pair", side_effect=reports):
            with self.assertRaisesRegex(M3.ValidationError, "disagree with the package"):
                M3.compare_component_reports(Path(), records)


if __name__ == "__main__":
    unittest.main()
