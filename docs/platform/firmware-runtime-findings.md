# Outstanding firmware-runtime findings and gates

## Scope and evidence status

This register records source-level firmware lifecycle risks that remain
unresolved after M2.9 remediation. It does not report runtime execution or
hardware observations. The cited paths, symbols, and Git commits establish
what the source can do; none verifies Apple TV 2G hardware behavior.

M2.9 is audit and host-tool work only. It does not change firmware runtime
code, execute FreeiBoot, enable the Linux handoff, or access hardware or
storage.

## Findings

| Finding | Source evidence | Current risk | Future resolution gate |
| --- | --- | --- | --- |
| Automatic H2FMI/NAND initialization | `plat-a4/h2fmi.c::h2fmi_init` at `8acbb07b66360205494a7e37aa5d65f7cd71171e`; `init.c::init_modules` and `openiboot.c::OpeniBootConsole` at `aa15a383a3ac1c667a26a40602858f5ac1bdcef8`. The module initializer resets H2FMI, reads chip IDs, and enters VFL/FTL detection. | Ordinary firmware startup can touch storage without an explicit user storage command. This path was not executed in M2 or M2.9. | M3 is host-only and must not execute FreeiBoot or invoke its module lifecycle. Any future firmware runtime work needs a separately approved safety review and must keep NAND/H2FMI/VFL/YAFTL outside the initial Linux path. |
| cDMA lacks a proven global shutdown | `plat-a4/cdma.c::dma_setup,dma_channel_activate,dma_cancel` and `plat-a4/a4.c::platform_shutdown` at `aa15a383a3ac1c667a26a40602858f5ac1bdcef8`; the platform shutdown leaves the `dma_shutdown()` call commented out. | Active DMA channel ownership and a complete stop/idle/acknowledge sequence are not established. | Before any handoff or memory reuse, inventory every bus master and client, implement and review a bounded shutdown sequence, and test that all clients reach idle or fail closed. This requires a separate implementation milestone and authorization. |
| USB DMA may remain active | `usb-synopsys/usb.c::usb_start,usb_shutdown` and `acm/acm.c::acm_start,acm_stop` at `aa15a383a3ac1c667a26a40602858f5ac1bdcef8`. USB startup sets `GAHBCFG_DMAEN`; there is no registered exit path establishing that ACM/USB shutdown runs. | The existence of a shutdown function does not prove it is called or that DMA is quiescent at handoff. | Gate with cDMA shutdown: prove each USB client is stopped, controller idle is observed, interrupts are cleared safely, and DMA cannot restart. No change is in scope for M2.9. |
| Interrupt shutdown semantics are unknown | `plat-a4/interrupt.c::interrupt_disable` and `plat-a4/includes/hardware/interrupt.h::VICINTENABLE,VICINTENCLEAR` at `aa15a383a3ac1c667a26a40602858f5ac1bdcef8`. The function read-modify-writes `VICINTENABLE` with the selected bit cleared rather than writing `VICINTENCLEAR`; controller identity and register semantics remain unverified. | Source code alone cannot establish that all IRQ/FIQ sources are safely disabled. | Before any handoff, establish the exact controller and mask/clear/EOI behavior from authoritative evidence; then add reviewed state checks and tests. Do not infer semantics from PL192 resemblance. |
| Linux handoff remains disabled | `actions.c::kBootLinux` at `3706916bd295b72c287c8bd4d9f8c91b7f4a9e26` returns `ENOTSUP` for Apple TV 2G before the generic legacy path; that path is not a verified DT handoff. | There is no authorized or verified runtime transition to Linux. | Keep `ENOTSUP` and the legacy path unchanged through M2.9 and M3. Any later change requires a distinct milestone, evidence-backed memory/CPU/IRQ/DMA prerequisites, safety review, and explicit authorization. |

## Milestone gates

- **M3:** Host-side kernel/toolchain/DTB/initramfs preparation and synthetic
  checks only. CI may compile and statically inspect artifacts; it must not
  execute the FreeiBoot firmware or access device/storage interfaces.
- **M4 or later:** Runtime changes remain **NO-GO** until physical RAM
  ownership, CPU entry state, interrupt behavior, and complete DMA quiescence
  have authoritative evidence and a separate scope review. A passing build,
  synthetic ELF check, mocked test, or source audit is not sufficient.
- **Storage:** NAND/H2FMI/VFL/YAFTL are excluded from the initial Linux path.
  Any future storage work requires a separately approved integrity, power-loss,
  and recovery plan; it is not implied by any gate above.

These gates preserve the M2.8 conditional GO for bounded software-only M3;
they do not authorize firmware runtime work or physical validation.
