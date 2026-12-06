# Linux ARM32 boot contract comparison

## Scope and reference basis

This is a source-only comparison for the Apple TV 2G build at
`526af0e3548126237f701b49f1730cead048a79e`. The protocol requirements below
are taken from the Linux ARM boot protocol (`Documentation/arch/arm/booting.rst`)
as summarized in the checked-in
[research dossier](../research/a4linux-platform-research.md). This task used no
network retrieval and did not execute a handoff. No hardware state is verified.

The existing ATV2 `kBootLinux` action returns `ENOTSUP` before loading a
kernel. The comparison below describes source code for the generic legacy path
where relevant; it does not propose enabling that path.

## ARM32 entry contract summary

The protocol requirements relevant to this audit are:

- Enter the kernel in Supervisor (SVC) mode.
- Disable IRQ and FIQ.
- Leave the MMU disabled and data cache disabled; clean dirty data before
  disabling it. The transition must respect the architecture's required
  cache/TLB/barrier ordering.
- Stop DMA-capable devices so they cannot continue accessing memory during
  or after the handoff.
- Set `r0` to zero. The old machine-type value in `r1` is deprecated when
  booting with a device tree; `r2` must carry the physical address of the
  device-tree blob for a DT boot.
- Ensure the kernel image, DTB, initrd, firmware, page tables, stacks, and
  other live buffers do not overlap.

These requirements are not equivalent to an observed boot. ATV2's guarded
action remains disabled throughout M2.2.

## Existing source comparison

| Requirement | Source evidence | Assessment for the generic code | Apple TV 2G status |
| --- | --- | --- | --- |
| SVC mode | `ArmReset_zeroBSS` selects Supervisor mode during startup. The generic `boot_linux()` path does not explicitly switch to or validate SVC immediately before branching. | Startup's earlier mode selection is not a handoff-time guarantee, especially after task/module execution. | Not executed; `kBootLinux` returns `ENOTSUP`. |
| IRQ and FIQ disabled | Generic `boot_linux()` calls `EnterCriticalSection()` before module exit and platform shutdown. That helper masks both CPSR I and F bits. | A source path exists to mask CPU IRQ/FIQ, but no ATV2 handoff is active. Device interrupt sources are not comprehensively stopped by `platform_shutdown()`. | Not executed. |
| MMU disabled | `platform_shutdown()` calls `mmu_disable()` after cache shutdown; A4 code clears SCTLR.M. | Generic path intends to disable the MMU. The full architecture ordering and effect of inherited translation state are not proven. | Not executed. |
| D-cache clean and disabled | `arm_disable_caches()` calls data-cache clean/invalidate, invalidates I-cache, then clears SCTLR.I and SCTLR.C. | Source attempts cache maintenance and disables caches. No hardware observation or complete instruction-by-instruction protocol validation was performed. | Not executed. |
| DMA stopped | `plat-a4/cdma.c` has per-channel controls but no `dma_shutdown()` implementation; the platform call is commented out. USB `usb_start()` enables `GAHBCFG_DMAEN`; ACM may submit a bulk receive; no module exit invokes USB shutdown. | No source-proven global DMA quiescence. This is a material gap in any future handoff design. | Not executed; unresolved. |
| `r0=0` | Generic inline assembly executes `MOV R0, #0`. | Matches the protocol's `r0` convention in the old path. | Not executed. |
| `r1` / board identity | Generic inline assembly loads `mach_type` into `r1`. | This is the legacy machine-type convention; it is not a DT-based board-description path. | Not executed. |
| `r2` / boot parameters | Generic `boot_linux()` copies ATAG data to `0x100`, then passes `r2=0x100`. | This is an ATAG handoff, not a DTB handoff. `0x100` is not established as a safe ATV2 payload location and must not be reused as a DTB address. | Not executed. |
| Payload and memory ownership | Generic code computes kernel and initrd locations using old fixed conventions; source includes a warning that the path may overwrite OpeniBoot. Heap, stack, table, display, and DMA reservations are not solved together. | No overlap proof. | Not executed; memory map remains unresolved. |
| Vector base / remaining CPU state | Startup vectors are linked at `_start`; no VBAR or explicit high/low vector selection was found. The handoff does not establish a complete known CP15 baseline. | Remaining CPU state and exception-vector behavior are not established for a modern kernel entry. | Not executed. |

## Current guard and safety boundary

In the `CONFIG_ATV_2G` branch, the `kBootLinux` case prints that Linux boot is
unavailable and returns `ENOTSUP` before reaching the generic legacy
`boot_linux()` function. The reproducible ARM build also checks that the
Apple TV 2G ELF contains none of the legacy handoff symbols
`boot_linux`, `set_kernel`, or `set_ramdisk`.

M2.2 did not alter this behavior. Do not use the generic ATAG path as a
temporary test route. A future design needs a new, separately reviewed
DT-only handoff with verified memory reservations and explicit device
quiescence; that work is outside this audit.

## Unresolved gates before any future handoff implementation

1. Establish physical RAM placement, usable extent, carveouts, and ownership
   on the specific Apple TV 2G board. Existing source and build addresses do
   not prove physical placement.
2. Bound heap and stack use; reserve the page table and any live display,
   USB, cDMA, or loader buffers; prove non-overlap with kernel, DTB, and
   initrd.
3. Define and review a complete CPU transition: SVC mode, masked IRQ/FIQ,
   device interrupts stopped, DMA quiesced, cache clean/invalidate, TLB/MMU
   transition, required barriers, and final register state.
4. Keep USB and cDMA teardown explicit. Neither a clock gate nor the
   currently commented `dma_shutdown()` call is evidence that all in-flight
   bus masters have stopped.
5. Keep NAND and persistent storage out of the first RAM-only boot path.
6. Preserve the ATV2 `ENOTSUP` guard until a separate milestone authorizes a
   source-only implementation review; no physical validation is in scope
   here.

## Source provenance

| Source | Symbols / facts | Last relevant source commit |
| --- | --- | --- |
| `actions.c` | `boot_linux`, `kBootLinux`, ATV2 `ENOTSUP` guard, legacy registers/ATAG pointer | `3706916bd295b72c287c8bd4d9f8c91b7f4a9e26` |
| `arch-arm/entry.sx` | Reset mode/stack initialization and vector entries | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `arch-arm/asmhelpers.sx` | `EnterCriticalSection`, IRQ/FIQ masking, cache/MMU helpers | `e005a4b3936ea09f3f528eb40626db7e8b44632e` |
| `arch-arm/arm.c` | `arm_disable_caches` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `plat-a4/a4.c`, `plat-a4/mmu.c` | Platform shutdown and MMU disable | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `plat-a4/cdma.c` | A4 DMA channel lifecycle; no global shutdown implementation | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `usb-synopsys/usb.c`, `acm/acm.c` | OTG DMA enable, ACM startup, shutdown not registered for module exit | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `docs/research/a4linux-platform-research.md` | Offline record of Linux ARM32 boot requirements and rationale | `526af0e3548126237f701b49f1730cead048a79e` |
