#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build and compare separate A4Linux validation artifacts from staged inputs."""

import argparse
import filecmp
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
LOCK = "docs/platform/kernel-toolchain-provenance.json"
FRAGMENT = "config/kernel/arm32-generic.fragment"
DTS = "config/device-tree/synthetic-validation.dts"
ARTIFACTS = {
    "vmlinux": "check-arm32-artifact.py",
    "synthetic-validation.dtb": "validate-synthetic-dtb.py",
    "synthetic-validation.cpio": "synthetic-initramfs.py",
}
PROJECT_INPUTS = (
    FRAGMENT, DTS, LOCK,
    "scripts/build-arm32-kernel.py", "scripts/build-synthetic-dtb.py",
    "scripts/verify-build-dependencies.py", "scripts/build-offline-artifact-package.py",
    *(f"scripts/{script}" for script in ARTIFACTS.values()),
)
PACKAGE_SCOPE = {"schema_version": 1, "scope": "validation-only", "deployable": False}


class PackageError(RuntimeError):
    pass


def canonical_json(data):
    return (json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")


def file_identity(path):
    with path.open("rb") as stream:
        return {"size_bytes": path.stat().st_size, "sha256": hashlib.file_digest(stream, "sha256").hexdigest()}


def read_json(path):
    return json.loads(path.read_bytes())


def dependency_pins(lock, signature_sha256):
    archives = {item["id"]: item for item in lock["artifacts"]}
    source = lock["kernel"]
    toolchain = next(item for item in lock["toolchains"] if item["artifact"] == "arm-linux-cross")
    return {
        "linux": {
            "version": source["version"], "tag": source["tag"], "commit": source["commit"],
            "repository": source["git_repository"], "archive": archives[source["archive_artifact"]],
            "signature": {**source["signature"], "sha256": signature_sha256},
        },
        "arm_linux_cross_toolchain": {**toolchain, "archive": archives[toolchain["artifact"]]},
        "device_tree_compiler": lock["device_tree_compiler"],
        "python": {**lock["python_runtime"], "license": "PSF-2.0"},
        "ci_host": lock["ci_host"],
        "ci_actions": lock["github_actions"],
    }


def run_script(script, *arguments):
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / script), *map(str, arguments)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise PackageError(f"{script} failed ({result.returncode}): {detail}")
    return result.stdout


def inspect_artifacts(directory, lock):
    inspected = {}
    for name, script in ARTIFACTS.items():
        path = directory / name
        if path.is_symlink() or not path.is_file():
            raise PackageError(f"Expected a regular artifact file: {path}")
        arguments = ("validate", path) if path.suffix == ".cpio" else (path,)
        report = json.loads(run_script(script, *arguments))
        if report["valid"] is not True:
            raise PackageError(f"{script} rejected {name}.")
        if name == "vmlinux":
            evidence = report["identity"]
            # The linked ELF entry is outside the package provenance schema.
            metadata = {key: evidence[key] for key in (
                "class", "byte_order", "type_name", "machine_name", "abi_flags", "program_headers",
            )}
            license_info = lock["kernel"]["license"]
        elif path.suffix == ".dtb":
            metadata = report["metadata"]
            license_info = {"spdx": "GPL-3.0-or-later", "source": "FreeiBoot README.md license notice"}
        else:
            metadata = {key: report[key] for key in ("format", "scope", "deployable", "entries")}
            license_info = {"contents_spdx": "CC0-1.0", "source": "SPDX notices in both archive entries"}
        inspected[name] = {**file_identity(path), "license": license_info, "validation": metadata}
    return inspected


def build_components(work, inputs, lock, jobs):
    archives = {item["id"]: item for item in lock["artifacts"]}
    kernel = lock["kernel"]
    paths = {
        "--source-archive": inputs / archives[kernel["archive_artifact"]]["filename"],
        "--source-signature": inputs / Path(kernel["signature"]["url"]).name,
        "--source-key": inputs / "linux-signing-key.asc",
        "--toolchain-archive": inputs / archives["arm-linux-cross"]["filename"],
    }
    for path in paths.values():
        if not path.is_file():
            raise PackageError(f"Missing staged input: {path}")

    arguments = [item for pair in paths.items() for item in pair]
    run_script("build-arm32-kernel.py", "--output", work / "kernel", "--jobs", jobs, *arguments)
    run_script("build-synthetic-dtb.py", "--output", work / "dtb")
    initramfs = work / "initramfs"
    initramfs.mkdir()
    stdout = run_script("synthetic-initramfs.py", "build", "--output", initramfs / "synthetic-validation.cpio")
    (initramfs / "build-report.json").write_bytes(canonical_json(json.loads(stdout)))
    return file_identity(paths["--source-signature"])["sha256"]


def stage_package(work, destination, lock, signature_sha256):
    artifacts = destination / "artifacts"
    artifacts.mkdir(parents=True)
    sources = {
        "vmlinux": work / "kernel/build/vmlinux",
        "synthetic-validation.dtb": work / "dtb/synthetic-validation.dtb",
        "synthetic-validation.cpio": work / "initramfs/synthetic-validation.cpio",
    }
    for name, source in sources.items():
        path = artifacts / name
        shutil.copyfile(source, path)
        path.chmod(0o644)
    inspected = inspect_artifacts(artifacts, lock)

    kernel = read_json(work / "kernel/build-report.json")
    dtb = read_json(work / "dtb/build-report.json")
    initramfs = read_json(work / "initramfs/build-report.json")
    for name, report in zip(sources, (kernel, dtb, initramfs), strict=True):
        for field in ("sha256", "size_bytes"):
            if report["artifact"][field] != inspected[name][field]:
                raise PackageError(f"Builder report disagrees with {name} on {field}.")
    archive_metadata = inspected["synthetic-validation.cpio"]["validation"]
    if any(initramfs[key] != value for key, value in archive_metadata.items()):
        raise PackageError("Initramfs builder and independent validator metadata differ.")

    report_files = {
        "kernel": ("build-report.json", "arm32-artifact-identity.json", "effective-config.txt", "elf-inspection.txt", "build.log"),
        "dtb": ("build-report.json",),
        "initramfs": ("build-report.json",),
    }
    for component, names in report_files.items():
        report_dir = destination / "reports" / component
        report_dir.mkdir(parents=True)
        for name in names:
            shutil.copyfile(work / component / name, report_dir / name)

    manifest = {
        **PACKAGE_SCOPE,
        "artifacts": inspected,
        "project_input_sha256": {name: file_identity(ROOT / name)["sha256"] for name in PROJECT_INPUTS},
        "configuration": kernel["configuration"],
        "dependency_pins": dependency_pins(lock, signature_sha256),
        "observed_build_tools": {
            "kernel_host_tools": kernel["host_tools"],
            "arm_cross_compiler": kernel["toolchain"]["gcc_version"],
            "dtc": dtb["compiler"]["version_output"],
        },
    }
    (artifacts / "provenance.json").write_bytes(canonical_json(manifest))
    return manifest


def build_package(output, inputs, lock, jobs):
    output = output.expanduser().resolve()
    if output.is_relative_to(ROOT) or output.exists():
        raise PackageError("Output must be a new directory outside the checkout.")
    expected = lock["python_runtime"]["version"]
    if platform.python_implementation() != "CPython" or platform.python_version() != expected:
        raise PackageError(f"Building requires the pinned CPython {expected} runtime.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="a4linux-m35-", dir=output.parent) as temporary:
        work = Path(temporary)
        signature = build_components(work, inputs.expanduser().resolve(), lock, jobs)
        staged = work / "result"
        manifest = stage_package(work, staged, lock, signature)
        output.mkdir()
        (staged / "reports").rename(output / "reports")
        (staged / "artifacts").rename(output / "artifacts")
    return manifest


def check_package(directory, lock):
    if {path.name for path in directory.iterdir()} != {*ARTIFACTS, "provenance.json"}:
        raise PackageError(f"Expected exactly three artifacts and provenance.json in {directory}.")
    manifest_path = directory / "provenance.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise PackageError(f"Expected a regular provenance.json file in {directory}.")
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw)
    if (
        not isinstance(manifest, dict)
        or raw != canonical_json(manifest)
        or type(manifest.get("schema_version")) is not int
        or manifest.get("schema_version") != 1
        or manifest.get("scope") != "validation-only"
        or manifest.get("deployable") is not False
    ):
        raise PackageError(f"Invalid canonical validation-only manifest in {directory}.")
    if canonical_json(manifest["artifacts"]) != canonical_json(inspect_artifacts(directory, lock)):
        raise PackageError(f"Artifact bytes or validation metadata disagree with the manifest in {directory}.")
    return raw, manifest


def compare_packages(first, second, lock):
    if first.samefile(second):
        raise PackageError("Comparison requires two different replica directories.")
    first_bytes, manifest = check_package(first, lock)
    second_bytes, _ = check_package(second, lock)
    for name in ARTIFACTS:
        if not filecmp.cmp(first / name, second / name, shallow=False):
            raise PackageError(f"Replica artifact bytes differ: {name}.")
    if first_bytes != second_bytes:
        raise PackageError("Replica provenance manifests differ.")
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="build all three artifacts using locally staged inputs")
    build.add_argument("--inputs", type=Path, required=True)
    build.add_argument("--output", type=Path, required=True)
    build.add_argument("--jobs", type=int, default=2)
    compare = commands.add_parser("compare", help="verify and byte-compare two artifacts/ directories")
    compare.add_argument("replicas", type=Path, nargs=2)
    args = parser.parse_args(argv)
    if args.command == "build" and args.jobs < 1:
        parser.error("--jobs must be positive")
    try:
        lock = read_json(ROOT / LOCK)
        if args.command == "build":
            manifest = build_package(args.output, args.inputs, lock, args.jobs)
        else:
            manifest = compare_packages(*args.replicas, lock)
        print(canonical_json(manifest).decode("utf-8"), end="")
        return 0
    except (OSError, ValueError, KeyError, TypeError, PackageError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
