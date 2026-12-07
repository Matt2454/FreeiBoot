# A4Linux progress

## Current milestone

**M3.7 — Final CI, Provenance and Software Validation.**
Branch: `a4linux/m3.7-final-ci-provenance-software-validation`
M3.7 base: `87294c80a844512d455e82b65a0f017a56836051`
M3.7 disposition: GO for software-only completion after the exact final commit
passes all exit criteria. [M3 final review](platform/m3-final-review.md)

**M3.6 — Synthetic Artifact Layout Validation.**
Branch: `a4linux/m3.6-synthetic-artifact-layout-validation`
M3.6 base: `5bb5e8e368ac7b9543b9ffcd511799caa2c737af`
M3.6 scope: verified artifact lengths in invented, test-only regions.

**M3.5 — Reproducible Offline Artifact Package.**
Branch: `a4linux/m3.5-reproducible-offline-artifact-package`
M3.5 base: `d5a3f8abdecaaa855856b55bca7c189d5177d248`
M3.5 scope: separate validation-only artifacts and canonical provenance.

**M3.4 — Deterministic Initramfs: implementation and local verification complete.**
Branch: `a4linux/m3.4-deterministic-initramfs`
M3.4 base: `042f1fe88a485c5890636c0025f0fc6a5030c98f`
M3.4 scope: host-side validation-only CPIO fixture with two inert text files.

**M3.3 — Validation-only Synthetic Device Tree: implementation and CI verification complete.**
Branch: `a4linux/m3.3-validation-synthetic-device-tree`
M3.3 base: `bf8f63252e0aff29a76854f5b7d7081d2524e636`
M3.3 final CI: [run 47818140473](https://github.com/Matt2454/FreeiBoot/actions/runs/47818140473)
M3.3 scope: synthetic validation-only FDT; no Apple TV board configuration or deployable artifact.
M3.2 — Minimal ARM32 Linux Kernel Build: implementation and CI verification complete.
Branch: `a4linux/m3.2-minimal-arm32-kernel-build`
M3.2 base: `e29b0944092493a754094ed424f842ae74368901`
M3.2 scope: verified generic ARMv7 `vmlinux` build only; no Apple TV configuration or payload.
M3.1 — Kernel Source and Toolchain Provenance: implementation and CI verification complete.
Branch: `a4linux/m3.1-kernel-source-toolchain`
M3.1 base: `5964d80ce221d151f57e1c9e4b52439f67febbab`
M3.1 implementation commit: `6abfb6170ff9511552081bc83ea3cf362989abac`
M2.9 base: `15ea3dc7bc8a8c2f78c02a42020d24b7a6f7965b`
M2.8 base: `9e6637ae4eccf81a8bd9d0f4c14f38e11795d6e3`
M2.8 review/validator commit: `8d9f8872577bf7671984eeb048250882ba181b31`
M2.6 source snapshot: `2ec668a75d46b3e2b0e7088f2be70498e8cb5142`
M2.7 base: `20e5204cbe0542c9e2329d5b7dbd327806650735`
M2.7 implementation commit: `c85488d3e85eac5ac1f1fe9b9759a1874e5cfb89`
M2.1 base: `8acbb07`
M2.2 base: `526af0e3548126237f701b49f1730cead048a79e`
M2.3 base: `b19c5ca50c9885f688b998b36138e06cc05d0157`
M2.4 base: `827f83995c4c48721e8dfd3473590976c508c5f3`
M2.5 base: `a4862948a9faf818a856f0fd013c90f63a8a14df`
Scope: offline source analysis and software-only validation. No hardware interaction, flashing, NAND operations, or legacy Linux handoff.

## Completed

- M1: reproducible Apple TV 2G compile-only build.
- M1.3: mocked-storage safety regression suite for NAND, HFS, LwVM, VSVFL, and YAFTL.
- M2.1 Task 0: development instructions, M2–M6 roadmap, progress tracking, and research dossier versioning.
- M2.1 Task 1 audit: source-classified memory map and MMIO CSV with conflict and provenance notes.
- M2.2: ARM reset/relocation, modes/stacks, ELF layout, CP15/MMU/cache/TLB, lifecycle, Linux ARM32 entry comparison, and DMA shutdown audit.
- Added the source-only USB OTG controller and register offsets to the MMIO inventory.
- Corrected the M2.1 framebuffer description: the ATV2 720p path returns before buffer allocation; `CLCD_FRAMEBUFFER` is defined but unused in the A4 C path.

## M2.1 tasks

- [x] Audit Apple A4 and Apple TV 2G memory definitions and platform sources.
- [x] Publish provenance-aware `docs/platform/memory-map.md` and `docs/platform/mmio-map.csv`.
- [x] Identify conflicts, unsupported assumptions, and open questions; separate source evidence from hardware evidence.
- [x] Complete mocked-storage regression tests; all five suites pass when rerun during M2.2.
- [x] Preserve and run two independent reproducible ARM builds at `526af0e`; both matched.
- [x] Commit Task 0 and Task 1 separately; exclude generated binaries, logs, and temporary files.

## M2.2 tasks

- [x] Reconstruct reset, relocation, BSS clearing, exception modes/stacks, and startup dependencies.
- [x] Record ELF section/segment boundaries and linker symbols from the reproducible ARM ELF.
- [x] Audit CP15, SCTLR/ACTLR, page tables, TLB invalidation, cache operations, aliases, and memory collision risks.
- [x] Compare generic legacy CPU handoff code with the documented Linux ARM32 contract; preserve the ATV2 `ENOTSUP` guard.
- [x] Investigate A4 cDMA and USB OTG DMA shutdown; add OTG to `mmio-map.csv`.
- [x] Add `arm-startup.md`, `mmu-cache.md`, and `linux-boot-requirements.md` with source paths, symbols, and commit provenance.
- [x] Keep the audit documentation-only; no boot behavior, hardware, flashing, or NAND operations.

## M2.3 tasks

- [x] Reconstruct the four-bank source-defined VIC topology, setup, IRQ dispatch, EOI, masking, and FIQ paths.
- [x] Inventory active, conditional, and definition-only A4 IRQ assignments in `docs/platform/irq-map.csv`.
- [x] Audit timer/event register definitions, frequency assumptions, clock-gate dependencies, and shared-base conflicts.
- [x] Audit UART register layout, setup, clocking, RX/TX modes, console route, and board-evidence limits.
- [x] Add a cautious Linux IRQ/timer/UART driver compatibility matrix and update `docs/platform/mmio-map.csv`.
- [x] Record exact source symbols, source files, commits, and source-versus-hardware evidence distinctions.
- [x] Keep the milestone audit-only; no driver or boot behavior changes.
- [x] Run mocked-storage regression tests and two independent reproducible ARM builds.
- [x] Validate CSV structure and documentation whitespace.
- [x] Commit and push the M2.3 documentation as a documentation-only change.

## M2.4 tasks

- [x] Reconstruct source-defined PLL roots, clock mux/divider outputs, and gate behavior; classify source assumptions separately from hardware facts.
- [x] Inventory clock-table IDs and ATV2-compiled mux/divider initializer values in `docs/platform/clock-map.csv`.
- [x] Audit generic A4 power setup, PMU/I2C sequencing, reset paths, and subsystem clock/gate dependencies.
- [x] Compare source evidence with Linux CCF, reset-controller, regulator, and power-domain concepts.
- [x] Record source provenance, generic-A4 versus ATV2 evidence, and unresolved frequencies, aliases, pins, gates, rails, and reset semantics.
- [x] Update `docs/platform/mmio-map.csv` with clock/power and I2C mapping findings.
- [x] Run all existing mocked-storage regression tests.
- [x] Run two reproducible ARM builds and compare artifacts.
- [x] Validate CSV structure, source-commit references, and documentation whitespace.
- [x] Commit and push the documentation-only M2.4 audit.

## M2.5 tasks

- [x] Audit USB OTG/PHY, display and HDMI path, Ethernet MAC/PHY, GPIO/buttons, I2C, SPI, SDIO, wireless, audio, IR, MCU, DMA, and storage source selection.
- [x] Distinguish generic A4 sources, ATV2 compile-time paths, external product/teardown documentation, and unresolved controller identities.
- [x] Record exact source paths, symbols, and last-change commits in `docs/platform/peripherals.md` and `docs/platform/peripheral-map.csv`.
- [x] Add Linux driver candidates, dependencies, bring-up priorities, lifecycle risks, and a source-level dependency diagram.
- [x] Update MMIO, IRQ, and clock inventories where source findings justified clarification; correct the audio evidence in the research dossier.
- [x] Run all existing mocked-storage regression tests.
- [x] Run two reproducible ARM builds and compare ELF and flat-image outputs.
- [x] Validate CSV shapes, source paths, source commit IDs, and documentation whitespace.
- [x] Keep the milestone audit-only; do not activate USB, SDIO, MCU, NAND, or Linux handoff paths.

## M2.6 tasks

- [x] Read repository instructions, roadmap/progress, and existing platform audits.
- [x] Compare A4 source-described peripherals with upstream Linux ARM32 drivers and Device Tree bindings; distinguish driver existence from A4 compatibility.
- [x] Prioritize the interrupt controller, timer, UART, clocks, and pinctrl; assess USB, Ethernet, display, and SDIO candidates.
- [x] Record exact upstream stable revisions, source paths, SPDX license identifiers, A4 source provenance, adaptation needs, and new-driver requirements.
- [x] Recommend a supported Linux LTS series and document its support-window rationale.
- [x] Add the driver implementation dependency graph and unresolved prerequisite list.
- [x] Document FreeiBoot/Linux licensing constraints and per-file license review requirements.
- [x] Run all existing mocked-storage regressions; all five suites pass.
- [x] Run two independent reproducible ARM builds; ELF and flat-image outputs match.
- [x] Validate driver-map CSV shape and documentation whitespace.
- [x] Keep changes audit-only; do not implement drivers, alter boot behavior, access hardware, enable the legacy handoff, or perform NAND operations.

## M2.7 tasks

- [x] Read repository instructions, roadmap/progress, and all completed platform audits.
- [x] Add an offline host-side validator for synthetic physical/virtual regions, reservations, and ELF `PT_LOAD` metadata.
- [x] Keep physical addresses, virtual addresses, and per-image file offsets distinct; check bounds, overlaps, alignment, and checked integer ranges.
- [x] Reject hardware profiles and all non-synthetic, unknown, or unverified evidence by default; provide no bypass option.
- [x] Add valid and invalid synthetic fixtures, including unknown-evidence, overlap, and overflow examples.
- [x] Add automated coverage for ELF32/ELF64 parsing, bounds, alignment, reservation conflicts, malformed input, and machine-readable CLI results.
- [x] Document the input/report formats, synthetic-only safety boundary, limitations, and validator dependency graph.
- [x] Integrate the focused tests and valid synthetic example into the reproducible-build workflow.
- [x] Run all existing mocked-storage regressions and two independent reproducible ARM builds.
- [x] Keep firmware runtime behavior unchanged; do not access hardware, enable Linux handoff, flash, or perform NAND operations.

## M2.8 tasks

- [x] Critically review M2.1–M2.7 deliverables, cross-check inventories, and distinguish source claims from hardware evidence.
- [x] Verify recorded Linux stable revisions, representative upstream source/binding claims, SPDX terms, and FreeiBoot/Linux licensing constraints.
- [x] Review automatic storage initialization and DMA shutdown lifecycle risks without executing firmware or touching storage.
- [x] Independently review the validator; require at least one valid memory region and add negative/boundary tests.
- [x] Consolidate unresolved findings and source provenance; publish the dependency-based, measurable M3 plan and M3–M6 go/no-go gates.
- [x] Update the roadmap while keeping M3 implementation out of scope.
- [x] Run all 12 layout tests and five mocked-storage regression suites.
- [x] Run two independent clean ARM builds from `8d9f887`; ELF and flat-image artifacts match byte-for-byte.
- [x] Push the review and progress commits; verify all CI jobs for commit `accf09b`.
- [x] Preserve audit-only scope; no firmware runtime behavior, hardware, legacy handoff, flashing, or NAND operation.

## M2.9 tasks

- [x] Create a separate remediation branch from `15ea3dc7bc8a8c2f78c02a42020d24b7a6f7965b`.
- [x] Reject malformed JSON, duplicate keys, invalid UTF-8, and non-standard numeric constants with structured CLI reports.
- [x] Ensure invalid numeric values fail with field-specific machine-readable validation errors.
- [x] Add a separate host-side ARM32 ELF identity checker and synthetic acceptance/rejection fixtures.
- [x] Expand validator and artifact identity regression coverage; integrate both into CI and check each clean ARM build artifact.
- [x] Document unresolved firmware-runtime findings and their future resolution gates.
- [x] Record pinned CI dependencies as a mandatory M3.1 acceptance requirement.
- [x] Update roadmap and progress tracker; retain conditional software-only M3 scope and do not begin M3.
- [x] Run all layout, artifact, and mocked-storage tests and two independent ARM builds; verify ARM32 identity on both outputs.
- [x] Push the remediation branch and verify GitHub Actions on the remediation commit.
- [x] Preserve scope: no firmware runtime changes, boot handoff, physical hardware, or storage operations.

## M3.1 tasks

- [x] Re-evaluate the Linux 6.18 LTS recommendation against kernel.org's active release information; pin stable tag `v6.18.67` and peeled commit `18432203ad73e7a43af5a25973d8c8f0746a8121`.
- [x] Verify the Linux source archive SHA-256 against kernel.org's list and verify the detached OpenPGP signature with the published Greg Kroah-Hartman fingerprint.
- [x] Identify the Arm GNU 14.2.rel1 Linux-target `arm-none-linux-gnueabihf` and existing bare-metal `arm-none-eabi` toolchains with exact release metadata commits and archive checksums.
- [x] Pin SCons 4.8.1 by wheel hash; retain Python 3.14.4 and full-commit GitHub Actions pins.
- [x] Add a machine-readable provenance manifest, offline dependency verifier, and synthetic host-side regression tests.
- [x] Pin workflow-installed Ubuntu packages to dated `noble` snapshot `20261207T000000Z`; record the remaining mutable hosted-runner image limitation.
- [x] Document upstream evidence, verification procedures, Linux/FreeiBoot/toolchain licenses, redistribution constraints, and no-hardware/no-kernel-build boundaries.
- [x] Run new and existing regression tests, mocked-storage suites, and two independent reproducible ARM builds; record results.
- [x] Push the M3.1 branch and verify GitHub Actions on commit `6abfb617`.
  [Run 47806335791](https://github.com/Matt2454/FreeiBoot/actions/runs/47806335791)
  passed all jobs, including dependency tests, both clean ARM builds, storage
  regressions, and artifact comparison.

M3.1 local validation: 16 layout tests, 4 ARM32 identity tests, 10 dependency
verification tests, and all 5 mocked-storage suites pass. Two independent
compile-only ARM builds from `5964d80ce221d151f57e1c9e4b52439f67febbab`
matched: ELF SHA-256
`3226532ecca65e340340ecdbdc6551e21be28d9b02ab4387cbe69f51e1b2aa03`;
flat-image SHA-256
`fe23220d8c02d0dafb222ad786877d94a4750ff4256962c0a03c522b1f0d2fdc`.
The artifacts were built and inspected, never executed.

M3.1 completed without configuring or building Linux. M3.2's bounded generic
ARM32 compile and results are recorded below; no platform-specific kernel
work, Apple TV configuration, firmware execution, or boot handoff was started.

## M3.2 tasks

- [x] Create a separate branch from M3.1 base `e29b0944092493a754094ed424f842ae74368901`.
- [x] Re-download and verify the pinned Linux source archive, detached signature, signer fingerprint, and Linux-target compiler archive.
- [x] Add an `ARCH=arm` ARMv7 multiplatform config with no selected machine/platform, memory map, or peripheral.
- [x] Add a host-side build script with fixed Kbuild metadata, out-of-tree outputs, archive verification, platform-selection rejection, and M2.9 ELF identity inspection.
- [x] Document upstream configuration evidence, licenses, host dependencies, build procedure, measured output, and limitations in `docs/platform/minimal-arm32-kernel-build.md`.
- [x] Build two independent clean `vmlinux` outputs and compare configuration and artifact hashes.
- [x] Run all existing layout, artifact-identity, dependency-verification, and mocked-storage regressions plus new kernel build harness tests.
- [x] Push M3.2 changes and verify GitHub Actions; [run 47812301314](https://github.com/Matt2454/FreeiBoot/actions/runs/47812301314) passed all jobs on `dbf52ca`.
- [x] Preserve scope: no Apple TV configuration, DTB, zImage, initramfs, deployable payload, firmware execution, physical hardware, storage, or Linux handoff.

M3.2 local results: 16 layout tests, 4 artifact identity tests, 10 dependency
tests, 7 kernel-build harness tests, and all 5 mocked-storage suites pass.
Both clean Linux `vmlinux` builds pass the ARM32 identity checker and match at
1,944,184 bytes with SHA-256
`9ad76e5a942b03101e65875baf6d620c2b33b2d9637efe01b392fcca053dd5df`.
The generated ELF is ELF32 little-endian ARM `ET_EXEC`, EABI5, with entry
`0xc0008000`; that is a generic linked address, not an Apple TV physical load
address. The final clean replicas took 65.971 s and 65.000 s.
CI also passed both independent kernel builds at the same `vmlinux` size and
SHA-256. M3.3 subsequently identified ambient Rust compiler detection as the
source of the local-versus-CI effective config hash difference and now
overrides that unused probe. Final M3.3 CI confirms both independent CI
configs match local byte-for-byte. No binaries were committed.

## M3.3 tasks

- [x] Create a separate branch from M3.2 commit `bf8f63252e0aff29a76854f5b7d7081d2524e636`.
- [x] Add an explicitly synthetic DTS containing only `/` and `/chosen`, with a validation-only marker and no hardware description.
- [x] Pin DTC 1.7.0 and exact Ubuntu snapshot package/runtime versions and SHA-256 values; verify hashes against downloaded package archives.
- [x] Add deterministic FDT v17 compilation, a structural/scope validator, machine-readable results, and positive/negative tests.
- [x] Add two independent CI DTB builds and hash comparison; retain generated kernel `.config` files in CI reports for the outstanding configuration-hash investigation.
- [x] Trace the M3.2 config difference to Rust host-tool detection and explicitly disable the unused Rust probe for the generic ARM build.
- [x] Build two independent local DTBs and compare their hashes.
- [x] Run the complete regression and two ARM build replicas through CI on the final commit; [run 47818140473](https://github.com/Matt2454/FreeiBoot/actions/runs/47818140473) passed all jobs.
- [x] Preserve scope: no Apple TV nodes, addresses, interrupt mappings, peripheral definitions, firmware behavior, hardware, or boot handoff.

M3.3 local results: 16 layout, 4 artifact identity, 12 dependency, 8 kernel
harness, 10 DTB, and all 5 mocked-storage test suites pass. DTC package
`1.7.0-2build1`, `libfdt1` package
`1.7.0-2build1`, and `libyaml-0-2` package `0.2.5-1build1` were selected
from the pinned, signed Noble snapshot; downloaded package hashes match the
machine-readable provenance manifest. Ten positive/negative DTB tests pass.
Two independent 130-byte DTBs match at SHA-256
`a8792e0a620b43f39ca80e670b4962b76c58e82a547b9baed4b91d36b6764841`.
The machine-readable validator confirms FDT v17, only `/` and `/chosen`, no
reserved ranges, and `deployable: false`. See
[`synthetic-device-tree.md`](platform/synthetic-device-tree.md) for evidence
and limitations. CI run `47818140473` passed all 11 jobs. Both CI DTB
replicas match the same size and SHA-256; both generic ARM32 builds and both
firmware compile-only replicas also pass.

The M3.2 config diff contains only Rust version and Rust capability metadata:
local detected no `rustc`, while CI detected Rust 1.100.1/LLVM 23.1.5.
Pinned Linux source paths and symbols are recorded in
[`synthetic-device-tree.md`](platform/synthetic-device-tree.md). The generic
kernel build passes `RUSTC=/usr/bin/false` on every Kbuild command line; local
Kconfig again hashes to the M3.2 local value. Final CI confirms both
independent runner configs match local byte-for-byte at SHA-256
`e6a5cb5f870117204f0c09860ad81c359cbe813e63dcd5c30c28898cdce9023c`.

## M3.4 tasks

- [x] Add a deterministic raw `newc` CPIO builder and strict offline validator.
- [x] Verify exact entry contents, canonical metadata, and the final trailer.
- [x] Pass 12 focused tests, including independently generated byte-identical
  archives and negative cases for malformed headers, names, padding, metadata,
  payload, truncation, and appended bytes.
- [x] Extend the existing CI tests and ARM32 replica comparison; reuse the
  manifest-pinned Python runtime without new dependencies.

Two independent local builds produce a 520-byte archive with SHA-256
`2bce47ed1036b93cc1f186a0e49c61a3ac9334c8a100b6254ad7360e16d775c5`.
See [the M3.4 fixture report](platform/deterministic-initramfs.md) for entry
hashes, licensing, commands, and limitations, and the
[M3.4 workflow history](https://github.com/Matt2454/FreeiBoot/actions/workflows/atv2g-reproducible.yml?query=branch%3Aa4linux%2Fm3.4-deterministic-initramfs)
for replica and regression results. The fixture contains no executable or
device-specific content and is never executed. Package assembly starts in
M3.5.

## M3.5 tasks

- [x] Add an input preparation mode that verifies archives and exports the
  pinned Linux release public key for subsequent offline verification.
- [x] Build the three existing components from staged inputs in a clean
  workspace and independently inspect the resulting files.
- [x] Emit canonical provenance with sizes, SHA-256 hashes, dependency pins,
  observed tool identities, and licensing.
- [x] Add byte-for-byte package comparison and eight integration tests.
- [x] Integrate the package path and normalized manifest comparison into the
  existing independent CI replicas.

See [the M3.5 package guide](platform/reproducible-offline-artifact-package.md)
for offline commands, component identities, limitations, and the CI results
link. Physical layout and payload placement remain outside M3.5.

## M3.6 tasks

- [x] Verify the M3.5 artifact directory with the independent ELF, DTB, and
  CPIO validators and check the canonical manifest against package bytes and
  dependency pins.
- [x] Feed the three verified file lengths to the existing layout validator as
  reservations in fixed, invented regions.
- [x] Add eight integration tests covering deterministic reports, invalid
  provenance, corrupt metadata and files, overlap, overflow, unknown evidence,
  and the exact boundary of a test region.
- [x] Extend the existing CI builds with per-replica validation and
  byte-for-byte report comparison.

See [M3.6 package artifact layout](platform/layout-validator.md#m36-package-artifact-layout)
for the command, error codes, and limitations, and the
[M3.6 workflow history](https://github.com/Matt2454/FreeiBoot/actions/workflows/atv2g-reproducible.yml?query=branch%3Aa4linux%2Fm3.6-synthetic-artifact-layout-validation)
for CI results.

## M3.7 tasks

- [x] Review all six M3 component stages, dependency and licensing records,
  and the inherited CI evidence.
- [x] Require complete Python suite execution, verify installed DTC versions,
  and pin the allowed Ubuntu snapshot signer.
- [x] Add an M3.6 firmware source and host harness fingerprint checked before
  compile-only firmware and mocked-storage jobs.
- [x] Require both independent package replicas to match the reviewed
  artifact hashes, canonical provenance, and bound synthetic layout reports.
- [x] Publish a commit-bound CI summary and document remaining limitations
  and the software-only exit criteria.

The [M3 final review](platform/m3-final-review.md) defines the closeout gate.
The `m3-validation-summary.json` artifact records the exact tested commit.
[M3.7 workflow history](https://github.com/Matt2454/FreeiBoot/actions/workflows/atv2g-reproducible.yml?query=branch%3Aa4linux%2Fm3.7-final-ci-provenance-software-validation)

## Outstanding platform findings

- Source declares RAM at `0x40000000–0x50000000`; the physical base and usable/reserved extent remain unverified on Apple TV 2G.
- Multiple logical blocks declare the shared base `0xBF100000` with overlapping offsets; whether this is an undocumented shared register window or conflicting source definitions is unresolved.
- Heap upper bound, stack bounds, page-table/heap separation, inherited display-memory ownership, and the 1 GiB high-alias semantics remain unresolved. The current ATV2 display path does not allocate the framebuffer; the header's `0x4F700000` constant is unused in the A4 C path.
- MMIO addresses/register layouts, clock/timer rates, IRQ wiring, and UART availability are source claims only.
- A4 cDMA has no platform-wide shutdown implementation. USB OTG can enable DMA, but no USB/ACM module exit callback or platform shutdown call establishes quiescence.
- Cache/MMU/CP15 state is not established as a complete Linux handoff contract. XN semantics, vector selection, required transition barriers, and inherited SCTLR/ACTLR values remain unresolved.
- `kBootLinux` remains disabled for Apple TV 2G and returns `ENOTSUP`; the generic legacy path uses ATAGs and is not a DT handoff.
- USB OTG source inventory is now present in `docs/platform/mmio-map.csv`; peripheral behavior and ATV2 board wiring remain hardware-unverified.
- The VIC identity, bank/source topology, routing, write-one mask semantics, FIQ coverage, and Apple TV 2G IRQ wiring remain unverified. `interrupt_disable()` writes a cleared value to `VICINTENABLE` rather than using `VICINTENCLEAR`; whether this is a runtime defect depends on the unidentified VIC semantics.
- The source-defined watchdog IRQ `0x33` overlaps the conditional DMA channel-3 IRQ number. Button IRQs and SPI3/4 IRQs are definitions without A4 handler installation.
- Timer and PMGR/power definitions overlap at `0xBF100000`; the timebase/event timer frequency, event register semantics, IRQ 5 versus IRQ 6 alternative, and timer clock-gate state are unresolved.
- UART register layout resembles a Samsung-style UART but no exact IP match, UART pinmux, or Apple TV 2G-exposed port is established. UART0 console functionality is source behavior, not proof of an accessible physical console.
- A4 clock-gate definitions include collisions/inconsistencies: GPIO and SPI1 both name `0x2C`, I2C0 and SDIO both name `0x24`, and I2C setup uses `0x39–0x3B` while I2C headers declare different values.
- `CLOCK_BASE_HZ` is a source constant of 48 MHz while the fixed clock/timebase entry is 24 MHz; active PLL programming is disabled, so actual ATV2 reference and PLL rates are unknown. The source `FrequencyNand` accessor maps index 33, labelled `LPERF1`.
- `PMGR0_BASE`, `POWER`, and `TIMER` all name `0xBF100000` with overlapping offsets; active `power_setup()` is a no-op, and the intended shared-window or alias interpretation remains unresolved.
- PMU source setup uses I2C0, but active `I2CInit[0]` pins (SCL/SDA `0x904/0x903`) conflict with header macros (`0xB02/0xB03`); active I2C gate `0x39` also conflicts with the header's `0x24`. PMU LDO indices have no verified rail names or board consumer mapping.
- Reset evidence is limited to peripheral-local reset writes, a restricted clock-gate bit-31 pulse, and raw A4 reboot literals at `0xBF102020/24/2C`; no complete A4 Linux reset-controller or power-domain provider exists in the source reviewed.
- A4 `platform_shutdown()` leaves DMA shutdown and watchdog disable commented out and has no PMU/clock shutdown sequence. Actual power dependencies and safe shutdown ordering remain unknown.
- M1.3's documented storage and hardware limitations remain outstanding; mocked regression coverage does not validate media power-loss recovery or physical-device behavior.
- No A4 source identity or board route is established for the Apple TV 2G Ethernet MAC/PHY, HDMI transmitter/bridge, audio engine/optical transmitter, IR receiver, Wi-Fi host path, or Bluetooth transport. Product/teardown documentation establishes only external feature or component leads.
- The generic A4 SDIO host is not connected to an A4 WLAN client in the ATV2 source selection; `sdio_setup()` is explicit-command-only. Board card identity, reset/power sequence, and firmware remain unknown.
- ATV2's selected 720p display path returns before framebuffer setup. The product HDMI feature does not identify a working HDMI output route or transmitter in source.
- ATV2 selects a no-op audio implementation. The remote MCU code uses UART4 but its role is not documented; neither that code nor generic button GPIO reads establish IR support.
- `plat-a4/accel.c` has a source-intended LIS331DLH I2C client but is absent from the A4 target source list; no ATV2 accelerometer is established.
- `h2fmi_init` is registered with `MODULE_INIT` and its source path reads NAND chip IDs and invokes VFL/FTL detection. This audit did not execute firmware or any storage operation; the existing target lifecycle remains a storage-access risk.
- cDMA endpoint ownership remains undocumented; USB core DMA is distinct, SDIO SDMA/ADMA fields are unused by the current implementation, and platform DMA/USB shutdown remains unresolved.

## Validation status

| Check | Status |
| --- | --- |
| Required source documents read | Complete |
| Mocked-storage regression suite | Pass at `526af0e`: all five suites (`nand`, `hfs`, `lwvm`, `vsvfl`, `yaftl`); existing `auto_store` inline-declaration warnings remain |
| Reproducible ARM build | Pass: two independent builds at `526af0e` matched; ELF 361388 bytes, SHA-256 `2a8180bafb6043d0a52c44a03212bac414ef6ac567b9a6da1408715d94f5eac4`; flat image 300556 bytes, SHA-256 `23b2ae099c0fb43d13ce23328b5e8cbd4bdf67c2065cd6721cd6f27cbcff8616` |
| ELF structure and symbols | Pass: `scripts/build-atv2g.py` inspected entry, PT_LOADs, sections, symbols, and legacy handoff-symbol absence |
| MMIO CSV syntax/shape and documentation whitespace | Pass: all 21 records have 8 fields; `git diff --check` clean |
| M2.3 mocked-storage regression suite | Pass at `b19c5ca`: all five suites (`nand`, `hfs`, `lwvm`, `vsvfl`, `yaftl`); existing `auto_store` inline-declaration warnings remain |
| M2.3 reproducible ARM builds | Pass: two independent builds at `b19c5ca` matched; ELF 361388 bytes, SHA-256 `74ab11e895b71084ffe7e08aa577c8e9472e4f903b1fbc89fa0a321dae9b9457`; flat image 300556 bytes, SHA-256 `53a12f43a7cf6e9c811310dde9653ac3dcf67bcc0373090b986f7018b9b48a41` |
| M2.3 IRQ CSV shape and documentation whitespace | Pass: IRQ inventory 17 records/10 fields; MMIO inventory 21 records/8 fields; staged `git diff --check` clean |
| M2.4 mocked-storage regression suite | Pass at `827f839`: all five suites (`nand`, `hfs`, `lwvm`, `vsvfl`, `yaftl`); existing `auto_store` inline-declaration warnings remain |
| M2.4 reproducible ARM builds | Pass: two independent builds from base `827f839` matched; ELF 361388 bytes, SHA-256 `72f196225a9a23f978cad430246035a8d09ca90ed4eb9579a58e8d6c036ee42a`; flat image 300556 bytes, SHA-256 `221e9a71458eb18e975b19681da6f194a8e0d63d2be351d757a8a02d0dba84d2` |
| M2.4 clock/MMIO CSV shape, source provenance, and documentation whitespace | Pass: clock inventory 83 records/14 fields; MMIO inventory 21 records/8 fields; IRQ inventory 17 records/10 fields; source commit IDs exist; 50 derived clock rows match source initializer fields; `git diff --check` clean |
| M2.5 mocked-storage regression suite | Pass at `a486294`: all five suites (`nand`, `hfs`, `lwvm`, `vsvfl`, `yaftl`); existing `auto_store` inline-declaration warnings remain |
| M2.5 reproducible ARM builds | Pass: two independent builds from `a486294` matched; ELF 361388 bytes, SHA-256 `b438bc4ac7f45fd70fec24fcba67251c21b9cec444186a0d4229b4d4564f1d7c`; flat image 300556 bytes, SHA-256 `7e65d52a10a5c8e88f64fea1cebc098304d00daba768ba2e27c0a84927ef996a` |
| M2.5 peripheral/MMIO/IRQ/clock CSV shapes and provenance | Pass: peripheral inventory 19 records/12 fields; MMIO 21/8; IRQ 17/10; clock 83/14; source paths and commit IDs exist; `git diff --check` clean |
| M2.6 mocked-storage regression suite | Pass at `2ec668a`: all five suites (`nand`, `hfs`, `lwvm`, `vsvfl`, `yaftl`); existing `auto_store` inline-declaration warnings remain |
| M2.6 reproducible ARM builds | Pass: two independent clean builds from `2ec668a` matched; ELF 361388 bytes, SHA-256 `738986c4d6cf415ba23d9c53c683d428b04ca0e0be9f72c6e87d804abc4ff5f4`; flat image 300556 bytes, SHA-256 `fa8227e9dc58420afedebd183300190eba22678acefd79cf984fe12916f59fe1` |
| M2.6 Linux driver map and source provenance | Pass: 21 data rows, 10 columns; stable release commit IDs resolved; all candidate paths and recorded licenses pinned to Linux `v6.18.67` |
| M2.6 documentation whitespace | Pass: `git diff --check` clean |
| M2.7 synthetic layout validator | Pass at `c85488d`: all 10 focused tests, including synthetic ELF32/ELF64 and malformed-input cases |
| M2.7 mocked-storage regression suite | Pass at `c85488d`: all five suites (`nand`, `hfs`, `lwvm`, `vsvfl`, `yaftl`); existing `auto_store` inline-declaration warnings remain |
| M2.7 reproducible ARM builds | Pass: two independent builds from `c85488d` matched byte-for-byte; ELF 361388 bytes, SHA-256 `34fbd909c370fcd563e334c76b823cb92ee1111b561c6b38735eacaa5df28ef2`; flat image 300556 bytes, SHA-256 `8099f2fa2967eb16fa678fd2bfc61b5c70186d1f407046fcb8f2eed9791bc714` |
| M2.7 CI commands and whitespace | Pass locally: layout test suite and valid-example command; `git diff --check` clean |
| M2.8 layout validator | Pass at `8d9f887`: all 12 focused tests, including empty/window-only layouts, oversized integers, address-limit boundary, and truncated ELF |
| M2.8 mocked-storage regressions | Pass at `8d9f887`: all five suites (`nand`, `hfs`, `lwvm`, `vsvfl`, `yaftl`); existing `auto_store` inline-declaration warnings remain |
| M2.8 reproducible ARM builds | Pass: two independent clean builds from `8d9f887` matched byte-for-byte; ELF 361388 bytes, SHA-256 `cf5cb40b65b190de36992e9b88c67916fcc3c03fb5b39a22ef666f9a61f6f65b`; flat image 300556 bytes, SHA-256 `fc6661eaeea0ca364f1303b7bc91f70e6a25e96a28b9d009c2cad086c0fb3b69` |
| M2.8 review documentation, roadmap, and whitespace | Pass: review/provenance tables, local Markdown links, and `git diff --check` |
| M2.8 GitHub Actions | Pass: [run 47797256148](https://github.com/Matt2454/FreeiBoot/actions/runs/47797256148) on `accf09b`; layout tests, mocked-storage regressions, two clean ARM builds, and artifact checksum comparison all succeeded |
| M2.9 layout validator tests | Pass at `1b973db`: all 16 focused tests, including malformed JSON, duplicate keys, invalid encodings, oversized JSON integers, and invalid numeric values |
| M2.9 ARM32 artifact identity tests | Pass at `1b973db`: all 4 synthetic fixture tests; both built ELF replicas independently identified as ELF32 little-endian ARM EABI5 |
| M2.9 mocked-storage regressions | Pass at `1b973db`: all five suites (`nand`, `hfs`, `lwvm`, `vsvfl`, `yaftl`); existing `auto_store` inline-declaration warnings remain |
| M2.9 reproducible ARM builds | Pass: two independent clean builds from `1b973db` matched; ELF 361388 bytes, SHA-256 `d2fdac48488bb4f526904ad33267471c35b54534b8b7ea3bc94048031af31de9`; flat image 300556 bytes, SHA-256 `7ac2522b78c842bcf3c3eff190cd0c877fd2fd8021102c96bc09d5e017cf8dbd` |
| M2.9 documentation, links, and whitespace | Pass locally: updated roadmap, M3.1 dependency gates, runtime findings, local Markdown links, and `git diff --check` |
| M2.9 GitHub Actions | Pass: [run 47803158243](https://github.com/Matt2454/FreeiBoot/actions/runs/47803158243) on `018e6b5`; layout, artifact identity, mocked-storage, both clean ARM builds, artifact identity checks, and checksum comparison all succeeded |
| Physical hardware validation | Not performed; out of scope |
| Flashing/NAND operations | Not performed; prohibited for this milestone |

The first M2.1 test attempt was blocked by missing 32-bit runtime libraries.
The suite was rerun successfully during M2.2 in the current validation
environment; this does not change the audit-only scope or imply device testing.

## M2.2 disposition

M2.2 source-audit deliverables are complete. No boot behavior was modified.
Unresolved DMA shutdown, memory ownership, cache/MMU transition, vector, and
hardware-validation questions are carried forward.

## M2.3 disposition

The source-audit documents and inventories are complete. Regression tests,
two reproducible ARM builds, CSV validation, and staged whitespace checks pass.
No runtime source was modified. These findings are carried forward into M2.4.

## M2.4 disposition

The clock and power-management audit documents and inventories are complete.
Regression tests, two reproducible ARM builds, source-to-CSV validation, and
whitespace checks pass. No runtime source was modified. The documentation-only
commit and push complete this milestone; stop after M2.4.

## M2.5 disposition

The peripheral audit documents and inventories are complete. Regression tests,
two reproducible ARM builds, source-path/commit validation, CSV shape checks,
and whitespace checks pass. No runtime source was modified. No physical
hardware, flashing, NAND operation, or legacy Linux handoff was used.

## M2.6 disposition

The Linux driver compatibility report and machine-readable driver map are
complete. Linux 6.18.y is recommended for further software investigation;
the recommendation does not imply Apple TV 2G compatibility. All five
mocked-storage suites pass, two clean ARM builds match, the driver-map CSV
validates, and documentation whitespace is clean. No runtime source, driver,
device tree, or boot behavior was changed. No physical hardware, flashing,
NAND operation, or legacy Linux handoff was used. Stop after M2.6.

## M2.7 disposition

The offline synthetic layout validator, fixtures, tests, documentation, and
CI integration are complete. Unknown/unverified and hardware profiles are
rejected; the tool does not consume Apple TV 2G source constants as physical
memory facts. All ten layout tests and five existing mocked-storage suites
pass; two independent ARM builds from `c85488d` match. No firmware runtime
behavior changed, and no physical hardware, flashing, NAND operation, or
legacy Linux handoff was used. Synthetic validation does not resolve the
platform's unknown physical RAM map or establish hardware compatibility.

## M2.8 disposition

The final review, consolidated unresolved-findings register, dependency-based
M3 plan, milestone gates, and roadmap updates are complete. Independent review
also hardened the synthetic validator against empty or window-only layouts.
The 12 layout tests, five mocked-storage suites, and two independent ARM
builds pass; the build replicas match byte-for-byte. GitHub Actions run
`47797256148` also passed all jobs, including the independent-build checksum
comparison. These are software-only checks and do not resolve hardware
assumptions. M2.8 is complete; do not begin M3 implementation under this task.

## M2.9 disposition

The strict-input validator changes, synthetic ARM32 artifact identity checker,
firmware-runtime findings register, M3.1 CI dependency-pinning requirement,
roadmap updates, and expanded CI integration are complete. All 16 layout
tests, four artifact tests, five mocked-storage suites, and two independent
ARM builds pass; both ELF artifacts pass the independent identity checker.
The branch is pushed and GitHub Actions run `47803158243` passed every job,
including the new synthetic artifact suite and identity checks on both build
replicas. These checks do not imply hardware compatibility. M3 implementation
remains out of scope.
