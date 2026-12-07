#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Run required M3 regressions and summarize the host-only CI results."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
BASE_COMMIT = "87294c80a844512d455e82b65a0f017a56836051"
FIRMWARE_TREE_SHA256 = "5ecafb74680edee4ea2b85e4e008894853cd1cc5f16ffdaa9f4bb92000b0489d"
HOST_ONLY_DIRECTORIES = {b".github", b"docs", b"scripts", b"tests"}
FIRMWARE_CHECK_PATHS = ("scripts/build-atv2g.py", "tests/runtime")
TEST_MINIMUMS = {
    "artifacts": 4, "dependencies": 12, "device_tree": 10, "initramfs": 12,
    "kernel": 8, "layout": 16, "offline_package": 16, "m3_ci": 9,
}
ARTIFACT_BASELINES = {
    "vmlinux": (1944184, "9ad76e5a942b03101e65875baf6d620c2b33b2d9637efe01b392fcca053dd5df"),
    "synthetic-validation.dtb": (130, "a8792e0a620b43f39ca80e670b4962b76c58e82a547b9baed4b91d36b6764841"),
    "synthetic-validation.cpio": (520, "2bce47ed1036b93cc1f186a0e49c61a3ac9334c8a100b6254ad7360e16d775c5"),
}
LAYOUT_COUNTS = {"regions": 3, "reservations": 3, "elf_images": 0, "load_segments": 0}


class ValidationError(ValueError):
    pass


def canonical_json(data):
    return (json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")


def load_layout_validator():
    path = ROOT / "scripts/validate-synthetic-artifact-layout.py"
    spec = importlib.util.spec_from_file_location("m3_layout_validator", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_lock():
    return json.loads((ROOT / "docs/platform/kernel-toolchain-provenance.json").read_bytes())


def check_python(lock):
    expected = lock["python_runtime"]["version"]
    if platform.python_implementation() != "CPython" or platform.python_version() != expected:
        raise ValidationError(f"Expected pinned CPython {expected}, found {platform.python_version()}.")


def check_test_result(name, result):
    if result.testsRun < TEST_MINIMUMS[name]:
        raise ValidationError(f"{name} ran {result.testsRun} tests, fewer than the required {TEST_MINIMUMS[name]}.")
    if not result.wasSuccessful() or result.skipped or result.expectedFailures:
        raise ValidationError(f"Every required {name} test must run and pass without a skip or expected failure.")


def run_tests(name):
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests" / name))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    check_test_result(name, result)
    print(f"{name}: all {result.testsRun} required tests passed.")


def git_output(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def firmware_tree_fingerprint(root_entries, extra_entries):
    records = [
        entry for entry in root_entries.split(b"\0")
        if entry and entry.split(b"\t", 1)[1] not in HOST_ONLY_DIRECTORIES
    ]
    records.extend(entry for entry in extra_entries.split(b"\0") if entry)
    return hashlib.sha256(b"\0".join(sorted(records))).hexdigest()


def check_firmware_tree():
    digest = firmware_tree_fingerprint(
        git_output("ls-tree", "-z", "HEAD"),
        git_output("ls-tree", "-z", "HEAD", "--", *FIRMWARE_CHECK_PATHS),
    )
    if digest != FIRMWARE_TREE_SHA256:
        raise ValidationError(f"Firmware source or compile/mock harness differs from the M3.6 baseline: {digest}.")
    return {"baseline_commit": BASE_COMMIT, "tracked_tree_sha256": digest, "result": "pass"}


def read_pair(root, prefix, filename):
    first, second = [
        (root / f"{prefix}-{replica}" / filename).read_bytes() for replica in ("a", "b")
    ]
    if first != second:
        raise ValidationError(f"Replica {filename} files differ.")
    report = json.loads(first)
    if not isinstance(report, dict) or canonical_json(report) != first:
        raise ValidationError(f"Replica {filename} is not canonical JSON.")
    return report, hashlib.sha256(first).hexdigest()


def verify_replica_metadata(manifest, manifest_sha256, layout_report):
    records = manifest["artifacts"]
    identities = {name: {"size_bytes": size, "sha256": digest} for name, (size, digest) in ARTIFACT_BASELINES.items()}
    observed = {
        name: {key: record[key] for key in ("size_bytes", "sha256")}
        for name, record in records.items()
    }
    if canonical_json(observed) != canonical_json(identities):
        raise ValidationError("Artifact size or SHA-256 disagrees with the verified M3 baseline.")

    expected_scope = {"schema_version": 1, "scope": "validation-only", "deployable": False}
    if any(canonical_json(manifest.get(key)) != canonical_json(value) for key, value in expected_scope.items()):
        raise ValidationError("Package scope must be validation-only.")
    expected_report = {
        **expected_scope, "profile": "synthetic", "valid": True, "errors": [],
        "package_manifest_sha256": manifest_sha256, "artifacts": identities, "layout_summary": LAYOUT_COUNTS,
    }
    if canonical_json(layout_report) != canonical_json(expected_report):
        raise ValidationError("Synthetic layout report does not verify this exact package manifest and artifact set.")


def compare_component_reports(reports, records):
    elf, elf_hash = read_pair(reports / "kernel-build-replicas", "kernel-build", "arm32-artifact-identity.json")
    dtb, dtb_hash = read_pair(reports / "synthetic-dtb-replicas", "synthetic-dtb", "build-report.json")
    cpio, cpio_hash = read_pair(reports / "synthetic-initramfs-replicas", "synthetic-initramfs", "build-report.json")
    expected_elf = records["vmlinux"]["validation"]
    expected_cpio = records["synthetic-validation.cpio"]["validation"]
    if (
        elf["valid"] is not True
        or cpio["valid"] is not True
        or {key: elf["identity"][key] for key in expected_elf} != expected_elf
        or dtb["validation"] != records["synthetic-validation.dtb"]["validation"]
        or {key: cpio[key] for key in expected_cpio} != expected_cpio
    ):
        raise ValidationError("Component validation reports disagree with the package manifest.")
    return {"vmlinux": elf_hash, "synthetic-validation.dtb": dtb_hash, "synthetic-validation.cpio": cpio_hash}


def make_summary(reports, lock):
    head = git_output("rev-parse", "HEAD").decode("ascii").strip()
    if head != os.environ["GITHUB_SHA"]:
        raise ValidationError("The checkout commit disagrees with the GitHub Actions run.")
    manifest, manifest_hash = read_pair(reports / "offline-package-replicas", "offline-package", "provenance.json")
    layout, layout_hash = read_pair(
        reports / "synthetic-layout-replicas", "synthetic-artifact-layout", "synthetic-artifact-layout.json",
    )
    load_layout_validator().check_provenance(manifest, lock)
    verify_replica_metadata(manifest, manifest_hash, layout)
    component_hashes = compare_component_reports(reports, manifest["artifacts"])
    return {
        "schema_version": 1, "milestone": "M3", "decision": "GO", "scope": "software-only", "deployable": False,
        "ci": {
            "commit": head, "repository": os.environ["GITHUB_REPOSITORY"],
            "run_id": int(os.environ["GITHUB_RUN_ID"]), "attempt": int(os.environ["GITHUB_RUN_ATTEMPT"]),
        },
        "artifacts": manifest["artifacts"],
        "sources_and_tools": manifest["dependency_pins"],
        "observed_build_tools": manifest["observed_build_tools"],
        "effective_kernel_config_sha256": manifest["configuration"]["effective_config_sha256"],
        "replica_comparison": {
            "replicas": ["a", "b"], "artifact_sizes_and_sha256_match": True,
            "canonical_provenance_sha256": manifest_hash, "synthetic_layout_report_sha256": layout_hash,
            "component_report_sha256": component_hashes,
            "layout_summary": layout["layout_summary"],
        },
        "required_python_test_minimums": TEST_MINIMUMS,
        "required_mocked_storage_suites": ["nand", "hfs", "lwvm", "vsvfl", "yaftl"],
        "firmware_compile_reproducibility": "pass",
        "firmware_static_guard": check_firmware_tree(),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    tests = commands.add_parser("test", help="run a mandatory Python test suite")
    tests.add_argument("suite", choices=sorted(TEST_MINIMUMS))
    commands.add_parser("check-firmware-tree", help="verify the committed firmware source and host harness snapshot")
    summary = commands.add_parser("summarize-ci", help="validate both CI replicas and write a commit-bound summary")
    summary.add_argument("--reports", type=Path, required=True)
    summary.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        lock = read_lock()
        check_python(lock)
        if args.command == "test":
            run_tests(args.suite)
        elif args.command == "check-firmware-tree":
            print(canonical_json(check_firmware_tree()).decode("utf-8"), end="")
        else:
            data = canonical_json(make_summary(args.reports, lock))
            args.output.write_bytes(data)
            print(data.decode("utf-8"), end="")
    except (OSError, ValueError, TypeError, KeyError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
