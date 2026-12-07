# M3.2 — Minimal generic ARM32 Linux kernel build

## Scope and result

M3.2 establishes a host-side, repeatable compile of one generic ARM32 Linux
kernel ELF. It does not configure Apple TV 2G, select a board or machine,
describe physical memory or peripherals, produce a device tree or compressed
boot image, package a payload, execute an artifact, or validate hardware.
The only kernel artifact built is `vmlinux`; generated files stay outside the
repository.

The source pin is Linux stable `v6.18.67`, peeled commit
`18432203ad73e7a43af5a25973d8c8f0746a8121`, from the M3.1 provenance manifest.
The Linux source archive SHA-256 is
`5101aecb9198c8153f6915b5f5186333b8e5f01b7f19ae465f39c14dc3a0a54c`.
Both clean builds rechecked this hash and the detached signature over the
uncompressed tar stream. The signing key was retrieved through kernel.org WKD
and matched the pinned primary fingerprint
`647F28654894E3BD457199BE38DBBDC86092693E`.

The Linux-target compiler is Arm GNU Toolchain `14.2.rel1`, GCC `14.2.1`,
target `arm-none-linux-gnueabihf`. Its archive SHA-256 is
`32301a5a33aab47810837cdab848a5a513ca22804d3168d3ada5833828b07912`; the
build script checks it against
[`kernel-toolchain-provenance.json`](kernel-toolchain-provenance.json) before
extraction. The archive has a published SHA-256 but no independently
established cryptographic signature; see the M3.1
[`kernel-toolchain-provenance.md`](kernel-toolchain-provenance.md) for that
limitation.

## Configuration and upstream evidence

[`config/kernel/arm32-generic.fragment`](../../config/kernel/arm32-generic.fragment)
is merged through `ARCH=arm allnoconfig` and normalized with `olddefconfig`.
The fragment selects generic ARMv7 multiplatform support, MMU, ARM EABI, and a
generic 3G/1G virtual-address split. That split is a kernel virtual-address
layout choice; it is not a physical RAM base or size.

The exact pinned Linux source at commit
`18432203ad73e7a43af5a25973d8c8f0746a8121` establishes the configuration
semantics:

| Source path and symbol | Source-verified meaning |
| --- | --- |
| [`arch/arm/Kconfig`, `ARCH_MULTIPLATFORM`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/arch/arm/Kconfig?h=v6.18.67) | Builds a kernel intended to be portable across multiple ARM machines. |
| [`arch/arm/Kconfig.platforms`, `ARCH_MULTI_V7`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/arch/arm/Kconfig.platforms?h=v6.18.67) | Selects the ARMv7 platform family and `CPU_V7`; its help names Cortex-A-class processors among the supported families. |
| [`arch/arm/mm/Kconfig`, `CPU_V7`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/arch/arm/mm/Kconfig?h=v6.18.67) | Selects the ARMv7 CPU implementation support used by the generic family. |
| [`arch/arm/Kconfig`, `AEABI` and `VMSPLIT_3G`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/arch/arm/Kconfig?h=v6.18.67) | Selects ARM EABI and the generic virtual-address split. |

This is architectural compile evidence only. Cortex-A8 belongs to the ARMv7-A
family, but a successful generic ARMv7 compile does not prove Cortex-A8
runtime behavior or Apple TV 2G compatibility. The generated `.config` is
checked against the platform symbols declared in `arch/arm/Kconfig.platforms`
and `arch/arm/mach-*/Kconfig` / `arch/arm/plat-*/Kconfig`; it rejects enabled
machine/platform selections, including `ARCH_VIRT` and any `MACH_*` symbol.
No Apple TV or Apple A4 board selection, hardware address, or peripheral
compatible is present.

The Linux EABI ELF entry address below is a generic linked kernel address.
Neither it nor ELF program-header physical-address fields may be treated as an
Apple TV 2G physical load address.

## Build procedure and deterministic metadata

The host-side driver is
[`scripts/build-arm32-kernel.py`](../../scripts/build-arm32-kernel.py). It:

1. validates the M3.1 provenance manifest and local archive digests;
2. obtains source/toolchain archives and the Linux detached signature from the
   manifest's HTTPS URLs when local files are not supplied;
3. checks the kernel signing-key fingerprint and verifies the signature;
4. extracts into a new output directory outside the repository;
5. generates and checks the generic ARMv7 configuration;
6. builds only `vmlinux` out-of-tree, then inspects it with the M2.9
   [`check-arm32-artifact.py`](../../scripts/check-arm32-artifact.py) checker
   and the pinned Arm `readelf`.

Example using already-downloaded archives:

```sh
python3 scripts/build-arm32-kernel.py \
  --output /tmp/a4linux-kernel-replica-a \
  --source-archive /path/to/linux-6.18.67.tar.xz \
  --source-signature /path/to/linux-6.18.67.tar.sign \
  --toolchain-archive /path/to/arm-gnu-toolchain-14.2.rel1-x86_64-arm-none-linux-gnueabihf.tar.xz \
  --jobs 2
```

The command refuses an existing output path and any output path inside the
repository. Fixed build inputs include `SOURCE_DATE_EPOCH=1796515200`
(`2026-12-06T00:00:00Z`, a chosen fixed release-day timestamp),
`KBUILD_BUILD_TIMESTAMP=2026-12-06 00:00:00 +0000`, fixed Kbuild user/host and
build version, `TZ=UTC`, `LC_ALL=C`, and the committed config fragment. The
timestamp is a reproducibility setting, not a claim about the source commit's
exact commit time. The kernel's
[`Documentation/kbuild/reproducible-builds.rst`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/kbuild/reproducible-builds.rst?h=v6.18.67)
documents the Kbuild timestamp and user/host controls.

The dated Ubuntu `noble` package snapshot, package signing-key verification,
and package list are pinned in the M3.1 manifest and CI workflow. The hosted
`ubuntu-24.04` VM image remains a mutable external input; the build is not
claimed to be fully hermetic.

## Additional host dependencies and licensing

The M3.2 workflow provisions these host packages from the pinned Ubuntu
snapshot; the exact package names are recorded in the machine-readable
provenance manifest. They are build/verification tools only, are not copied
into the repository or `vmlinux`, and are not redistributed by this work.
Ubuntu's package copyright notices (`/usr/share/doc/<package>/copyright`)
remain authoritative for each exact package revision and component.

| Host dependencies | License evidence |
| --- | --- |
| `bc`, `bison`, `m4`, `gnupg`, `tar` | GNU GPL-family packages; individual components and exceptions are defined by their package notices. The inspected Bison and M4 notices identify GPL-3-or-later. |
| `flex` | Flex's BSD-style `FLEX` license, described by its package notice as a slightly modified BSD license. |
| `build-essential` | Meta-package; GCC, binutils, make, libc headers, and their runtime exceptions/notices have distinct terms. There is no single license for the meta-package's toolchain. |
| `libelf-dev`, `libssl-dev`, `openssl` | Library and development packages retain their component licenses. OpenSSL 3 is Apache-2.0; consult the exact Ubuntu copyright notices for bundled components. |
| `perl`, `python3` | Perl is dual-licensed under the Artistic License or GPL; Python is PSF-2.0. The Python build script uses only the standard library. |
| `ca-certificates` | The CA bundle and individual certificates retain their respective notices; the bundle is used only for HTTPS verification. |
| `xz-utils` | XZ command-line and library components have separate GPL/LGPL and related notices. |

Linux has a GPL-2.0-only baseline with per-file SPDX identifiers, exceptions,
and other file-specific terms. FreeiBoot is GPLv3. No Linux source file,
toolchain component, or host package source is copied into FreeiBoot, and no
kernel binary is committed or redistributed. Any future source reuse or
combined distribution requires exact per-file license review; see the M3.1
licensing discussion. The Arm toolchain is also a mixed-license distribution;
its archive `license.txt`, EULA, and component notices govern any future
redistribution.

## Build results

Two independent clean output directories were built locally from the same
verified source and toolchain archives. Configuration and compilation each
ran from a fresh out-of-tree build directory. The measured duration covers
configuration and `vmlinux` compilation, not downloads, signature checking,
or archive extraction.

| Replica | Build duration | `vmlinux` size | SHA-256 |
| --- | ---: | ---: | --- |
| A | 65.971 s | 1,944,184 bytes | `9ad76e5a942b03101e65875baf6d620c2b33b2d9637efe01b392fcca053dd5df` |
| B | 65.000 s | 1,944,184 bytes | `9ad76e5a942b03101e65875baf6d620c2b33b2d9637efe01b392fcca053dd5df` |

The effective configuration SHA-256 is
`e6a5cb5f870117204f0c09860ad81c359cbe813e63dcd5c30c28898cdce9023c` for both
replicas. Each output passed the M2.9 ARM32 identity checker:

| ELF property | Observed value |
| --- | --- |
| Class / byte order | ELF32 / little-endian |
| Type / machine | `ET_EXEC` / ARM (`EM_ARM`) |
| ARM EABI flags | `0x05000200` (EABI version 5) |
| Entry address | `0xc0008000` (generic linked entry; not a physical address) |
| Program headers | 8 total, including 6 `PT_LOAD` segments |

The local build host was Ubuntu 26.04 with host GCC 15.2.0, GNU binutils 2.46,
GNU Make 4.4.1, Python 3.14.4, `bc` 1.07.1, Flex 2.6.4, Bison 3.8.2, M4
1.4.21, and OpenSSL 3.5.5. Flex/Bison/M4 were unpacked into temporary storage
after the initial Kconfig probe identified missing host tools; they were not
installed system-wide. Each machine-readable build report records the concrete
host tool versions observed by that replica. CI uses its separately pinned
Noble package snapshot.
The GitHub-hosted runner image remains mutable, so CI must report its own
results independently of these local measurements.

## CI verification

GitHub Actions run
[47812301314](https://github.com/Matt2454/FreeiBoot/actions/runs/47812301314)
passed on commit `dbf52ca3592d2d4d95da07d0d303417699f402d1`. This includes the
new kernel harness tests, two independent generic kernel builds and their
report comparison, dependency/layout/artifact tests, all five mocked-storage
suites, and the existing two compile-only firmware build replicas. No firmware
or kernel artifact was executed.

The two CI kernel replicas also produced identical `vmlinux` files:
1,944,184 bytes with SHA-256
`9ad76e5a942b03101e65875baf6d620c2b33b2d9637efe01b392fcca053dd5df`.
Their reported build durations were 67.516 s and 63.243 s. Both CI replicas
reported effective `.config` SHA-256
`2c5f7db234c714fa746a001d3cc1c7f6c1fd3fa0a5695a016dbb40c955ce90c1`,
whereas the two local replicas reported
`e6a5cb5f870117204f0c09860ad81c359cbe813e63dcd5c30c28898cdce9023c`.
M3.3 retained both full generated configs. Their line diff established that the
only differences were Rust compiler metadata:
`CONFIG_RUSTC_VERSION`, `CONFIG_RUSTC_LLVM_VERSION`, and the six
`CONFIG_RUSTC_HAS_*` feature flags. The CI config reports Rust 1.100.1 and
LLVM 23.1.5; the local host has no `rustc`, yielding zero versions and no
feature flags. The pinned source at commit
`18432203ad73e7a43af5a25973d8c8f0746a8121` verifies the mechanism:
[`init/Kconfig`, `RUSTC_VERSION` and `RUSTC_LLVM_VERSION`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/init/Kconfig?h=v6.18.67)
read the compiler version, and `RUSTC_HAS_*` symbols at `init/Kconfig:155–171`
derive from that version. `scripts/Kconfig.include` invokes
`scripts/rustc-version.sh` and `scripts/rustc-llvm-version.sh`, and the top
level `Makefile` defaults `RUSTC` to `rustc`. `Kbuild` adds `rust/` only when
`CONFIG_RUST` is enabled; Rust support is not enabled in these generic ARM
configs. The availability of Rust on the hosted runner, not the ARM compiler
or source/config-fragment mismatch, caused the config-hash difference.

The host build script now passes `RUSTC=/usr/bin/false` on every Kbuild
command line for this generic non-Rust build, overriding the top-level
Makefile's normal `RUSTC=rustc` assignment and ambient runner software.
Re-running local Kconfig with that command-line setting reproduces the local hash
`e6a5cb5f870117204f0c09860ad81c359cbe813e63dcd5c30c28898cdce9023c`. M3.3
final CI run
[47818140473](https://github.com/Matt2454/FreeiBoot/actions/runs/47818140473)
passed all jobs. Both CI replicas now have the same effective config hash as
the local config, byte-for-byte. Their `vmlinux` outputs also match at
1,944,184 bytes and SHA-256
`9ad76e5a942b03101e65875baf6d620c2b33b2d9637efe01b392fcca053dd5df`; their
build durations were 62.567 s and 99.371 s. The hosted runner image remains
mutable, so this fix does not make the overall build fully hermetic.

## Limitations and non-claims

- `vmlinux` was inspected but never executed.
- No `zImage`, DTB, initramfs, board configuration, memory map, or deployable
  payload was produced.
- `ARCH_MULTI_V7` and the ARM32 ELF identity establish only generic source and
  artifact properties, not Apple A4 or Apple TV 2G compatibility.
- The generic ELF's linked address and `PT_LOAD` metadata do not authorize a
  load address or establish a safe physical RAM layout.
- No firmware, physical hardware, persistent storage, NAND, or Linux boot
  handoff was accessed or activated; the Apple TV 2G handoff remains disabled.
- Local replicas match on one host, and the two CI replicas match on their
  independent runners. M3.3 identified ambient Rust compiler detection as the
  initial cross-environment config difference, disabled that unused probe,
  and verified matching local/CI configs on two CI replicas.
