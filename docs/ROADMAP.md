# A4Linux roadmap

This roadmap covers Milestones M2–M6. Hardware support is not implied by source-level evidence, mocked tests, builds, or generic emulation. The current development boundary is offline software analysis only; no physical-device, flashing, or NAND operation is in scope.

## M2 — Platform memory audit

**Goal:** establish provenance-aware maps of memory and MMIO for Apple A4 and Apple TV 2G, and document platform initialization, conflicts, assumptions, and unknowns.

**Deliverables:** source inventory, classified `docs/platform/memory-map.md`, `docs/platform/mmio-map.csv`, interrupt/timer/UART and clock/power audits, and a complete source-classified peripheral inventory. Record source paths, symbols, and commits; clearly distinguish source evidence from independently hardware-verified facts.

**Acceptance:** RAM ranges, firmware/linker/heap/page-table/stack conventions, and register blocks are extracted from source; conflicting A4-device definitions and unsupported Apple TV 2G assumptions are explicit; unresolved quantities stay unknown; mocked-storage tests pass; the reproducible ARM build is preserved.

## M3 — Kernel and Device Tree preparation

**Goal:** prepare a software-buildable ARM32 kernel, an initially minimal device tree, and an in-memory initramfs without requiring persistent storage.

**Acceptance:** kernel/DTB/initramfs builds and static layout checks pass; payload overlap is tested; any generic QEMU test is labeled as non-A4 hardware validation. New handoff work remains separate from the disabled legacy path.

## M4 — RAM-only first-boot design

**Goal:** design, but do not activate, a separately reviewed RAM-only handoff.

**Gate:** do not proceed to physical validation under the current scope. A future plan must establish the physical RAM map and Linux entry contract, prove payload non-overlap, audit IRQ/FIQ/DMA cleanup and ARM cache/TLB/barrier ordering, exclude NAND, and preserve the bootloader recovery path. Until observed on hardware under separately approved scope, describe any result as a candidate, not supported hardware.

## M5 — Driver work

**Goal:** plan and implement drivers only after the platform evidence supports them. Suggested order is interrupt controller, timer/clocksource, UART/early console, clocks/reset, GPIO, USB, Ethernet, display, then board peripherals and wireless. Persistent storage, NAND, VFL, and YAFTL are last and require their own integrity and recovery gate.

**Acceptance:** every binding and driver uses verified register/interrupt/clock properties; unverified nodes remain disabled or absent; no claim of Apple TV 2G operation is made without hardware evidence and explicit approval.

## M6 — Distribution

**Goal:** consider packaging, a minimal root filesystem, updates, and installation only after a separately authorized and evidenced hardware bring-up.

**Acceptance:** a RAM-only distribution path is established before persistent storage is considered. Any installer, update, or NAND capability receives its own reviewed safety and recovery plan; none is enabled by assumption.
