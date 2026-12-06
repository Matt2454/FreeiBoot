# A4Linux progress

## Current milestone

**M2.1 — Platform Memory Audit**
Branch: `a4linux/m2-platform-audit`
Expected base: `8acbb07`
Scope: offline source analysis and software-only validation. No hardware interaction, flashing, NAND operations, or legacy Linux handoff.

## Completed

- M1: reproducible Apple TV 2G compile-only build.
- M1.3: mocked-storage safety regression suite for NAND, HFS, LwVM, VSVFL, and YAFTL.
- M2.1 Task 0: development instructions, M2–M6 roadmap, progress tracking, and research dossier versioning.

## M2.1 tasks

- [ ] Audit Apple A4 and Apple TV 2G memory definitions and platform sources.
- [ ] Publish provenance-aware `docs/platform/memory-map.md` and `docs/platform/mmio-map.csv`.
- [ ] Identify conflicts, unsupported assumptions, and open questions; separate source evidence from hardware evidence.
- [ ] Run mocked-storage regression tests.
- [ ] Preserve and run the reproducible ARM build where dependencies permit.
- [ ] Commit Task 0 and Task 1 separately; exclude generated binaries, logs, and temporary files.

## Outstanding findings before M2.1 audit completion

- The source memory map and board-specific physical DRAM layout have not yet been reconciled.
- MMIO addresses and register layouts are source claims only unless independent Apple TV 2G hardware evidence is recorded.
- Timer/clock rates, IRQ wiring, UART availability, DMA quiescence, cache/MMU handoff state, and board-level memory carveouts remain unverified.
- M1.3's documented storage and hardware limitations remain outstanding; mocked regression coverage does not validate media power-loss recovery or physical-device behavior.

## Validation status

| Check | Status |
| --- | --- |
| Required source documents read | Complete |
| Mocked-storage regression suite | Pending M2.1 final validation |
| Reproducible ARM build | Pending M2.1 final validation |
| Physical hardware validation | Not performed; out of scope |
| Flashing/NAND operations | Not performed; prohibited for this milestone |
