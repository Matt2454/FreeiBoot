# A4Linux roadmap

This roadmap covers Milestones M2–M6. Hardware support is not implied by source-level evidence, mocked tests, builds, or generic emulation. The current development boundary is offline software analysis only; no physical-device, flashing, or NAND operation is in scope.

## M2 — Platform audit and final review

**Goal:** establish provenance-aware maps of memory and MMIO for Apple A4 and Apple TV 2G; document platform initialization, conflicts, assumptions, unknowns, driver candidates, and a synthetic-only layout validator; then critically review the complete milestone.

**Deliverables:** source inventory; `docs/platform/memory-map.md` and `mmio-map.csv`; startup/MMU, interrupt/timer/UART, clock/power, and peripheral audits; Linux compatibility map; offline synthetic RAM-layout validator and tests; final review, unresolved findings, and dependency-based M3 plan. Record source paths, symbols, and commits; distinguish source evidence, external documentation, inference, and unknowns. Hardware-verified findings remain none.

**Acceptance:** source-defined RAM, linker/heap/page-table/stack conventions, and register blocks are inventoried without promoting them to physical ATV2 facts; conflicts and unsupported assumptions remain explicit; driver licensing/revision references are checked; empty or unknown-evidence layouts fail; mocked-storage tests and two reproducible ARM builds pass; all unresolved hardware blockers and future milestone gates are recorded. M2 completion authorizes only the bounded M3 software-preparation plan, not a hardware handoff.

## M3 — Kernel and Device Tree preparation

**Goal:** execute [`plans/m3-kernel-port.md`](plans/m3-kernel-port.md) to prepare a reproducible ARM32 kernel build, validation-only synthetic DTB, and deterministic in-memory initramfs without requiring persistent storage.

**M3 GO gate:** M2.8 review and CI are green; the plan and source/toolchain provenance are pinned. Authorization is limited to host-side builds and synthetic static checks.

**Acceptance:** two independent kernel/DTB/initramfs builds match; static payload bounds and overlap checks pass and fail as expected on negative fixtures; CI verifies provenance and the existing safety regressions; no guessed ATV2 RAM/peripheral configuration is emitted; the legacy ATV2 handoff remains disabled. Generic QEMU, if ever separately approved, is not Apple A4 or Apple TV 2G hardware validation.

## M4 — RAM-only first-boot design

**Goal:** design, but do not activate, a separately reviewed RAM-only handoff.

**NO-GO gate:** M3 completion alone is insufficient. Do not encode an ATV2 memory map or design an actionable handoff until physical RAM base/extent/reservations, live-buffer ownership, ARM32 entry state, IRQ cleanup, and complete DMA quiescence have authoritative evidence and receive a separate scope review. Physical validation is not authorized by this roadmap.

**Acceptance if later authorized:** separately reviewed DT-only design; machine-checked payload non-overlap against evidence-backed ranges; explicit CPU/cache/TLB/barrier and device stop sequence; NAND excluded; `ENOTSUP` remains until an independent implementation milestone approves any change. Any untested result is labelled a candidate, not supported hardware.

## M5 — Driver work

**Goal:** plan and implement drivers only after the platform evidence supports them. Suggested order is interrupt controller, timer/clocksource, UART/early console, clocks/reset, GPIO, USB, Ethernet, display, then board peripherals and wireless. Persistent storage, NAND, VFL, and YAFTL are last and require their own integrity and recovery gate.

**NO-GO gate:** no ATV2-specific driver or enabled DT node until the exact block, register semantics, IRQ, clock/reset/power, and board route are supported by authoritative evidence. A similar Linux driver or generic A4 source is insufficient. Each upstream source reuse requires pinned revision and per-file license review.

**Acceptance if later authorized:** every binding/driver uses evidence-backed properties; unknown devices remain absent/disabled; tests cover register/state behavior; no claim of ATV2 operation is made without separately authorized hardware evidence.

## M6 — Distribution

**Goal:** consider packaging, a minimal root filesystem, updates, and installation only after a separately authorized and evidenced hardware bring-up.

**NO-GO gate:** no packaging for device deployment, updater, installer, or storage access before a separately approved and evidenced RAM-only path exists. M2/M3 builds and mocks do not satisfy this gate.

**Acceptance if later authorized:** a RAM-only distribution path is established before persistent storage; every installer/update/NAND capability has its own reviewed integrity, power-loss, and recovery plan; storage remains disabled by default until separately approved.

## Milestone gate summary

| Milestone | Current decision | What that decision permits |
| --- | --- | --- |
| M2.8 | Review/CI gate | Close audit documentation and preserve open findings; no hardware inference. |
| M3 | Conditional GO | Host-only kernel, test-DTB, initramfs, and synthetic validation work under the bounded plan. |
| M4 | NO-GO | No actionable handoff or physical validation until evidence and authorization gates pass. |
| M5 | NO-GO | No ATV2-specific driver/node until exact device dependencies and licensing are established. |
| M6 | NO-GO | No device distribution, installation, update, or NAND capability. |
