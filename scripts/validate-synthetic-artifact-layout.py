#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check verified package byte lengths in fixed, invented test regions."""

import argparse
import hashlib
import importlib.util
from pathlib import Path
import re
import sys


def load_script(name):
    path = Path(__file__).with_name(f"{name}.py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PACKAGE = load_script("build-offline-artifact-package")
LAYOUT = load_script("validate-memory-layout")
MANIFEST_FIELDS = {
    *PACKAGE.PACKAGE_SCOPE, "artifacts", "project_input_sha256", "configuration",
    "dependency_pins", "observed_build_tools",
}
SHA256 = re.compile(r"[a-f0-9]{64}")
TEST_ORIGIN = 37
TEST_REGION_BYTES = 3_000_000


def is_sha256(value):
    return isinstance(value, str) and SHA256.fullmatch(value) is not None


def check_provenance(manifest, lock):
    if set(manifest) != MANIFEST_FIELDS:
        raise ValueError("The manifest must have the complete M3.5 provenance fields.")

    inputs = manifest["project_input_sha256"]
    if not isinstance(inputs, dict) or set(inputs) != set(PACKAGE.PROJECT_INPUTS) or not all(
        is_sha256(digest) for digest in inputs.values()
    ):
        raise ValueError("Project input digests do not match the M3.5 schema.")
    if any(inputs[name] != PACKAGE.file_identity(PACKAGE.ROOT / name)["sha256"] for name in (
        PACKAGE.LOCK, PACKAGE.FRAGMENT, PACKAGE.DTS,
    )):
        raise ValueError("The dependency lock, kernel fragment, or DTS digest disagrees with this checkout.")

    configuration = manifest["configuration"]
    if not isinstance(configuration, dict) or set(configuration) != {
        "fragment", "fragment_sha256", "effective_config_sha256",
        "selected_architecture", "selected_machine_or_platform",
    } or (
        configuration["fragment"] != PACKAGE.FRAGMENT
        or configuration["fragment_sha256"] != inputs[PACKAGE.FRAGMENT]
        or not is_sha256(configuration["effective_config_sha256"])
        or configuration["selected_architecture"] != "ARMv7 with generic multiplatform support"
        or configuration["selected_machine_or_platform"] is not None
    ):
        raise ValueError("The kernel configuration provenance is incomplete or inconsistent.")

    pins = manifest["dependency_pins"]
    try:
        signature = pins["linux"]["signature"]["sha256"]
    except (KeyError, TypeError) as error:
        raise ValueError("The Linux detached signature digest is missing.") from error
    if not is_sha256(signature) or PACKAGE.canonical_json(pins) != PACKAGE.canonical_json(
        PACKAGE.dependency_pins(lock, signature)
    ):
        raise ValueError("The package dependency pins disagree with the checked-in lock.")

    observed = manifest["observed_build_tools"]
    if not isinstance(observed, dict) or set(observed) != {"kernel_host_tools", "arm_cross_compiler", "dtc"}:
        raise ValueError("Observed build-tool identities are missing or incomplete.")
    host = observed["kernel_host_tools"]
    compiler = observed["arm_cross_compiler"]
    if (
        not isinstance(host, dict)
        or host.get("python") != pins["python"]["version"]
        or not all(isinstance(value, str) and value for value in host.values())
        or not isinstance(compiler, str)
        or pins["arm_linux_cross_toolchain"]["gcc_version"] not in compiler
        or observed["dtc"] != f"Version: DTC {pins['device_tree_compiler']['upstream_version']}"
    ):
        raise ValueError("Observed Python, cross-compiler, or DTC identities disagree with the pins.")


def synthetic_config(artifacts):
    regions = []
    reservations = []
    for index, name in enumerate(PACKAGE.ARTIFACTS):
        region_name = f"test-region-{index + 1}"
        # This is an invented index into a test arena; the validator calls this space physical.
        region = {
            "space": "physical", "start": TEST_ORIGIN + index * TEST_REGION_BYTES,
            "alignment": 1, "evidence": "synthetic",
        }
        regions.append({**region, "name": region_name, "kind": "memory", "size": TEST_REGION_BYTES})
        reservations.append({**region, "name": name, "within": region_name, "size": artifacts[name]["size_bytes"]})
    return {
        "schema_version": 1, "profile": "synthetic", "address_bits": 32,
        "regions": regions, "reservations": reservations, "elf_images": [],
    }


def validate_package_layout(directory):
    report = {
        **PACKAGE.PACKAGE_SCOPE, "profile": "synthetic", "valid": False,
        "package_manifest_sha256": None, "artifacts": {}, "layout_summary": None, "errors": [],
    }
    try:
        lock = PACKAGE.read_json(PACKAGE.ROOT / PACKAGE.LOCK)
        raw, manifest = PACKAGE.check_package(directory, lock)
    except (OSError, ValueError, TypeError, KeyError, RecursionError, PACKAGE.PackageError):
        LAYOUT.add_error(
            report["errors"], "invalid_package", "$.artifacts",
            "Expected a canonical M3.5 manifest and three files matching their independent validators.",
        )
        return report

    try:
        check_provenance(manifest, lock)
    except ValueError as error:
        LAYOUT.add_error(report["errors"], "inconsistent_provenance", "$.provenance", str(error))
        return report

    artifacts = manifest["artifacts"]
    layout = LAYOUT.validate_config(synthetic_config(artifacts))
    return {
        **report,
        "valid": layout["valid"],
        "package_manifest_sha256": hashlib.sha256(raw).hexdigest(),
        "artifacts": {
            name: {key: record[key] for key in ("size_bytes", "sha256")}
            for name, record in artifacts.items()
        },
        "layout_summary": layout["summary"],
        "errors": sorted(layout["errors"], key=PACKAGE.canonical_json),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path, help="M3.5 artifacts/ directory")
    args = parser.parse_args(argv)
    report = validate_package_layout(args.artifacts)
    sys.stdout.buffer.write(PACKAGE.canonical_json(report))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
