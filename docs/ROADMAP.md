# A4Linux roadmap

This roadmap covers Milestones M2–M6. Hardware support is not implied by source-level evidence, mocked tests, builds, or generic emulation. The current development boundary is offline software analysis only; no physical-device, flashing, or NAND operation is in scope.

## M2 — Platform audit and final review

**Goal:** establish provenance-aware maps of memory and MMIO for Apple A4 and Apple TV 2G; document platform initialization, conflicts, assumptions, unknowns, driver candidates, and a synthetic-only layout validator; then critically review the complete milestone.

**Deliverables:** source inventory; `docs/platform/memory-map.md` and `mmio-map.csv`; startup/MMU, interrupt/timer/UART, clock/power, and peripheral audits; Linux compatibility map; offline synthetic RAM-layout validator and tests; host-side ARM32 artifact identity checker with synthetic fixtures; final review, unresolved runtime findings, and dependency-based M3 plan. Record source paths, symbols, and commits; distinguish source evidence, external documentation, inference, and unknowns. Hardware-verified findings remain none.

**Acceptance:** source-defined RAM, linker/heap/page-table/stack conventions, and register blocks are inventoried without promoting them to physical ATV2 facts; conflicts and unsupported assumptions remain explicit; driver licensing/revision references are checked; empty, malformed, duplicate-key, invalid-encoding, or unknown-evidence layouts fail with structured reports; ARM32 ELF identity checks use synthetic fixtures; mocked-storage tests and two reproducible ARM builds pass; all unresolved hardware and firmware-runtime blockers and future gates are recorded. M2 completion authorizes only the bounded M3 software-preparation plan, not a hardware handoff.

### M2.9 — Independent review remediation

**Goal:** remediate input-validation and artifact-identity findings from the independent static review, document outstanding runtime risks, and tighten the M3 entry requirements without beginning M3.

**Acceptance:** JSON input rejects duplicate keys, invalid UTF-8, malformed syntax, and non-standard numeric constants; invalid numbers yield machine-readable errors; a separate host-side checker identifies synthetic ARM32 ELF identity; CI covers new tests and checks both clean-build artifacts; firmware-runtime findings and gates are documented; CI dependency pinning is a mandatory M3.1 requirement. Runtime, boot, hardware, and storage behavior remain unchanged.

**Gate:** M3 remains conditional GO only for host-side software preparation after M2.9 tests and CI pass. M2.9 does not authorize hardware validation or firmware runtime changes.

## M3 — Kernel and Device Tree preparation

**Goal:** execute [`plans/m3-kernel-port.md`](plans/m3-kernel-port.md) to prepare a reproducible ARM32 kernel build, validation-only synthetic DTB, and deterministic in-memory initramfs without requiring persistent storage.

**M3 GO gate:** M2.8 review and M2.9 remediation CI are green; the plan and source/toolchain provenance are pinned. M3.1 must pin and enforce CI dependencies before any kernel build. Authorization is limited to host-side builds and synthetic static checks.

**Acceptance:** two independent kernel/DTB/initramfs builds match; static payload bounds and overlap checks pass and fail as expected on negative fixtures; CI verifies provenance and the existing safety regressions; no guessed ATV2 RAM/peripheral configuration is emitted; the legacy ATV2 handoff remains disabled. Generic QEMU, if ever separately approved, is not Apple A4 or Apple TV 2G hardware validation.

**M3.7 decision:** GO for software-only completion on the exact commit
with a successful CI exit gate and matching machine-readable evidence. See
[the M3 final review](platform/m3-final-review.md) for the recorded evidence,
criteria, and unresolved limitations.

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
| M2.9 | Conditional GO | Close independent-review findings; no firmware runtime, hardware, or storage access. |
| M3 | GO (software-only) | Close M3 after successful exact-commit CI. Scope is host-side builds, provenance, and synthetic static validation. |
| M4 | NO-GO | No actionable handoff or physical validation until evidence and authorization gates pass. |
| M5 | NO-GO | No ATV2-specific driver/node until exact device dependencies and licensing are established. |
| M6 | NO-GO | No device distribution, installation, update, or NAND capability. |
