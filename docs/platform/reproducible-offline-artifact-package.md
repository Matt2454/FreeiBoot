# M3.5 — Reproducible offline artifact package

Each replica produces an `artifacts/` directory with three standalone files
and a canonical `provenance.json`. A separate `reports/` directory retains
each builder's existing diagnostics. The package is for host-side static
validation. It has no archive wrapper, boot image, board configuration, load
address table, or firmware integration.

| File in `artifacts/` | Independent inspection | Artifact licensing |
| --- | --- | --- |
| `vmlinux` | `check-arm32-artifact.py` checks the generic ELF32 little-endian ARM EABI5 executable identity. | Linux GPL-2.0-only baseline with per-file terms and exceptions from the pinned source tree. |
| `synthetic-validation.dtb` | `validate-synthetic-dtb.py` checks FDT v17, `/` and `/chosen`, an empty reserve map, and the validation-only scope marker. | The original synthetic DTS follows the FreeiBoot GPL-3.0-or-later notice. DTC and its libraries retain their own licenses. |
| `synthetic-validation.cpio` | `synthetic-initramfs.py validate` checks the exact `newc` records, metadata, contents, and trailer. | Both inert text entries carry CC0-1.0 notices. |

The host package tool is GPL-3.0-or-later. The Arm cross-toolchain has mixed
component licenses, and the host Python runtime is PSF-2.0. See the M3.1
[source and toolchain provenance](kernel-toolchain-provenance.md), the M3.2
[host-package license notes](minimal-arm32-kernel-build.md#additional-host-dependencies-and-licensing),
the M3.3 [DTC package notes](synthetic-device-tree.md#pinned-compiler-and-package-provenance),
and the M3.4 [fixture licensing](deterministic-initramfs.md#fixture-and-licensing).

## Prepare inputs and build two replicas

Use the Linux x86-64 host dependencies described in M3.1–M3.3, the verified
DTC package set, and the already pinned CPython 3.14.4. The preparation step
uses the existing HTTPS archive sources and kernel.org key lookup. It checks
both source and compiler archive digests, verifies the Linux detached
signature against the pinned primary fingerprint, and exports that public
key. Run it before disconnecting the build host if offline operation is
needed. An existing staged input directory can be reused.

```sh
root=$(mktemp -d)
python3 scripts/build-arm32-kernel.py --prepare-inputs --output "$root/inputs"
```

With a staged input set and the host dependencies installed, build and compare
without downloading anything. Each build rechecks the archive hashes and the
Linux signature, importing the staged public key into a fresh GnuPG home.
Each replica uses a fresh source extraction, toolchain extraction, and
out-of-tree kernel build. The package driver reopens the three resulting files
with the independent validators and checks their sizes and hashes against the
component reports before exposing the output.

```sh
python3 scripts/build-offline-artifact-package.py build --inputs "$root/inputs" --output "$root/a"
python3 scripts/build-offline-artifact-package.py build --inputs "$root/inputs" --output "$root/b"
python3 scripts/build-offline-artifact-package.py compare "$root/a/artifacts" "$root/b/artifacts"
python3 -m unittest discover -s tests/offline_package -v
```

The `compare` command revalidates the files in both directories, checks their
metadata and hashes against their respective manifests, and compares each file
and the canonical manifest byte-for-byte. The golden reference component
identities from M3.2–M3.4 are listed below. The package records values measured
from the output of each current replica.

| Artifact | Reference bytes | Reference SHA-256 |
| --- | ---: | --- |
| `vmlinux` | 1,944,184 | `9ad76e5a942b03101e65875baf6d620c2b33b2d9637efe01b392fcca053dd5df` |
| `synthetic-validation.dtb` | 130 | `a8792e0a620b43f39ca80e670b4962b76c58e82a547b9baed4b91d36b6764841` |
| `synthetic-validation.cpio` | 520 | `2bce47ed1036b93cc1f186a0e49c61a3ac9334c8a100b6254ad7360e16d775c5` |

## Manifest and reproducibility limits

The manifest uses sorted UTF-8 JSON with LF line endings and records sizes,
SHA-256 hashes, validator metadata, licensing, project input hashes, effective
kernel configuration, dependency pins, and observed tool versions. The
detached signature's SHA-256 identifies the exact signature used. The pinned
primary fingerprint identifies its trusted key. Timing, build directories,
logs, and parallel job counts are excluded. The manifest contains no hardware
addresses. It is an unsigned reproducibility record.

The [CI workflow](../../.github/workflows/atv2g-reproducible.yml) stages
inputs independently on two runners and invokes the package driver in each
matrix job. Both jobs check the bytes on disk with the independent validators.
The comparison job compares the canonical manifests byte-for-byte, including
all three measured artifact sizes and SHA-256 hashes. Only reports and the
manifest are uploaded for this package check. Existing component report
comparisons, dependency verification, and firmware compile-only regressions
also run. For results, see the
[M3.5 workflow history](https://github.com/Matt2454/FreeiBoot/actions/workflows/atv2g-reproducible.yml?query=branch%3Aa4linux%2Fm3.5-reproducible-offline-artifact-package).

The dated APT snapshot and archive digests constrain specific inputs. The
GitHub-hosted `ubuntu-24.04` image and preinstalled tools remain mutable. A
different host may yield different tool version strings, configuration, or
artifact bytes. Source checkout byte changes, including line-ending
conversion, change the recorded project input hashes. Offline builds assume
that the host toolchain was provisioned first. The DTC package hashes are
checked at CI provisioning time, and the builder checks the installed DTC
version. The Arm archive pin relies on its published SHA-256, as documented
in M3.1. Static parsing and byte equality establish packaging and build
reproducibility within the checked environment. They establish no runtime or
hardware behavior.
