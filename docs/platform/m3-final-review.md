# M3.7 — Final CI, provenance, and software validation

**M3 software-only decision: GO on the exact commit that passes the exit
criteria below. M4 remains NO-GO.** The deliverable is host-side build and
validation evidence for separate generic and synthetic artifacts. The
machine-readable `m3-validation-summary.json` from the final CI comparison
job records the tested Git SHA, run ID and attempt, provenance, artifact
identities and licenses, matching report hashes, and the static firmware
source check. The complete run must be successful on that same SHA.
[M3.7 workflow history](https://github.com/Matt2454/FreeiBoot/actions/workflows/atv2g-reproducible.yml?query=branch%3Aa4linux%2Fm3.7-final-ci-provenance-software-validation)

## Milestone evidence

| Stage | Reviewed evidence |
| --- | --- |
| M3.1 | Dated Ubuntu Noble package snapshot, full-SHA Actions, pinned CPython and SCons wheel, Linux signature and archive digests, and two distinct Arm toolchains. [Provenance](kernel-toolchain-provenance.md) |
| M3.2 | Generic ARMv7 `vmlinux` from the pinned source and configuration, checked as ARM ELF32 little-endian EABI5. [Kernel build](minimal-arm32-kernel-build.md) |
| M3.3 | Pinned and verified DTC package set, synthetic FDT v17 with `/` and `/chosen`, and a consistent generic kernel config after disabling the unused ambient Rust probe. [Synthetic DTB](synthetic-device-tree.md) |
| M3.4 | Canonical `newc` CPIO with two inert text records, exact normalized contents, and strict structural validation. [Initramfs](deterministic-initramfs.md) |
| M3.5 | Independently staged inputs, two fresh offline compilation jobs, separate artifact files, independent validators, and canonical provenance. [Offline package](reproducible-offline-artifact-package.md) |
| M3.6 | All three verified file lengths checked against invented test regions, plus deterministic reports and fail-closed regression cases. [Synthetic layout adapter](layout-validator.md#m36-package-artifact-layout) |

## Dependency and artifact integrity

The upstream pin is Linux `v6.18.67` at commit
`18432203ad73e7a43af5a25973d8c8f0746a8121`. CI stages the pinned archive,
compares its SHA-256, verifies the detached signature over the uncompressed
tar stream, and requires primary key fingerprint
`647F28654894E3BD457199BE38DBBDC86092693E`. Offline compilation rechecks the
archive and signature using the staged public key. The GCC 14.2.1 Linux
target is Arm GNU Toolchain `14.2.rel1`, `arm-none-linux-gnueabihf`. The
separate firmware compile regression uses the `arm-none-eabi` archive. The
workflow verifies both archive digests and the exact SCons wheel before use.
The dependency verifier and package provenance use the same checked-in lock.
[Exact dependency digests and origins](kernel-toolchain-provenance.json)

APT uses the `20261207T000000Z` snapshot with an explicit signer fingerprint
filter. Each kernel runner checks the downloaded DTC, libfdt, and libyaml
package digests before installation, then checks the installed versions
before running DTC tests. Every Python suite runs under pinned CPython
3.14.4. [APT signer selection](https://manpages.debian.org/unstable/apt/sources.list.5.en.html)

The following byte identities were measured independently in both M3.6 CI
replicas. M3.7 requires each identity to match this reviewed baseline as well
as the other replica. CI byte-compares the canonical manifests, the three
component validation reports, and the synthetic layout reports. Each
validated layout report must name the exact manifest digest and the same
three file identities. CI retains the reports
and provenance for these three artifacts. [M3.6 baseline run](https://github.com/Matt2454/FreeiBoot/actions/runs/47835224037)

| File | Bytes | SHA-256 | License evidence |
| --- | ---: | --- | --- |
| `vmlinux` | 1,944,184 | `9ad76e5a942b03101e65875baf6d620c2b33b2d9637efe01b392fcca053dd5df` | Linux `COPYING`, GPL-2.0-only baseline with per-file terms and exceptions. |
| `synthetic-validation.dtb` | 130 | `a8792e0a620b43f39ca80e670b4962b76c58e82a547b9baed4b91d36b6764841` | Original synthetic DTS, covered by the repository GPL-3.0-or-later notice. |
| `synthetic-validation.cpio` | 520 | `2bce47ed1036b93cc1f186a0e49c61a3ac9334c8a100b6254ad7360e16d775c5` | CC0-1.0 notices embedded in both original text entries. |

The [repository notice](../../README.md) and [GPL text](../../LICENSE.txt)
cover FreeiBoot and the M3 host tooling. The DTC packages retain GPL-2.0-or-later,
GPL-2.0-or-later or BSD-2-Clause, and MIT notices respectively. CPython uses
PSF-2.0, SCons uses MIT, and each Arm archive contains mixed-license components.
The M3.1–M3.5 notes identify the source notices and qualifications. Future
redistribution or combining works requires its own license review.

## CI review and regression coverage

| Potential false positive at the M3.6 baseline | M3.7 check |
| --- | --- |
| Discovery ran too few tests, or all DTC cases skipped because the compiler was absent. | The pinned test runner rejects missing tests, failures, skips, and expected failures. DTC package identities are checked before running the suite in both replicas. |
| Archive keyring contained the desired key while APT could trust a different key in the same keyring. | Snapshot source entries restrict the allowed signer by fingerprint. |
| Two identical builds produced the same incorrect output, or matching layout reports described a different manifest. | The exit gate checks each observed size and SHA-256 against the reviewed baseline and binds the passing layout report to the canonical manifest digest. |
| A firmware compile succeeded while a source change altered the guarded handoff or the mocked startup boundary. | Before firmware compilation or host mocks, CI checks a Git tree fingerprint covering the M3.6 firmware source, compile/inspection driver, and complete mocked-storage harness. The firmware ELF inspection still checks legacy handoff symbol absence. |

| Required Python suite | Minimum passing tests | Representative coverage |
| --- | ---: | --- |
| Build dependencies | 12 | Drifted pins, malformed hashes, unknown IDs, missing package records. |
| Synthetic memory layout | 16 | Bounds, overlap, overflow, untrusted evidence, and invalid input. |
| ARM32 artifact identity | 4 | Class, endianness, machine, ABI, and truncated metadata. |
| Generic kernel harness | 8 | Generic config requirements, platform rejection, fixed build inputs. |
| Synthetic DTB, on each kernel runner | 10 | Invalid headers, malformed bounds, unsupported properties, and scope. |
| Synthetic initramfs | 12 | Metadata, exact contents, traversal-like names, truncation, and trailers. |
| Offline package and artifact layout | 16 | Missing, stale, and corrupt metadata, independent validator rejection, overlap, overflow, out-of-bounds, and unknown evidence. |
| Final CI validation | 9 | Incomplete/skipped tests, firmware tree drift, canonical comparison, and mismatched artifact or report identity. |

The preexisting firmware check also compiles two independent firmware replicas,
inspects the ARM images, and recomputes both output hashes. All five preexisting
storage regressions run as host test binaries with mocked backends. The
machine-readable summary is published only after CI's job dependencies cover
those regressions, both reproducibility paths, and mandatory Python suites.

## Firmware boundary and unresolved limits

- At the pinned M3.6 baseline, `actions.c::setup_boot` handles `kBootLinux`
  under `CONFIG_ATV_2G` with an `ENOTSUP` return. The [guard](../../actions.c#L635-L639)
  is covered by the source fingerprint. `scripts/build-atv2g.py::inspect_elf`
  also rejects the legacy handoff symbols in the compile-only ELF.
- `openiboot.c::OpeniBootConsole` calls `init.c::init_modules`, and
  `plat-a4/h2fmi.c::h2fmi_init` is an automatic module initializer. This
  source-level startup storage risk remains open. M3 runs host compilers,
  parsers, and mocks. Firmware and kernel execution, physical hardware, and
  device storage operations are outside the evidence collected. [Runtime findings](firmware-runtime-findings.md)
- The two replicas demonstrate repeatability for the checked inputs and
  runners. The hosted runner image and ambient tools remain mutable. APT
  fixes a dated package source, while some preinstalled and transitive tools
  are outside per-artifact hash locks. The Arm archives use digest verification,
  and only the Linux archive has the separately verified release signature.
  The package manifests and CI summary are unsigned records.
- Layout validation uses file lengths in invented regions. Apple TV 2G RAM
  extent and ownership, ARM32 entry and cache/MMU state, interrupt and DMA
  quiescence, startup storage isolation, and persistent-storage recovery gates
  remain unresolved. [Open findings and authorization gates](unresolved-findings.md)

## Exit criteria

1. The exact final branch commit has a successful CI run. The downloaded
   `m3-validation-summary.json` identifies that commit and run.
2. The locked dependency checks pass, and the two independent kernel runners
   verify their source and toolchain inputs before building.
3. All required positive and negative suites pass. Both package replicas
   match the reviewed artifact byte identities and yield byte-identical
   canonical manifests and validation reports.
4. The M3.6 firmware source and host harness fingerprint, ARM ELF inspections,
   compile-only firmware hash comparison, and five mocked-storage suites pass.
5. The reviewed package remains separate, host-side, and validation-only.
   M3 closure grants software-only completion. M4 requires a separate review
   and stays outside this milestone.
