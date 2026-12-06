# A4Linux progress

## Current milestone

**M2.2 — ARM Startup, MMU and Cache Audit: source-audit deliverables complete; mocked-storage tests and two reproducible ARM builds pass.**
Branch: `a4linux/m2-platform-audit`
M2.1 base: `8acbb07`
M2.2 base: `526af0e3548126237f701b49f1730cead048a79e`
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

## Outstanding platform findings

- Source declares RAM at `0x40000000–0x50000000`; the physical base and usable/reserved extent remain unverified on Apple TV 2G.
- Multiple logical blocks declare the shared base `0xBF100000` with overlapping offsets; whether this is an undocumented shared register window or conflicting source definitions is unresolved.
- Heap upper bound, stack bounds, page-table/heap separation, inherited display-memory ownership, and the 1 GiB high-alias semantics remain unresolved. The current ATV2 display path does not allocate the framebuffer; the header's `0x4F700000` constant is unused in the A4 C path.
- MMIO addresses/register layouts, clock/timer rates, IRQ wiring, and UART availability are source claims only.
- A4 cDMA has no platform-wide shutdown implementation. USB OTG can enable DMA, but no USB/ACM module exit callback or platform shutdown call establishes quiescence.
- Cache/MMU/CP15 state is not established as a complete Linux handoff contract. XN semantics, vector selection, required transition barriers, and inherited SCTLR/ACTLR values remain unresolved.
- `kBootLinux` remains disabled for Apple TV 2G and returns `ENOTSUP`; the generic legacy path uses ATAGs and is not a DT handoff.
- USB OTG source inventory is now present in `docs/platform/mmio-map.csv`; peripheral behavior and ATV2 board wiring remain hardware-unverified.
- M1.3's documented storage and hardware limitations remain outstanding; mocked regression coverage does not validate media power-loss recovery or physical-device behavior.

## Validation status

| Check | Status |
| --- | --- |
| Required source documents read | Complete |
| Mocked-storage regression suite | Pass at `526af0e`: all five suites (`nand`, `hfs`, `lwvm`, `vsvfl`, `yaftl`); existing `auto_store` inline-declaration warnings remain |
| Reproducible ARM build | Pass: two independent builds at `526af0e` matched; ELF 361388 bytes, SHA-256 `2a8180bafb6043d0a52c44a03212bac414ef6ac567b9a6da1408715d94f5eac4`; flat image 300556 bytes, SHA-256 `23b2ae099c0fb43d13ce23328b5e8cbd4bdf67c2065cd6721cd6f27cbcff8616` |
| ELF structure and symbols | Pass: `scripts/build-atv2g.py` inspected entry, PT_LOADs, sections, symbols, and legacy handoff-symbol absence |
| MMIO CSV syntax/shape and documentation whitespace | Pass: all 21 records have 8 fields; `git diff --check` clean |
| Physical hardware validation | Not performed; out of scope |
| Flashing/NAND operations | Not performed; prohibited for this milestone |

The first M2.1 test attempt was blocked by missing 32-bit runtime libraries.
The suite was rerun successfully during M2.2 in the current validation
environment; this does not change the audit-only scope or imply device testing.

## M2.2 disposition

M2.2 source-audit deliverables are complete. No boot behavior was modified.
Unresolved DMA shutdown, memory ownership, cache/MMU transition, vector, and
hardware-validation questions are carried forward; do not proceed beyond M2.2
under the current task.
