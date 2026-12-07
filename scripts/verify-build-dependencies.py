#!/usr/bin/env python3
"""Validate the pinned build-dependency manifest and optional local artifacts."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "docs/platform/kernel-toolchain-provenance.json"
DEFAULT_WORKFLOW = ROOT / ".github/workflows/atv2g-reproducible.yml"
DEFAULT_REQUIREMENTS = ROOT / "requirements/build-tools.txt"
REPORT_VERSION = 1
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
GIT_COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")
FINGERPRINT_PATTERN = re.compile(r"^[0-9A-Fa-f]{40}$")


class DuplicateKeyError(ValueError):
    pass


def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKeyError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_nonstandard_constant(value):
    raise ValueError(f"Non-standard JSON constant: {value}")


def add_error(errors, code, message):
    errors.append({"code": code, "message": message})


def load_manifest(path):
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    return json.loads(
        text,
        object_pairs_hook=reject_duplicate_keys,
        parse_constant=reject_nonstandard_constant,
    )


def validate_manifest(manifest, workflow_text, requirements_text):
    errors = []
    if not isinstance(manifest, dict):
        return [{"code": "invalid_manifest", "message": "Manifest root must be a JSON object."}]
    if type(manifest.get("schema_version")) is not int or manifest["schema_version"] != REPORT_VERSION:
        add_error(errors, "unsupported_schema", "Manifest schema_version must be 1.")

    artifacts = manifest.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        add_error(errors, "invalid_artifacts", "Manifest must contain a non-empty artifacts array.")
        artifacts = []

    artifact_by_id = {}
    for index, artifact in enumerate(artifacts):
        location = f"artifacts[{index}]"
        if not isinstance(artifact, dict):
            add_error(errors, "invalid_artifact", f"{location} must be an object.")
            continue
        artifact_id = artifact.get("id")
        if not isinstance(artifact_id, str) or not artifact_id:
            add_error(errors, "invalid_artifact_id", f"{location}.id must be a non-empty string.")
            continue
        if artifact_id in artifact_by_id:
            add_error(errors, "duplicate_artifact_id", f"Duplicate artifact id: {artifact_id}.")
            continue
        artifact_by_id[artifact_id] = artifact
        if not isinstance(artifact.get("filename"), str) or not artifact["filename"]:
            add_error(errors, "invalid_artifact_filename", f"{artifact_id} requires a filename.")
        artifact_url = artifact.get("url")
        parsed_url = urlparse(artifact_url) if isinstance(artifact_url, str) else None
        if parsed_url is None or parsed_url.scheme != "https" or not parsed_url.netloc:
            add_error(errors, "invalid_artifact_url", f"{artifact_id} must use an HTTPS URL.")
        if not isinstance(artifact.get("sha256"), str) or not SHA256_PATTERN.fullmatch(
            artifact["sha256"]
        ):
            add_error(errors, "invalid_sha256", f"{artifact_id} requires a lowercase SHA-256 digest.")
        if not isinstance(artifact.get("sha256_source"), str) or not artifact["sha256_source"]:
            add_error(errors, "missing_hash_provenance", f"{artifact_id} requires hash provenance.")

    kernel = manifest.get("kernel")
    if not isinstance(kernel, dict):
        add_error(errors, "invalid_kernel", "Manifest must contain a kernel object.")
    else:
        archive_artifact = kernel.get("archive_artifact")
        if not isinstance(archive_artifact, str) or archive_artifact not in artifact_by_id:
            add_error(errors, "missing_kernel_archive", "Kernel archive_artifact must name a locked artifact.")
        if not GIT_COMMIT_PATTERN.fullmatch(str(kernel.get("commit", ""))):
            add_error(errors, "invalid_kernel_commit", "Kernel commit must be a full 40-character object ID.")
        if not GIT_COMMIT_PATTERN.fullmatch(str(kernel.get("tag_object", ""))):
            add_error(errors, "invalid_kernel_tag_object", "Kernel tag_object must be a full 40-character object ID.")
        signature = kernel.get("signature")
        if not isinstance(signature, dict) or not FINGERPRINT_PATTERN.fullmatch(
            str(signature.get("primary_key_fingerprint", ""))
        ):
            add_error(errors, "invalid_kernel_signature", "Kernel signature must identify a full primary-key fingerprint.")

    toolchains = manifest.get("toolchains")
    if not isinstance(toolchains, list) or not toolchains:
        add_error(errors, "invalid_toolchains", "Manifest must contain a non-empty toolchains array.")
        toolchains = []
    for index, toolchain in enumerate(toolchains):
        if not isinstance(toolchain, dict):
            add_error(errors, "invalid_toolchain", f"toolchains[{index}] must be an object.")
            continue
        artifact_id = toolchain.get("artifact")
        if not isinstance(artifact_id, str) or artifact_id not in artifact_by_id:
            add_error(errors, "missing_toolchain_archive", f"toolchains[{index}] names an unlocked artifact.")
        if not GIT_COMMIT_PATTERN.fullmatch(str(toolchain.get("release_metadata_commit", ""))):
            add_error(errors, "invalid_toolchain_commit", f"toolchains[{index}] must pin its release metadata commit.")
        if not isinstance(toolchain.get("target"), str) or not toolchain["target"]:
            add_error(errors, "missing_toolchain_target", f"toolchains[{index}] requires an explicit target triplet.")
        expected_prefix = f"{toolchain.get('target', '')}-"
        if toolchain.get("compiler_prefix") != expected_prefix:
            add_error(errors, "invalid_toolchain_prefix", f"toolchains[{index}] compiler prefix must match its target.")

    actions = manifest.get("github_actions")
    if not isinstance(actions, list) or not actions:
        add_error(errors, "invalid_actions", "Manifest must contain a non-empty github_actions array.")
        actions = []
    expected_action_refs = set()
    for index, action in enumerate(actions):
        if not isinstance(action, dict):
            add_error(errors, "invalid_action", f"github_actions[{index}] must be an object.")
            continue
        uses = action.get("uses", "")
        if not isinstance(uses, str) or not re.fullmatch(r"[^@\s]+@[0-9a-f]{40}", uses):
            add_error(errors, "unpinned_action", f"github_actions[{index}] must pin a full commit SHA.")
        else:
            expected_action_refs.add(uses)
    workflow_action_refs = set(
        re.findall(r"^\s*(?:-\s*)?uses:\s*([^\s#]+)", workflow_text, flags=re.MULTILINE)
    )
    if workflow_action_refs != expected_action_refs:
        add_error(errors, "workflow_action_drift", "Workflow action references do not match the manifest's full-SHA pins.")

    python_tool = manifest.get("python_build_tool")
    if not isinstance(python_tool, dict):
        add_error(errors, "invalid_python_build_tool", "Manifest must contain a python_build_tool object.")
    else:
        python_artifact = python_tool.get("artifact")
        wheel = artifact_by_id.get(python_artifact) if isinstance(python_artifact, str) else None
        if wheel is None:
            add_error(errors, "missing_python_tool_artifact", "python_build_tool must name a locked wheel artifact.")
        else:
            if not isinstance(python_tool.get("version"), str) or not python_tool["version"]:
                add_error(errors, "missing_python_tool_version", "python_build_tool requires an exact version.")
            requirement = f"{python_tool.get('distribution')}=={python_tool.get('version')}"
            if requirement not in requirements_text:
                add_error(errors, "requirements_drift", f"Requirements lock is missing {requirement}.")
            expected_hash = f"--hash=sha256:{wheel.get('sha256', '')}"
            if expected_hash not in requirements_text:
                add_error(errors, "requirements_hash_drift", "Requirements lock does not contain the manifest wheel digest.")
    if "requirements/build-tools.txt" not in workflow_text:
        add_error(errors, "workflow_requirements_drift", "Workflow must install from the hash-locked build-tools file.")

    python_runtime = manifest.get("python_runtime")
    if not isinstance(python_runtime, dict):
        add_error(errors, "invalid_python_runtime", "Manifest must contain a python_runtime object.")
    else:
        python_action = python_runtime.get("provisioner")
        if not isinstance(python_action, str) or python_action not in expected_action_refs:
            add_error(errors, "python_action_drift", "Python runtime provisioner must be one of the pinned Actions.")
        python_version = python_runtime.get("version")
        if not isinstance(python_version, str) or f'python-version: "{python_version}"' not in workflow_text:
            add_error(errors, "python_version_drift", "Workflow Python version does not match the manifest.")

    ci_host = manifest.get("ci_host")
    package_groups = {}
    if not isinstance(ci_host, dict):
        add_error(errors, "invalid_ci_host", "Manifest must contain a ci_host object.")
    else:
        runner_label = ci_host.get("runner_label")
        if not isinstance(runner_label, str) or f"runs-on: {runner_label}" not in workflow_text:
            add_error(errors, "runner_drift", "Workflow runner label does not match the manifest.")
        snapshot_uri = ci_host.get("apt_snapshot_uri")
        if not isinstance(snapshot_uri, str) or snapshot_uri not in workflow_text:
            add_error(errors, "apt_snapshot_drift", "Workflow must use the exact dated Ubuntu snapshot URI.")
        snapshot_timestamp = ci_host.get("apt_snapshot_timestamp")
        if (
            not isinstance(snapshot_timestamp, str)
            or not isinstance(snapshot_uri, str)
            or snapshot_timestamp not in snapshot_uri
        ):
            add_error(errors, "missing_apt_snapshot", "CI host must pin an APT snapshot timestamp.")
        apt_fingerprint = ci_host.get("apt_archive_key_fingerprint", "")
        if not FINGERPRINT_PATTERN.fullmatch(str(apt_fingerprint)):
            add_error(errors, "invalid_apt_key_fingerprint", "CI host must record the Ubuntu archive signing-key fingerprint.")
        elif (
            apt_fingerprint not in workflow_text
            or "gpg --batch --show-keys --with-colons --fingerprint" not in workflow_text
        ):
            add_error(errors, "apt_keyring_drift", "Workflow must check the pinned Ubuntu archive signing-key fingerprint.")
        if "Check-Valid-Until" not in workflow_text or "apt-get -c" not in workflow_text:
            add_error(errors, "apt_snapshot_configuration", "Workflow must configure and use the pinned APT source list.")
        apt_suites = ci_host.get("apt_suites")
        if not isinstance(apt_suites, list) or not apt_suites:
            add_error(errors, "invalid_apt_suites", "ci_host.apt_suites must be a non-empty array.")
        else:
            for suite in apt_suites:
                if not isinstance(suite, str) or f" {suite} " not in workflow_text:
                    add_error(errors, "apt_suite_drift", f"Workflow is missing pinned Ubuntu suite {suite}.")
        manifest_package_groups = ci_host.get("installed_package_groups", {})
        if not isinstance(manifest_package_groups, dict):
            add_error(errors, "invalid_apt_packages", "installed_package_groups must be an object.")
        else:
            package_groups = manifest_package_groups
            for packages in package_groups.values():
                if not isinstance(packages, list):
                    add_error(errors, "invalid_apt_packages", "Each installed package group must be an array.")
                    continue
                for package in packages:
                    if not isinstance(package, str) or package not in workflow_text:
                        add_error(errors, "apt_package_drift", f"Workflow is missing pinned package {package}.")
        bare_metal = next(
            (item for item in toolchains if isinstance(item, dict) and item.get("artifact") == "arm-none-eabi"),
            None,
        )
        if bare_metal is None or bare_metal.get("release") not in workflow_text:
            add_error(errors, "toolchain_release_drift", "Workflow release does not match the bare-metal toolchain pin.")
        if (
            "packages/generic/gnu-toolchain/$ARM_RELEASE/$name.tar.xz" not in workflow_text
            or 'python3 scripts/verify-build-dependencies.py --artifact "arm-none-eabi=$archive"' not in workflow_text
        ):
            add_error(errors, "toolchain_workflow_drift", "Workflow must download and hash-check the pinned bare-metal toolchain.")

    dtc = manifest.get("device_tree_compiler")
    if not isinstance(dtc, dict):
        add_error(errors, "invalid_dtc_pin", "Manifest must contain a device_tree_compiler pin.")
    else:
        dtc_version = dtc.get("upstream_version")
        fdt_version = dtc.get("fdt_version")
        dtc_package = dtc.get("package")
        dtc_package_version = dtc.get("package_version")
        if not isinstance(dtc_version, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", dtc_version):
            add_error(errors, "invalid_dtc_version", "Device Tree Compiler upstream version must be exact.")
        if type(fdt_version) is not int or fdt_version != 17:
            add_error(errors, "invalid_fdt_version", "Synthetic DTB output must pin FDT version 17.")
        if not isinstance(dtc_package, str) or not dtc_package:
            add_error(errors, "invalid_dtc_package", "Device Tree Compiler package name is required.")
        if not isinstance(dtc_package_version, str) or not dtc_package_version:
            add_error(errors, "invalid_dtc_package_version", "Device Tree Compiler package version is required.")
        package_records = dtc.get("packages")
        if not isinstance(package_records, list) or not package_records:
            add_error(errors, "invalid_dtc_packages", "Device Tree compiler runtime packages must be pinned.")
            package_records = []
        seen_package_names = set()
        package_by_name = {}
        for index, package in enumerate(package_records):
            if not isinstance(package, dict):
                add_error(errors, "invalid_dtc_package_record", f"device_tree_compiler.packages[{index}] must be an object.")
                continue
            name = package.get("name")
            version = package.get("version")
            if not isinstance(name, str) or not name or not isinstance(version, str) or not version:
                add_error(errors, "invalid_dtc_package_record", f"device_tree_compiler.packages[{index}] requires name and version.")
                continue
            if name in seen_package_names:
                add_error(errors, "duplicate_dtc_package", f"Duplicate Device Tree compiler package: {name}.")
            seen_package_names.add(name)
            package_by_name[name] = package
            if not isinstance(package.get("sha256"), str) or not SHA256_PATTERN.fullmatch(package["sha256"]):
                add_error(errors, "invalid_dtc_package_hash", f"{name} requires a lowercase SHA-256 digest.")
            if not isinstance(package.get("sha256_source"), str) or not package["sha256_source"]:
                add_error(errors, "missing_dtc_package_hash_provenance", f"{name} requires hash provenance.")
            artifact_id = package.get("artifact")
            locked_artifact = artifact_by_id.get(artifact_id) if isinstance(artifact_id, str) else None
            if locked_artifact is None:
                add_error(errors, "missing_dtc_package_artifact", f"{name} must name a locked package artifact.")
            elif locked_artifact.get("sha256") != package.get("sha256"):
                add_error(errors, "dtc_package_artifact_drift", f"{name} package digest differs from its artifact lock.")
            package_pin = f"{name}={version}"
            kernel_packages = package_groups.get("kernel-build", [])
            if package_pin not in kernel_packages or package_pin not in workflow_text:
                add_error(errors, "dtc_package_workflow_drift", f"Workflow must install pinned package {package_pin}.")
        if seen_package_names != {"device-tree-compiler", "libfdt1", "libyaml-0-2"}:
            add_error(
                errors,
                "incomplete_dtc_packages",
                "The DTC, libfdt, and libyaml runtime packages must all be pinned.",
            )
        if isinstance(dtc_package, str) and isinstance(dtc_package_version, str):
            main_package = package_by_name.get(dtc_package)
            if main_package is None or main_package.get("version") != dtc_package_version:
                add_error(errors, "dtc_package_pin_mismatch", "Device Tree Compiler package and package list versions differ.")
        snapshot_uri = dtc.get("snapshot_uri")
        if (
            not isinstance(snapshot_uri, str)
            or not isinstance(ci_host, dict)
            or snapshot_uri != ci_host.get("apt_snapshot_uri")
        ):
            add_error(errors, "dtc_snapshot_drift", "Device Tree Compiler must use the pinned CI package snapshot.")
        license_text = dtc.get("license")
        if not isinstance(license_text, str) or not license_text:
            add_error(errors, "missing_dtc_license", "Device Tree compiler package licenses must be documented.")

    return errors


def digest_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_artifact(artifact_by_id, artifact_id, path):
    artifact = artifact_by_id.get(artifact_id)
    if artifact is None:
        return {"artifact": artifact_id, "valid": False, "error": "unknown_artifact"}
    expected = artifact.get("sha256")
    if not isinstance(expected, str) or not SHA256_PATTERN.fullmatch(expected):
        return {
            "artifact": artifact_id,
            "valid": False,
            "error": "invalid_artifact_digest",
            "message": f"Artifact {artifact_id} has no valid SHA-256 lock.",
        }
    try:
        actual = digest_file(path)
    except OSError as error:
        return {"artifact": artifact_id, "valid": False, "error": "artifact_input_error", "message": str(error)}
    return {
        "artifact": artifact_id,
        "path": str(path),
        "expected_sha256": expected,
        "actual_sha256": actual,
        "valid": actual == expected,
        "error": None if actual == expected else "sha256_mismatch",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--workflow", type=Path, default=DEFAULT_WORKFLOW)
    parser.add_argument("--requirements", type=Path, default=DEFAULT_REQUIREMENTS)
    parser.add_argument(
        "--artifact",
        action="append",
        default=[],
        metavar="ID=PATH",
        help="Verify a local file against a locked artifact; may be repeated.",
    )
    args = parser.parse_args(argv)

    report = {"schema_version": REPORT_VERSION, "valid": False, "errors": [], "artifacts": []}
    try:
        manifest = load_manifest(args.manifest)
        workflow_text = args.workflow.read_text(encoding="utf-8")
        requirements_text = args.requirements.read_text(encoding="utf-8")
    except DuplicateKeyError as error:
        add_error(report["errors"], "duplicate_json_key", str(error))
        print(json.dumps(report, indent=2, sort_keys=True))
        return 2
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
        add_error(report["errors"], "manifest_input_error", str(error))
        print(json.dumps(report, indent=2, sort_keys=True))
        return 2

    report["errors"].extend(validate_manifest(manifest, workflow_text, requirements_text))
    manifest_artifacts = manifest.get("artifacts", []) if isinstance(manifest, dict) else []
    if not isinstance(manifest_artifacts, list):
        manifest_artifacts = []
    artifact_by_id = {
        item["id"]: item
        for item in manifest_artifacts
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    }
    seen_artifacts = set()
    for value in args.artifact:
        artifact_id, separator, raw_path = value.partition("=")
        if not separator or not artifact_id or not raw_path:
            add_error(report["errors"], "invalid_artifact_argument", "Artifact arguments must use ID=PATH.")
            continue
        if artifact_id in seen_artifacts:
            add_error(report["errors"], "duplicate_artifact_argument", f"Artifact supplied more than once: {artifact_id}.")
            continue
        seen_artifacts.add(artifact_id)
        result = verify_artifact(artifact_by_id, artifact_id, Path(raw_path))
        report["artifacts"].append(result)
        if not result["valid"]:
            add_error(
                report["errors"],
                result["error"],
                result.get("message", f"Artifact {artifact_id} does not match its locked SHA-256."),
            )

    report["valid"] = not report["errors"]
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
