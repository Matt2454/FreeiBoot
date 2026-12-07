#!/usr/bin/env python3
"""Build a verified, generic ARM32 Linux vmlinux for offline inspection only."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "docs/platform/kernel-toolchain-provenance.json"
CONFIG_FRAGMENT = ROOT / "config/kernel/arm32-generic.fragment"
DEPENDENCY_VERIFIER = ROOT / "scripts/verify-build-dependencies.py"
ARTIFACT_CHECKER = ROOT / "scripts/check-arm32-artifact.py"
SOURCE_KEY_FILE = "linux-signing-key.asc"
BUILD_EPOCH = 1796515200
BUILD_TIMESTAMP = "2026-12-06 00:00:00 +0000"
BUILD_USER = "freeiboot-builder"
BUILD_HOST = "generic-arm32"
BUILD_VERSION = "1"
RUSTC_DISABLED = "/usr/bin/false"
CHUNK_SIZE = 1024 * 1024
PLATFORM_CONFIG_RE = re.compile(r"^config\s+(ARCH_[A-Z0-9_]+|MACH_[A-Z0-9_]+)\s*$")


class BuildError(RuntimeError):
    """Raised when a pinned input or build step fails validation."""


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run_capture(command, env=None):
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
    return result.stdout.strip()


def run_logged(command, env, log_path):
    with log_path.open("a", encoding="utf-8") as log:
        log.write(f"$ {' '.join(command)}\n")
        log.flush()
        result = subprocess.run(
            command,
            check=False,
            text=True,
            stdout=log,
            stderr=subprocess.STDOUT,
            env=env,
        )
    if result.returncode:
        tail = log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-80:]
        raise BuildError(
            f"Command failed ({result.returncode}): {' '.join(command)}\n"
            + "\n".join(tail)
        )


def verify_manifest_and_artifact(artifact_id, path):
    run_capture(
        [
            sys.executable,
            str(DEPENDENCY_VERIFIER),
            "--artifact",
            f"{artifact_id}={path}",
        ]
    )


def download_file(url, destination):
    temporary = destination.with_name(destination.name + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "A4Linux-M3.2-build/1"})
    last_error = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=90) as response, temporary.open("wb") as target:
                shutil.copyfileobj(response, target, CHUNK_SIZE)
            temporary.replace(destination)
            return
        except (OSError, urllib.error.URLError) as error:
            last_error = error
            temporary.unlink(missing_ok=True)
            if attempt == 2:
                break
            time.sleep(attempt + 1)
    raise BuildError(f"Download failed for {url}: {last_error}")


def ensure_input(supplied_path, artifact, download_dir):
    if supplied_path is not None:
        path = supplied_path.expanduser().resolve()
        if not path.is_file():
            raise BuildError(f"Input archive does not exist: {path}")
        return path
    path = download_dir / artifact["filename"]
    if not path.exists():
        print(f"Downloading {artifact['filename']} from the pinned HTTPS source...", flush=True)
        download_file(artifact["url"], path)
    return path.resolve()


def primary_fingerprint(env, signer, expected, key_path):
    if key_path is None:
        run_capture(["gpg", "--batch", "--locate-keys", signer], env)
        selector = signer
    else:
        run_capture(["gpg", "--batch", "--import", str(key_path)], env)
        selector = expected
    listing = run_capture(
        ["gpg", "--batch", "--with-colons", "--fingerprint", selector],
        env,
    )
    for line in listing.splitlines():
        fields = line.split(":")
        if fields[0] == "fpr" and len(fields) > 9:
            return fields[9].upper()
    raise BuildError(f"No primary OpenPGP fingerprint was found for {signer}.")


def verify_kernel_signature(archive, signature, signature_info, gnupg_home, key_path=None):
    expected = signature_info["primary_key_fingerprint"].upper()
    signer = signature_info["signer"].split("<", 1)[-1].rstrip(" >")
    env = os.environ.copy()
    env["GNUPGHOME"] = str(gnupg_home)
    actual = primary_fingerprint(env, signer, expected, key_path)
    if actual != expected:
        raise BuildError(
            f"Kernel signing-key fingerprint mismatch: expected {expected}, got {actual}."
        )

    try:
        decompressor = subprocess.Popen(
            ["xz", "--decompress", "--stdout", str(archive)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        verifier = subprocess.Popen(
            ["gpg", "--batch", "--no-auto-key-retrieve", "--status-fd=1", "--verify", str(signature), "-"],
            stdin=decompressor.stdout,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            text=True,
        )
    except OSError as error:
        raise BuildError(f"Unable to start kernel signature verification: {error}") from error

    if decompressor.stdout is not None:
        decompressor.stdout.close()
    gpg_status, gpg_error = verifier.communicate()
    xz_error = decompressor.stderr.read().decode("utf-8", errors="replace") if decompressor.stderr else ""
    xz_status = decompressor.wait()
    valid_signatures = [
        line.split()
        for line in gpg_status.splitlines()
        if line.startswith("[GNUPG:] VALIDSIG ")
    ]
    if verifier.returncode or xz_status:
        detail = gpg_error.strip() or xz_error.strip() or gpg_status.strip()
        raise BuildError(f"Linux source signature verification failed: {detail}")
    if not any(expected in fields[2:] for fields in valid_signatures):
        raise BuildError(
            f"Linux archive did not verify with the pinned primary key {expected}."
        )


def export_source_key(gnupg_home, fingerprint, destination):
    env = {**os.environ, "GNUPGHOME": str(gnupg_home)}
    key = run_capture(["gpg", "--batch", "--armor", "--export", fingerprint], env)
    if not key.startswith("-----BEGIN PGP PUBLIC KEY BLOCK-----\n"):
        raise BuildError("Could not export the verified Linux release public key.")
    destination.write_text(key + "\n", encoding="ascii", newline="\n")


def extract_archive(archive, destination):
    destination.mkdir(parents=True, exist_ok=False)
    run_capture(
        [
            "tar",
            "--extract",
            "--xz",
            "--file",
            str(archive),
            "--directory",
            str(destination),
            "--no-same-owner",
            "--no-same-permissions",
        ]
    )


def extract_platform_symbols(source_root):
    arm_root = source_root / "arch/arm"
    candidates = [arm_root / "Kconfig.platforms"]
    candidates.extend(arm_root.glob("mach-*/Kconfig"))
    candidates.extend(arm_root.glob("plat-*/Kconfig"))
    symbols = set()
    for path in candidates:
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            match = PLATFORM_CONFIG_RE.match(line)
            if match:
                symbols.add(match.group(1))
    return symbols


def validate_kernel_config(config_text, platform_symbols):
    enabled = {
        match.group(1): match.group(2)
        for match in re.finditer(r"^CONFIG_([A-Z0-9_]+)=(.*)$", config_text, re.MULTILINE)
    }
    required = {
        "ARM": "y",
        "MMU": "y",
        "ARCH_MULTIPLATFORM": "y",
        "ARCH_MULTI_V7": "y",
        "CPU_V7": "y",
        "AEABI": "y",
        "VMSPLIT_3G": "y",
        "LOCALVERSION": '"-m3.2-generic"',
    }
    errors = [
        f"CONFIG_{name} must be {value}."
        for name, value in required.items()
        if enabled.get(name) != value
    ]
    generic_platform_symbols = {"ARCH_MULTIPLATFORM", "ARCH_MULTI_CPU_AUTO"}
    for symbol in platform_symbols:
        if symbol.startswith("ARCH_MULTI_"):
            generic_platform_symbols.add(symbol)
            continue
        if symbol not in generic_platform_symbols and enabled.get(symbol) == "y":
            errors.append(f"Platform-specific CONFIG_{symbol}=y is not allowed.")
    if enabled.get("ARCH_VIRT") == "y":
        errors.append("CONFIG_ARCH_VIRT=y selects a platform and is not allowed.")
    if any(name.startswith("MACH_") and value == "y" for name, value in enabled.items()):
        errors.append("A CONFIG_MACH_* platform is enabled.")
    if errors:
        raise BuildError("Invalid generic ARM32 configuration:\n- " + "\n- ".join(errors))


def output_path_is_safe(path):
    resolved = path.expanduser().resolve()
    return resolved != ROOT and not resolved.is_relative_to(ROOT)


def positive_integer(value):
    try:
        parsed = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be a positive integer") from error
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return parsed


def build_environment(toolchain_bin):
    env = os.environ.copy()
    for name in (
        "AR",
        "AS",
        "CC",
        "CFLAGS",
        "CPPFLAGS",
        "HOSTCC",
        "HOSTCFLAGS",
        "HOSTCXX",
        "HOSTLD",
        "HOSTLDFLAGS",
        "KCFLAGS",
        "KCONFIG_ALLCONFIG",
        "KCONFIG_CONFIG",
        "KCPPFLAGS",
        "KBUILD_BUILD_ID",
        "KBUILD_BUILD_SALT",
        "RUSTC",
        "LD",
        "LDFLAGS",
        "LLVM",
        "LLVM_IAS",
        "LOCALVERSION",
        "MAKEFLAGS",
        "MFLAGS",
        "NM",
        "OBJCOPY",
        "OBJDUMP",
        "STRIP",
    ):
        env.pop(name, None)
    env.update(
        {
            "ARCH": "arm",
            "CROSS_COMPILE": "arm-none-linux-gnueabihf-",
            "CC": "arm-none-linux-gnueabihf-gcc",
            "LD": "arm-none-linux-gnueabihf-ld",
            "AR": "arm-none-linux-gnueabihf-ar",
            "AS": "arm-none-linux-gnueabihf-as",
            "NM": "arm-none-linux-gnueabihf-nm",
            "OBJCOPY": "arm-none-linux-gnueabihf-objcopy",
            "OBJDUMP": "arm-none-linux-gnueabihf-objdump",
            "STRIP": "arm-none-linux-gnueabihf-strip",
            "HOSTCC": "gcc",
            "HOSTCXX": "g++",
            "HOSTLD": "ld",
            "RUSTC": RUSTC_DISABLED,
            "SOURCE_DATE_EPOCH": str(BUILD_EPOCH),
            "KBUILD_BUILD_TIMESTAMP": BUILD_TIMESTAMP,
            "KBUILD_BUILD_USER": BUILD_USER,
            "KBUILD_BUILD_HOST": BUILD_HOST,
            "KBUILD_BUILD_VERSION": BUILD_VERSION,
            "TZ": "UTC",
            "LC_ALL": "C",
            "LANG": "C",
            "PATH": f"{toolchain_bin}{os.pathsep}{env.get('PATH', '')}",
        }
    )
    return env


def make_command(source_root, build_dir, *arguments):
    return [
        "make",
        "--no-print-directory",
        "-C",
        str(source_root),
        f"O={build_dir}",
        "ARCH=arm",
        f"RUSTC={RUSTC_DISABLED}",
        *arguments,
    ]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="new output directory outside this repository")
    parser.add_argument("--source-archive", type=Path, help="use a previously downloaded kernel archive")
    parser.add_argument("--source-signature", type=Path, help="use a previously downloaded kernel signature")
    parser.add_argument("--source-key", type=Path, help="use a local release public key without WKD lookup")
    parser.add_argument("--toolchain-archive", type=Path, help="use a previously downloaded Arm toolchain archive")
    parser.add_argument("--prepare-inputs", action="store_true", help="fetch and verify inputs without building")
    parser.add_argument("--jobs", type=positive_integer, default=2, help="parallel make jobs (default: 2)")
    args = parser.parse_args(argv)
    if args.prepare_inputs and any((args.source_archive, args.source_signature, args.source_key, args.toolchain_archive)):
        parser.error("--prepare-inputs fetches a complete input set and cannot accept input paths")

    output = args.output.expanduser().resolve()
    if not output_path_is_safe(output):
        print("ERROR: output must be outside the repository to keep generated files uncommitted.", file=sys.stderr)
        return 2
    if output.exists():
        print(f"ERROR: output path already exists; refusing to overwrite: {output}", file=sys.stderr)
        return 2

    try:
        tools = ("xz", "gpg") if args.prepare_inputs else ("make", "tar", "xz", "gpg", "bc", "bison", "flex", "openssl")
        for executable in tools:
            if shutil.which(executable) is None:
                raise BuildError(f"Required host dependency is missing: {executable}")
        output.mkdir(parents=True)
        downloads = output if args.prepare_inputs else output / "downloads"
        if not args.prepare_inputs:
            downloads.mkdir()

        run_capture([sys.executable, str(DEPENDENCY_VERIFIER)])
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        kernel = manifest["kernel"]
        artifacts = {artifact["id"]: artifact for artifact in manifest["artifacts"]}
        source_artifact = artifacts[kernel["archive_artifact"]]
        toolchain_info = next(
            item for item in manifest["toolchains"] if item["artifact"] == "arm-linux-cross"
        )
        toolchain_artifact = artifacts[toolchain_info["artifact"]]
        source_archive = ensure_input(args.source_archive, source_artifact, downloads)
        signature_path = args.source_signature
        if signature_path is None:
            signature_path = downloads / Path(kernel["signature"]["url"]).name
            if not signature_path.exists():
                print("Downloading the pinned Linux source signature...", flush=True)
                download_file(kernel["signature"]["url"], signature_path)
        signature_path = signature_path.expanduser().resolve()
        if not signature_path.is_file():
            raise BuildError(f"Kernel signature does not exist: {signature_path}")
        toolchain_archive = ensure_input(args.toolchain_archive, toolchain_artifact, downloads)
        verify_manifest_and_artifact(kernel["archive_artifact"], source_archive)
        verify_manifest_and_artifact(toolchain_info["artifact"], toolchain_archive)

        gnupg_home = output / "gnupg"
        gnupg_home.mkdir(mode=0o700)
        verify_kernel_signature(
            source_archive,
            signature_path,
            kernel["signature"],
            gnupg_home,
            args.source_key,
        )
        if args.prepare_inputs:
            fingerprint = kernel["signature"]["primary_key_fingerprint"]
            export_source_key(gnupg_home, fingerprint, output / SOURCE_KEY_FILE)
        shutil.rmtree(gnupg_home)
        if args.prepare_inputs:
            print(f"Verified offline inputs: {output}")
            return 0

        source_extract = output / "source"
        toolchain_extract = output / "toolchain"
        extract_archive(source_archive, source_extract)
        extract_archive(toolchain_archive, toolchain_extract)
        source_root = source_extract / f"linux-{kernel['version']}"
        toolchain_root = toolchain_extract / Path(toolchain_artifact["filename"]).name.removesuffix(".tar.xz")
        if not source_root.is_dir() or not toolchain_root.is_dir():
            raise BuildError("Verified archive did not contain the expected source or toolchain directory.")
        prefix = toolchain_info["compiler_prefix"]
        toolchain_bin = toolchain_root / "bin"
        compiler = toolchain_bin / f"{prefix}gcc"
        if not compiler.is_file():
            raise BuildError(f"Pinned cross-compiler was not found: {compiler}")
        compiler_version = run_capture([str(compiler), "--version"]).splitlines()[0]
        if toolchain_info["gcc_version"] not in compiler_version:
            raise BuildError(
                f"Cross-compiler version mismatch: expected {toolchain_info['gcc_version']}, "
                f"got {compiler_version}."
            )

        build_dir = output / "build"
        log_path = output / "build.log"
        env = build_environment(toolchain_bin)
        started = time.monotonic()
        run_logged(
            make_command(
                source_root,
                build_dir,
                f"KCONFIG_ALLCONFIG={CONFIG_FRAGMENT}",
                "allnoconfig",
            ),
            env,
            log_path,
        )
        run_logged(
            make_command(
                source_root,
                build_dir,
                "olddefconfig",
            ),
            env,
            log_path,
        )
        config_path = build_dir / ".config"
        config_text = config_path.read_text(encoding="utf-8")
        platform_symbols = extract_platform_symbols(source_root)
        validate_kernel_config(config_text, platform_symbols)
        run_logged(
            make_command(
                source_root,
                build_dir,
                f"-j{args.jobs}",
                "vmlinux",
            ),
            env,
            log_path,
        )
        elapsed = round(time.monotonic() - started, 3)
        config_text = config_path.read_text(encoding="utf-8")
        validate_kernel_config(config_text, platform_symbols)
        (output / "effective-config.txt").write_text(config_text, encoding="utf-8")

        vmlinux = build_dir / "vmlinux"
        if not vmlinux.is_file():
            raise BuildError("Kernel build succeeded but did not produce vmlinux.")
        checker_output = run_capture([sys.executable, str(ARTIFACT_CHECKER), str(vmlinux)])
        identity_report = json.loads(checker_output)
        if not identity_report["valid"]:
            raise BuildError(f"ARM32 artifact identity check failed: {identity_report['errors']}")
        identity_report["artifact"] = "build/vmlinux"
        (output / "arm32-artifact-identity.json").write_text(
            json.dumps(identity_report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        readelf = toolchain_bin / f"{prefix}readelf"
        elf_details = run_capture([str(readelf), "--header", "--program-headers", str(vmlinux)])
        (output / "elf-inspection.txt").write_text(elf_details + "\n", encoding="utf-8")

        report = {
            "schema_version": 1,
            "scope": "generic ARMv7 vmlinux build; not a board configuration or deployable payload",
            "source": {
                "version": kernel["version"],
                "tag": kernel["tag"],
                "commit": kernel["commit"],
                "archive_sha256": sha256_file(source_archive),
                "signature_primary_key_fingerprint": kernel["signature"]["primary_key_fingerprint"],
            },
            "toolchain": {
                "release": toolchain_info["release"],
                "target": toolchain_info["target"],
                "gcc_version": compiler_version,
                "archive_sha256": sha256_file(toolchain_archive),
                "license": toolchain_info["license"],
            },
            "configuration": {
                "fragment": "config/kernel/arm32-generic.fragment",
                "fragment_sha256": sha256_file(CONFIG_FRAGMENT),
                "effective_config_sha256": sha256_file(config_path),
                "selected_architecture": "ARMv7 with generic multiplatform support",
                "selected_machine_or_platform": None,
            },
            "build_metadata": {
                "source_date_epoch": BUILD_EPOCH,
                "kbuild_timestamp": BUILD_TIMESTAMP,
                "kbuild_user": BUILD_USER,
                "kbuild_host": BUILD_HOST,
                "kbuild_version": BUILD_VERSION,
                "jobs": args.jobs,
            },
            "host_tools": {
                "python": sys.version.split()[0],
                "host_compiler": run_capture(["gcc", "--version"]).splitlines()[0],
                "host_linker": run_capture(["ld", "--version"]).splitlines()[0],
                "make": run_capture(["make", "--version"]).splitlines()[0],
                "bc": run_capture(["bc", "--version"]).splitlines()[0],
                "bison": run_capture(["bison", "--version"]).splitlines()[0],
                "flex": run_capture(["flex", "--version"]).splitlines()[0],
                "openssl": run_capture(["openssl", "version"]).splitlines()[0],
                "gpg": run_capture(["gpg", "--version"]).splitlines()[0],
                "tar": run_capture(["tar", "--version"]).splitlines()[0],
                "xz": run_capture(["xz", "--version"]).splitlines()[0],
            },
            "build_duration_seconds": elapsed,
            "artifact": {
                "path": "build/vmlinux",
                "size_bytes": vmlinux.stat().st_size,
                "sha256": sha256_file(vmlinux),
                "identity": identity_report["identity"],
            },
        }
        report_path = output / "build-report.json"
        report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2, sort_keys=True))
        print(f"Build log: {log_path}")
        print(f"ELF inspection: {output / 'elf-inspection.txt'}")
        print(f"Machine-readable report: {report_path}")
        return 0
    except (BuildError, OSError, KeyError, StopIteration, json.JSONDecodeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
