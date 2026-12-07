import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "verify-build-dependencies.py"
MANIFEST_PATH = ROOT / "docs/platform/kernel-toolchain-provenance.json"
WORKFLOW_PATH = ROOT / ".github/workflows/atv2g-reproducible.yml"
REQUIREMENTS_PATH = ROOT / "requirements/build-tools.txt"
MODULE_SPEC = importlib.util.spec_from_file_location("verify_build_dependencies", SCRIPT)
VERIFIER = importlib.util.module_from_spec(MODULE_SPEC)
MODULE_SPEC.loader.exec_module(VERIFIER)


class BuildDependencyVerificationTests(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        self.workflow = WORKFLOW_PATH.read_text(encoding="utf-8")
        self.requirements = REQUIREMENTS_PATH.read_text(encoding="utf-8")

    def test_checked_in_provenance_and_ci_pins_are_consistent(self):
        errors = VERIFIER.validate_manifest(self.manifest, self.workflow, self.requirements)
        self.assertEqual(errors, [])

    def test_invalid_or_missing_hashes_are_rejected(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["artifacts"][0]["sha256"] = "not-a-sha256"
        errors = VERIFIER.validate_manifest(manifest, self.workflow, self.requirements)
        self.assertIn("invalid_sha256", {error["code"] for error in errors})

    def test_workflow_action_tags_and_unlisted_actions_are_rejected(self):
        floating = self.workflow.replace(
            "actions/checkout@de0fac2e4500dabe0009e67214ff5f5447ce83dd",
            "actions/checkout@v6",
            1,
        )
        errors = VERIFIER.validate_manifest(self.manifest, floating, self.requirements)
        self.assertIn("workflow_action_drift", {error["code"] for error in errors})

        extra_action = self.workflow + "\n      - uses: example/action@0123456789012345678901234567890123456789\n"
        errors = VERIFIER.validate_manifest(self.manifest, extra_action, self.requirements)
        self.assertIn("workflow_action_drift", {error["code"] for error in errors})

    def test_moving_apt_snapshot_is_rejected(self):
        workflow = self.workflow.replace(
            "https://snapshot.ubuntu.com/ubuntu/20261207T000000Z/",
            "https://archive.ubuntu.com/ubuntu/",
        )
        errors = VERIFIER.validate_manifest(self.manifest, workflow, self.requirements)
        self.assertIn("apt_snapshot_drift", {error["code"] for error in errors})

    def test_device_tree_compiler_package_pins_and_hashes_are_validated(self):
        errors = VERIFIER.validate_manifest(self.manifest, self.workflow, self.requirements)
        self.assertEqual(errors, [])

        manifest = copy.deepcopy(self.manifest)
        manifest["device_tree_compiler"]["packages"][0]["sha256"] = "bad"
        errors = VERIFIER.validate_manifest(manifest, self.workflow, self.requirements)
        self.assertIn("invalid_dtc_package_hash", {error["code"] for error in errors})

        manifest = copy.deepcopy(self.manifest)
        manifest["device_tree_compiler"]["packages"][0]["version"] = "1.7.2-0"
        errors = VERIFIER.validate_manifest(manifest, self.workflow, self.requirements)
        self.assertIn("dtc_package_workflow_drift", {error["code"] for error in errors})

        manifest = copy.deepcopy(self.manifest)
        manifest["device_tree_compiler"]["packages"].pop()
        errors = VERIFIER.validate_manifest(manifest, self.workflow, self.requirements)
        self.assertIn("incomplete_dtc_packages", {error["code"] for error in errors})

        manifest = copy.deepcopy(self.manifest)
        manifest["device_tree_compiler"]["packages"][0]["artifact"] = "missing-package"
        errors = VERIFIER.validate_manifest(manifest, self.workflow, self.requirements)
        self.assertIn("missing_dtc_package_artifact", {error["code"] for error in errors})

    def test_device_tree_compiler_must_use_the_manifest_snapshot(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["device_tree_compiler"]["snapshot_uri"] = "https://archive.ubuntu.com/ubuntu/"
        errors = VERIFIER.validate_manifest(manifest, self.workflow, self.requirements)
        self.assertIn("dtc_snapshot_drift", {error["code"] for error in errors})

    def test_missing_ubuntu_archive_key_fingerprint_is_rejected(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["ci_host"]["apt_archive_key_fingerprint"] = "unverified"
        errors = VERIFIER.validate_manifest(manifest, self.workflow, self.requirements)
        self.assertIn("invalid_apt_key_fingerprint", {error["code"] for error in errors})

    def test_workflow_must_check_the_pinned_ubuntu_archive_key(self):
        workflow = self.workflow.replace(
            self.manifest["ci_host"]["apt_archive_key_fingerprint"],
            "0" * 40,
        )
        errors = VERIFIER.validate_manifest(self.manifest, workflow, self.requirements)
        self.assertIn("apt_keyring_drift", {error["code"] for error in errors})

    def test_wheel_lock_must_match_manifest_sha256(self):
        wheel_hash = next(
            item["sha256"]
            for item in self.manifest["artifacts"]
            if item["id"] == "scons-wheel"
        )
        requirements = self.requirements.replace(
            wheel_hash,
            "0" * 64,
        )
        errors = VERIFIER.validate_manifest(self.manifest, self.workflow, requirements)
        self.assertIn("requirements_hash_drift", {error["code"] for error in errors})

    def test_synthetic_artifact_hashes_pass_and_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            artifact_path = Path(directory) / "synthetic.bin"
            artifact_path.write_bytes(b"synthetic test artifact")
            expected = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
            artifacts = {"synthetic": {"sha256": expected}}
            self.assertTrue(VERIFIER.verify_artifact(artifacts, "synthetic", artifact_path)["valid"])
            artifacts["synthetic"]["sha256"] = "0" * 64
            result = VERIFIER.verify_artifact(artifacts, "synthetic", artifact_path)
            self.assertFalse(result["valid"])
            self.assertEqual(result["error"], "sha256_mismatch")
            artifacts["synthetic"]["sha256"] = None
            result = VERIFIER.verify_artifact(artifacts, "synthetic", artifact_path)
            self.assertFalse(result["valid"])
            self.assertEqual(result["error"], "invalid_artifact_digest")
            self.assertEqual(
                VERIFIER.verify_artifact(artifacts, "absent", artifact_path)["error"],
                "unknown_artifact",
            )

    def test_malformed_and_duplicate_json_keys_are_structured(self):
        cases = (
            (b"{", "manifest_input_error"),
            (b"\xff", "manifest_input_error"),
            (b'{"schema_version":1,"schema_version":1}', "duplicate_json_key"),
            (b'{"schema_version":NaN}', "manifest_input_error"),
        )
        for content, expected_code in cases:
            with self.subTest(expected_code=expected_code):
                with tempfile.TemporaryDirectory() as directory:
                    manifest_path = Path(directory) / "manifest.json"
                    manifest_path.write_bytes(content)
                    result = subprocess.run(
                        [sys.executable, str(SCRIPT), "--manifest", str(manifest_path)],
                        check=False,
                        capture_output=True,
                        text=True,
                    )
                self.assertEqual(result.returncode, 2, result.stderr)
                report = json.loads(result.stdout)
                self.assertFalse(report["valid"])
                self.assertIn(expected_code, {error["code"] for error in report["errors"]})

    def test_invalid_manifest_shape_is_reported_without_crashing(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest_path = Path(directory) / "manifest.json"
            manifest_path.write_text('{"schema_version":1,"artifacts":5}', encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--manifest",
                    str(manifest_path),
                    "--artifact",
                    "missing=/tmp/not-used",
                ],
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertIn("invalid_artifacts", {error["code"] for error in report["errors"]})
        self.assertIn("unknown_artifact", {error["code"] for error in report["errors"]})


if __name__ == "__main__":
    unittest.main()
