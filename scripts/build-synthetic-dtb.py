#!/usr/bin/env python3
"""Compile the M3.3 validation-only synthetic DTB without board data."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "docs/platform/kernel-toolchain-provenance.json"
DEPENDENCY_VERIFIER = ROOT / "scripts/verify-build-dependencies.py"
VALIDATOR = ROOT / "scripts/validate-synthetic-dtb.py"
DTS_SOURCE = ROOT / "config/device-tree/synthetic-validation.dts"
CHUNK_SIZE = 1024 * 1024


class BuildError(RuntimeError):
    pass


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_capture(command, env=None, reject_stderr=False):
    try:
        result = subprocess.run(
            command,
            check=False,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
        )
    except OSError as error:
        raise BuildError(f"Unable to run {command[0]}: {error}") from error
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise BuildError(f"Command failed ({result.returncode}): {' '.join(command)}\n{detail}")
    if reject_stderr and result.stderr.strip():
        raise BuildError(f"Command emitted diagnostics: {' '.join(command)}\n{result.stderr.strip()}")
    return result.stdout.strip()


def output_path_is_safe(path):
    return path != ROOT and not path.is_relative_to(ROOT)


def read_compiler_pin():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return manifest["device_tree_compiler"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="new output directory outside this repository")
    parser.add_argument("--dtc", type=Path, help="use an explicitly selected dtc executable")
    args = parser.parse_args(argv)

    output = args.output.expanduser().resolve()
    if not output_path_is_safe(output):
        print("ERROR: output must be outside the repository.", file=sys.stderr)
        return 2
    if output.exists():
        print(f"ERROR: output path already exists; refusing to overwrite: {output}", file=sys.stderr)
        return 2

    try:
        subprocess.run(
            [sys.executable, str(DEPENDENCY_VERIFIER)],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        pin = read_compiler_pin()
        compiler = args.dtc.expanduser().resolve() if args.dtc else Path(shutil.which("dtc") or "")
        if not compiler.is_file():
            raise BuildError("Pinned Device Tree Compiler is missing; install the manifest's exact package set.")
        compiler_version = run_capture([str(compiler), "--version"])
        match = re.fullmatch(r"Version: DTC ([0-9]+\.[0-9]+\.[0-9]+)", compiler_version)
        if match is None or match.group(1) != pin["upstream_version"]:
            raise BuildError(
                f"dtc version mismatch: expected {pin['upstream_version']}, got {compiler_version!r}."
            )

        output.mkdir(parents=True)
        dtb_path = output / "synthetic-validation.dtb"
        env = os.environ.copy()
        env.update({"LC_ALL": "C", "LANG": "C", "TZ": "UTC", "SOURCE_DATE_EPOCH": "1796515200"})
        run_capture(
            [
                str(compiler),
                "-I",
                "dts",
                "-O",
                "dtb",
                "-V",
                str(pin["fdt_version"]),
                "-s",
                "-o",
                str(dtb_path),
                str(DTS_SOURCE),
            ],
            env,
            reject_stderr=True,
        )
        validation_stdout = run_capture([sys.executable, str(VALIDATOR), str(dtb_path)])
        validation = json.loads(validation_stdout)
        if not validation["valid"]:
            raise BuildError(f"Compiled DTB failed validation: {validation['errors']}")

        report = {
            "schema_version": 1,
            "scope": "synthetic validation-only DTB; not a board configuration or deployable payload",
            "source": {
                "path": "config/device-tree/synthetic-validation.dts",
                "sha256": sha256_file(DTS_SOURCE),
            },
            "compiler": {
                "package": pin["package"],
                "package_version": pin["package_version"],
                "upstream_version": pin["upstream_version"],
                "version_output": compiler_version,
                "packages": [
                    {
                        "name": item["name"],
                        "version": item["version"],
                        "sha256": item["sha256"],
                    }
                    for item in pin["packages"]
                ],
            },
            "artifact": validation["artifact"],
            "validation": validation["metadata"],
        }
        report["artifact"]["path"] = "synthetic-validation.dtb"
        report_path = output / "build-report.json"
        report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    except (BuildError, OSError, KeyError, json.JSONDecodeError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
