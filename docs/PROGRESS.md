# A4Linux progress

## Current milestone

**M2.1 — Platform Memory Audit: source-audit deliverables complete; mocked test execution is blocked by missing local 32-bit runtime libraries.**
Branch: `a4linux/m2-platform-audit`
Expected base: `8acbb07`
Scope: offline source analysis and software-only validation. No hardware interaction, flashing, NAND operations, or legacy Linux handoff.

## Completed

- M1: reproducible Apple TV 2G compile-only build.
- M1.3: mocked-storage safety regression suite for NAND, HFS, LwVM, VSVFL, and YAFTL.
- M2.1 Task 0: development instructions, M2–M6 roadmap, progress tracking, and research dossier versioning.
- M2.1 Task 1 audit: source-classified memory map and MMIO CSV with conflict and provenance notes.

## M2.1 tasks

- [x] Audit Apple A4 and Apple TV 2G memory definitions and platform sources.
- [x] Publish provenance-aware `docs/platform/memory-map.md` and `docs/platform/mmio-map.csv`.
- [x] Identify conflicts, unsupported assumptions, and open questions; separate source evidence from hardware evidence.
- [ ] Complete mocked-storage regression tests; invocation was blocked before test execution by missing 32-bit runtime libraries.
- [x] Preserve and run two independent reproducible ARM builds; both matched.
- [x] Commit Task 0 and Task 1 separately; exclude generated binaries, logs, and temporary files.

## Outstanding platform findings

- Source declares RAM at `0x40000000–0x50000000`; the physical base and usable/reserved extent remain unverified on Apple TV 2G.
- Multiple logical blocks declare the shared base `0xBF100000` with overlapping offsets; whether this is an undocumented shared register window or conflicting source definitions is unresolved.
- Heap upper bound, framebuffer size/reservation, stack and page-table separation, and the 1 GiB high-alias semantics remain unresolved.
- MMIO addresses/register layouts, clock/timer rates, IRQ wiring, and UART availability are source claims only.
- DMA quiescence and cache/MMU handoff state are not established by this audit.
- M1.3's documented storage and hardware limitations remain outstanding; mocked regression coverage does not validate media power-loss recovery or physical-device behavior.

## Validation status

| Check | Status |
| --- | --- |
| Required source documents read | Complete |
| MMIO CSV syntax/shape and documentation whitespace | Pass |
| Mocked-storage regression suite | Blocked: `-m32` link lacks `Scrt1.o`, `crti.o`, and 32-bit UBSan/libgcc; offline dependency installation was not attempted |
| Reproducible ARM build | Pass: two clean builds at `3b7b690`; ELF SHA-256 `119d4776d28759e110f75de952a06de985e848b5be225ac4a77773285a19f658`; flat-image SHA-256 `8495cd2120bd6ba2d02a6f6412aedf66acc03222bae631db492d94fa9a4b1638` |
| Physical hardware validation | Not performed; out of scope |
| Flashing/NAND operations | Not performed; prohibited for this milestone |
