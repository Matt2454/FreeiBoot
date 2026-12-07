# M3.1 — Kernel source and toolchain provenance

## Scope and result

This host-side preparation pins one Linux source release, ARM32 toolchains,
build tooling, CI actions, and the Ubuntu package snapshot. It does not vendor
Linux or a toolchain, configure an Apple TV device, build a kernel, execute
firmware, change boot behavior, or establish hardware compatibility.

The recommendation remains the Linux **6.18 LTS** series. At the verification
date, **6.18.67** was the newest stable point release in that series. The
kernel.org [active-release table](https://www.kernel.org/releases.html) lists
6.18 as an LTS release with a projected December 2028 end of life; the 6.12
line has the same projected horizon, while
6.6 is projected to end in December 2027. Use the exact source pin in
[`kernel-toolchain-provenance.json`](kernel-toolchain-provenance.json), and
recheck the active-release table and current stable point before any later
kernel build. The recommendation is a source-maintenance choice, not evidence
of Apple TV 2G support.

## Exact source and archive verification

The pinned stable repository is
[`linux-stable`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git),
tag `v6.18.67`, tag object
`3d3634ad614a2264fa413e9b361fc997164a3a19`, peeled commit
`18432203ad73e7a43af5a25973d8c8f0746a8121`. The matching source archive is
`linux-6.18.67.tar.xz`; its SHA-256 is recorded in the machine-readable
manifest. The checksum was matched against kernel.org's
[`sha256sums.asc`](https://www.kernel.org/pub/linux/kernel/v6.x/sha256sums.asc).
The detached `linux-6.18.67.tar.sign` was also verified over the decompressed
tar stream. GPG reported a good signature by Greg Kroah-Hartman, and the
primary-key fingerprint matched the fingerprint published by kernel.org.

Example verification after downloading both files:

```sh
sha256sum --check <<'EOF'
5101aecb9198c8153f6915b5f5186333b8e5f01b7f19ae465f39c14dc3a0a54c  linux-6.18.67.tar.xz
EOF
xz -cd linux-6.18.67.tar.xz | gpg --verify linux-6.18.67.tar.sign -
```

Obtain Greg Kroah-Hartman's key through kernel.org's documented WKD process,
then compare its full fingerprint with the manifest and
[kernel.org's signature guidance](https://www.kernel.org/signature.html).
A cryptographically good signature does not by itself establish a web-of-trust
relationship; the verification performed here used the official kernel.org
TLS/WKD channel and fingerprint cross-check.

## ARM32 toolchains and build inputs

The Linux-target compiler is Arm GNU Toolchain `14.2.rel1`, host
`x86_64-linux`, target `arm-none-linux-gnueabihf`, GCC `14.2.1`. The exact
release-metadata branch and commit, archive URL, and SHA-256 are in the
manifest. This is a Linux-target cross-toolchain candidate, unlike the
existing `arm-none-eabi` bare-metal compiler used by the FreeiBoot firmware
build. No Linux kernel compilation was performed in M3.1; compiler presence
and package identity are not compatibility or kernel-build evidence.

Arm's
[14.2.rel1 release README](https://gitlab.arm.com/tooling/gnu-toolchains-for-arm/-/raw/releases/14.2.rel1/README.md)
publishes a `.sha256asc` checksum asset and an `.asc` asset. The former
contains the SHA-256 checksum and was matched against the downloaded archive.
The latter is a 32-character MD5 digest, not a PGP
signature. No separate cryptographic signature for these toolchain archive
files was established; therefore the Arm archive pin relies on the SHA-256
published over the official Arm GitLab HTTPS release endpoint. The Linux
kernel archive has the stronger independent detached-signature check described
above.

The existing firmware build continues to use the exact Arm GNU Toolchain
`14.2.rel1` bare-metal `arm-none-eabi` artifact. Its GitLab release URL and
SHA-256 are now represented by the same manifest and checked before
extraction. The existing pinned SCons wheel is recorded as well; pip installs
it using `--require-hashes` from
[`requirements/build-tools.txt`](../../requirements/build-tools.txt).

The GitHub Actions workflow pins each action to a full commit SHA. Python is
pinned to `3.14.4` through the pinned `actions/setup-python` action. A dated
Ubuntu `noble` package snapshot (`20261207T000000Z`) supplies CI-installed
host packages; APT validates the snapshot metadata with the Ubuntu Archive
Automatic Signing Key (2018), fingerprint
`F6ECB3762474EDA9D21B7022871920D1991BC93C`, and ignores the expiry field
because the snapshot is intentionally historical. All four suite `InRelease`
files were verified with that key. The dependency verifier checks that
workflow action pins, runner label, apt snapshot URI, SCons version, and wheel
digest agree with the manifest.

**Remaining host limitation:** GitHub's `ubuntu-24.04` hosted-runner label is
not an immutable VM image. The dated APT snapshot fixes packages requested by
the workflow, but preinstalled runner software and the underlying VM image
remain externally mutable. The resulting CI is dependency-pinned and
integrity-checked, but is not claimed to be a fully hermetic build. Preserve
this limitation in any later reproducibility claim; a future decision to
require an immutable runner/container image is outside M3.1's host-only
baseline.

Run the offline manifest and artifact checks with:

```sh
python3 scripts/verify-build-dependencies.py
python3 -m unittest discover -s tests/dependencies -v
python3 scripts/verify-build-dependencies.py --artifact ID=/path/to/downloaded-file
```

The verifier has no network behavior. It validates metadata and compares
caller-supplied local files with the locked SHA-256 values.

## Local validation

The dependency verifier and its 10 focused tests pass. The existing suites also
pass: 16 synthetic layout tests, 4 ARM32 identity tests, and all 5 mocked
storage suites. Two independent clean ARM compile-only builds of the unchanged
firmware source at base commit `5964d80ce221d151f57e1c9e4b52439f67febbab`
matched:

| Output | SHA-256 |
| --- | --- |
| `atv_2g_openiboot` ELF | `3226532ecca65e340340ecdbdc6551e21be28d9b02ab4387cbe69f51e1b2aa03` |
| `atv_2g_openiboot.bin` flat image | `fe23220d8c02d0dafb222ad786877d94a4750ff4256962c0a03c522b1f0d2fdc` |

These are firmware compile/inspection regressions only. The ELF and flat image
were not executed, and the Linux kernel source was not configured or built.

## Licensing and redistribution

The repository's [`LICENSE.txt`](../../LICENSE.txt) is GNU GPL version 3.
The Linux source tree's baseline license is GPL-2.0-only, with file-specific
SPDX declarations, exceptions, and other terms (see the pinned kernel
[`COPYING`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/COPYING?h=v6.18.67)).
GPLv3-licensed FreeiBoot
files and GPL-2.0-only Linux files must not be treated as automatically
interchangeable or merged into a combined derivative work. The exact files,
linking/combined-work facts, and distribution model require legal review before
any future source reuse or combined distribution; this audit is not legal
advice.

The Arm GNU Toolchain is an aggregation of separately licensed components.
Its bundled `license.txt`, Arm release `EULA.md`, component notices, and
source-offer terms must be reviewed together before redistribution. The
toolchain's availability for download does not mean that FreeiBoot can
relicense it or omit its notices/source obligations (see Arm's
[release EULA](https://gitlab.arm.com/tooling/gnu-toolchains-for-arm/-/raw/releases/14.2.rel1/EULA.md)).
SCons 4.8.1 is MIT
licensed; preserve its copyright and permission notice when redistributing
the wheel or copies of it.

No Linux source or toolchain binary is added to this repository. Any future
imported Linux file requires its exact source revision, path, SPDX/license
review, provenance, and compatibility assessment. Do not copy code into the
GPLv3 FreeiBoot tree based on subsystem similarity alone.

## Evidence classes and non-claims

| Claim | Evidence class | Evidence and limit |
| --- | --- | --- |
| Linux 6.18 is the recommended LTS baseline; 6.18.67 was the current stable point at verification. | Externally documented | kernel.org active releases, stable tag, signed source archive. Support dates are projections and need rechecking. |
| The exact Linux source archive matches the recorded SHA-256 and has a good Greg Kroah-Hartman detached signature. | Directly verified | Downloaded archive, kernel.org signed checksum list, `.tar.sign`, and key fingerprint cross-check. This verifies source identity, not suitability for this board. |
| The Arm 14.2.rel1 Linux-target archive matches the recorded SHA-256 sidecar. | Directly verified | Official Arm release README and GitLab package archive. The sidecar is not a cryptographic signature. |
| `arm-none-linux-gnueabihf` is the Linux-target toolchain and `arm-none-eabi` is the separate bare-metal toolchain. | Externally documented | Arm 14.2.rel1 release README/archive readme. No kernel compilation or target runtime test was performed. |
| The existing build inputs are pinned by action SHA, exact package/runtime versions, archive hashes, and a dated package snapshot. | Source/workflow verified | Dependency manifest, workflow, and offline verifier tests. The hosted runner image remains mutable. |
| Apple TV 2G can boot Linux 6.18.67 or use any listed driver/toolchain. | **Unknown / not established** | No platform-specific kernel, device tree, hardware test, or handoff was produced. |

## M3.1 boundary

This baseline authorizes only host-side provenance and dependency checks. It
does not authorize M3.2 kernel configuration or implementation until the
separate M3 go gate is reviewed. Preserve the ATV2 handoff's disabled
`ENOTSUP` state; do not create an Apple TV 2G memory map, deployable
configuration, or hardware boot artifact.
