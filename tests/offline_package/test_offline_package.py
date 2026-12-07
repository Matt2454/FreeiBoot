# SPDX-License-Identifier: GPL-3.0-or-later

import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PACKAGE = load_script("build-offline-artifact-package")
KERNEL = load_script("build-arm32-kernel")
LOCK = PACKAGE.read_json(ROOT / PACKAGE.LOCK)
REAL_RUN = PACKAGE.run_script


def synthetic_elf():
    ident = b"\x7fELF\x01\x01\x01" + bytes(9)
    header = struct.pack("<HHIIIIIHHHHHH", 2, 40, 1, 0, 52, 0, 0x05000000, 52, 32, 1, 0, 0, 0)
    return ident + header + struct.pack("<I", 1) + bytes(28)


def synthetic_dtb():
    tokens = struct.pack(">II", 1, 0)  # root
    tokens += struct.pack(">I", 1) + b"chosen\0\0"
    tokens += struct.pack(">III", 3, 16, 0) + b"validation-only\0"
    tokens += struct.pack(">III", 2, 2, 9)
    strings = b"a4linux,scope\0"
    strings_offset = 56 + len(tokens)
    header = struct.pack(
        ">10I", 0xD00DFEED, strings_offset + len(strings), 56, strings_offset, 40,
        17, 16, 0, len(strings), len(tokens),
    )
    return header + bytes(16) + tokens + strings


class OfflinePackageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.inputs = self.root / "inputs"
        self.inputs.mkdir()
        input_names = {item["filename"] for item in LOCK["artifacts"] if item["id"] in (
            LOCK["kernel"]["archive_artifact"], "arm-linux-cross",
        )}
        input_names.add(Path(LOCK["kernel"]["signature"]["url"]).name)
        input_names.add(KERNEL.SOURCE_KEY_FILE)
        for name in input_names:
            (self.inputs / name).write_bytes(b"stub build input")
        self.kernel_args = []

    def run_with_synthetic_builders(self, script, *args):
        if script == "build-arm32-kernel.py":
            output = args[1]
            self.kernel_args.append(args)
            (output / "build").mkdir(parents=True)
            path = output / "build/vmlinux"
            path.write_bytes(synthetic_elf())
            report = {
                "artifact": PACKAGE.file_identity(path),
                "configuration": {"effective_config_sha256": "0" * 64, "selected_machine_or_platform": None},
                "host_tools": {"python": "synthetic test host"},
                "toolchain": {"gcc_version": "synthetic test compiler"},
                "build_duration_seconds": len(self.kernel_args),
            }
            for name in ("arm32-artifact-identity.json", "effective-config.txt", "elf-inspection.txt", "build.log"):
                (output / name).write_text(str(output), encoding="utf-8")
        elif script == "build-synthetic-dtb.py":
            output = args[1]
            output.mkdir()
            path = output / "synthetic-validation.dtb"
            path.write_bytes(synthetic_dtb())
            report = {
                "artifact": PACKAGE.file_identity(path),
                "compiler": {"version_output": "synthetic test compiler"},
            }
        else:
            return REAL_RUN(script, *args)
        (output / "build-report.json").write_bytes(PACKAGE.canonical_json(report))
        return ""

    def build(self, replica):
        output = self.root / replica
        with (
            patch.object(PACKAGE.platform, "python_version", return_value=LOCK["python_runtime"]["version"]),
            patch.object(PACKAGE, "run_script", side_effect=self.run_with_synthetic_builders),
        ):
            manifest = PACKAGE.build_package(output, self.inputs, LOCK, 2)
        return output / "artifacts", manifest

    def test_two_clean_builds_validate_and_compare_with_normalized_provenance(self):
        a, manifest = self.build("a")
        b, _ = self.build("b")
        self.assertNotEqual(self.kernel_args[0][1], self.kernel_args[1][1])
        for args in self.kernel_args:
            for flag in ("--source-archive", "--source-signature", "--source-key", "--toolchain-archive"):
                self.assertEqual(args[args.index(flag) + 1].parent, self.inputs)
        self.assertEqual(set(manifest["artifacts"]), set(PACKAGE.ARTIFACTS))
        self.assertIs(manifest["deployable"], False)
        self.assertNotIn("entry_point", manifest["artifacts"]["vmlinux"]["validation"])
        self.assertNotIn("build_duration_seconds", manifest)
        self.assertIn("GPL-2.0-only", manifest["artifacts"]["vmlinux"]["license"]["baseline"])
        result = subprocess.run(
            [sys.executable, PACKAGE.__file__, "compare", str(a), str(b)],
            capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        self.assertEqual(json.loads(result.stdout), manifest)

    def test_missing_staged_public_key_fails_before_invoking_any_builder(self):
        (self.inputs / KERNEL.SOURCE_KEY_FILE).unlink()
        with patch.object(PACKAGE, "run_script") as command:
            with self.assertRaisesRegex(PACKAGE.PackageError, "Missing staged input"):
                PACKAGE.build_components(self.root, self.inputs, LOCK, 2)
        command.assert_not_called()

    def test_local_public_key_is_imported_without_network_lookup(self):
        fingerprint = LOCK["kernel"]["signature"]["primary_key_fingerprint"]
        environment = {"GNUPGHOME": str(self.root / "gnupg")}
        key_path = self.inputs / KERNEL.SOURCE_KEY_FILE
        with patch.object(KERNEL, "run_capture", side_effect=["", f"fpr:::::::::{fingerprint}:"]) as command:
            actual = KERNEL.primary_fingerprint(environment, "release-signer", fingerprint, key_path)
        self.assertEqual(actual, fingerprint)
        self.assertEqual([call.args[0] for call in command.call_args_list], [
            ["gpg", "--batch", "--import", str(key_path)],
            ["gpg", "--batch", "--with-colons", "--fingerprint", fingerprint],
        ])

    def test_corrupt_artifacts_are_rejected_by_each_independent_validator(self):
        a, _ = self.build("a")
        for name, script in PACKAGE.ARTIFACTS.items():
            with self.subTest(name=name):
                path = a / name
                original = path.read_bytes()
                path.write_bytes(b"invalid")
                with self.assertRaisesRegex(PACKAGE.PackageError, script):
                    PACKAGE.check_package(a, LOCK)
                path.write_bytes(original)

    def test_well_formed_artifact_with_stale_digest_is_rejected(self):
        a, _ = self.build("a")
        path = a / "vmlinux"
        path.write_bytes(path.read_bytes() + b"extra file bytes")
        with self.assertRaisesRegex(PACKAGE.PackageError, "disagree with the manifest"):
            PACKAGE.check_package(a, LOCK)

    def test_canonical_manifest_difference_fails_comparison(self):
        a, _ = self.build("a")
        b, manifest = self.build("b")
        manifest["dependency_pins"]["linux"]["commit"] = "0" * 40
        (b / "provenance.json").write_bytes(PACKAGE.canonical_json(manifest))
        with self.assertRaisesRegex(PACKAGE.PackageError, "manifests differ"):
            PACKAGE.compare_packages(a, b, LOCK)

    def test_noncanonical_and_deployable_manifests_are_rejected(self):
        a, manifest = self.build("a")
        path = a / "provenance.json"
        path.write_bytes(json.dumps(manifest).encode("utf-8"))
        with self.assertRaisesRegex(PACKAGE.PackageError, "Invalid canonical"):
            PACKAGE.check_package(a, LOCK)
        manifest["deployable"] = True
        path.write_bytes(PACKAGE.canonical_json(manifest))
        with self.assertRaisesRegex(PACKAGE.PackageError, "Invalid canonical"):
            PACKAGE.check_package(a, LOCK)

    def test_rejects_reused_output_unexpected_file_and_same_replica(self):
        a, _ = self.build("a")
        with self.assertRaisesRegex(PACKAGE.PackageError, "new directory"):
            PACKAGE.build_package(a.parent, self.inputs, LOCK, 2)
        with self.assertRaisesRegex(PACKAGE.PackageError, "two different replica"):
            PACKAGE.compare_packages(a, a, LOCK)
        (a / "extra.txt").write_bytes(b"unexpected")
        with self.assertRaisesRegex(PACKAGE.PackageError, "exactly three artifacts"):
            PACKAGE.check_package(a, LOCK)


if __name__ == "__main__":
    unittest.main()
