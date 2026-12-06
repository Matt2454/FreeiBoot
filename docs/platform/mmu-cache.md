# A4 MMU, cache, TLB, and DMA audit

## Scope and evidence

This is an offline audit of the Apple TV 2G source configuration at
`526af0e3548126237f701b49f1730cead048a79e`. CP15 operations, descriptors, and
addresses below describe source behavior only. No CPU register or peripheral
state was observed on physical hardware.

## CP15 and cache initialization

`platform_init()` calls `arm_setup()` before `mmu_setup()`. In the A4 build,
`arm_setup()`:

1. Cleans and invalidates the data cache and invalidates the instruction
   cache.
2. Clears SCTLR I-cache and D-cache enable bits.
3. Grants CP10/CP11 access and enables the VFP.
4. Invalidates the data and instruction caches again, then sets SCTLR I-cache
   and D-cache enable bits.
5. Clears strict-alignment checking, enables branch prediction, and sets the
   A4 auxiliary-control speculative-access bit.

The A4 path does not explicitly establish a known SCTLR baseline, clear the
MMU enable bit before this sequence, or verify incoming SCTLR/ACTLR state.
`arm_setup()` does not set or validate SCTLR.XP, despite page-table entries
including the source constant `MMU_EXECUTENEVER=0x10`. The interpretation of
that descriptor bit and effective execute-never behavior therefore depend on
the processor descriptor format/state and are unresolved by source inspection.

The ARM_A8 cache-wide operations use a hard-coded set/way loop with 64-byte
increments and fixed loop bounds rather than reading cache geometry. The
source records the operation it attempts; cache topology and correctness for
the target silicon are not hardware-verified here.

`arch-arm/asmhelpers.sx` provides CP15 accessors for SCTLR, ACTLR, DACR,
TTBR0, cache maintenance, TLB invalidation, and a DSB operation. Cache helpers
include line clean, invalidate, clean-and-invalidate, and whole-cache
set/way operations. The helper bodies do not provide a complete,
architecturally reviewed Linux handoff sequence by themselves.

## Page table and translation behavior

`plat-a4/mmu.c:mmu_setup()` points `CurrentPageTable` at the fixed
`PageTable` address, builds mappings, sets Domain 0 to manager access, writes
TTBR0, invalidates unlocked TLB entries, enables SCTLR.M, and invalidates the
TLB again.

The table uses 1 MiB section descriptors. `includes/mmu.h` defines section
size/mask, AP read-write, XN, cacheable, and bufferable fields. Each descriptor
written by `mmu_map_section()` is a section, AP read-write, XN-bit set,
optionally cacheable/bufferable; it then cleans the descriptor cache line and
invalidates the TLB. Domain 0 manager mode bypasses AP permission checks, so
the table is not a strong access-control boundary.

Mappings installed by `initialize_pagetable()`:

| Mapping | Source operation | Source-level assessment |
| --- | --- | --- |
| Broad identity | `MemoryStart=0` to `MemoryEnd=0xFFFFFFFF`, target `MemoryStart`, uncached/unbuffered | Maps the full 4 GiB address space in 1 MiB sections, including addresses that are not established as RAM. The wrap guard causes the final section at `0xFFF00000` to be mapped before stopping. |
| Declared RAM | `[0x40000000, 0x50000000)` to itself, cacheable and bufferable | Matches the default non-iPhone A4 header's 256 MiB source range; physical base, reservations, and attributes remain unverified. |
| AMC | `AMC0=[0x84000000,0x84400000)` to itself, cacheable and bufferable | Source-defined alias/window; hardware semantics and attributes are unresolved. |
| AMC higher alias | `[0x84C00000,0x85000000)` to `0x84000000`, uncached/unbuffered | Alias intent is in source; actual hardware/cache coherence is not established. |
| High alias | Source call starts at `0xC0000000` and uses `MemoryEnd=0xFFFFFFFF`, target `0x40000000`, uncached/unbuffered | The loop maps 1 GiB of virtual sections through `0xFFF00000`, targeting `0x40000000–0x7FF00000`. Only `0x40000000–0x4FFFFFFF` is within the source-declared ATV2 RAM range; the remaining alias target extent is unresolved. |

The actual first-level table is at `0x4FFF8000`. A 4096-entry, 32-bit section
table occupies 16 KiB; the source macro places it within a 32 KiB top-of-RAM
reservation. `CurrentPageTable` in ELF is only a pointer in BSS, not the table
storage.

`mmu_disable()` clears SCTLR.C and SCTLR.M. `platform_shutdown()` first calls
`arm_disable_caches()`, which cleans/invalidates data cache, invalidates the
instruction cache, and clears SCTLR.I and SCTLR.C, then calls `mmu_disable()`.
No explicit post-SCTLR-write ISB is present in these helpers; architecture-
required ordering and inherited translation state have not been independently
verified.

## Memory collision and ownership risks

| Region | Source fact | Risk / unresolved evidence |
| --- | --- | --- |
| Firmware | ELF entry/link text at `0x0`; `.bss` ends at `0x4960C` | Link address does not establish physical RAM at zero. Startup relocation and MIU assumptions have not been validated on the target. |
| Heap | `HeapStart=0x48000000`; `sbrk()` advances without a configured limit | No check prevents growth into top-of-RAM metadata, fixed page-table space, stack, or buffers. |
| Page table | `0x4FFF8000`, 32 KiB macro reservation | No allocator/linker reservation enforcement. |
| SVC stack | SP `0x4FFF7FFC`, below the page table | No maximum depth or bound prevents downward growth into other allocations. |
| Exception stack | 2 KiB at `[0x403B8,0x40BB8)` | Shared by four exception modes; no overflow or nesting limit. |
| ATV2 framebuffer | The selected `720p` entry has `unkn1=0xB`; current `displaypipe_init()` returns before `createWindow()`. The platform then skips framebuffer setup. | The source does not establish a new framebuffer allocation for this target. The A4 header's `CLCD_FRAMEBUFFER=0x4F700000` is not used in the A4 C sources. Previously configured display memory, if any, is unknown. |
| Generic display allocation | `createWindow()` would allocate `lineBytes*height` from the heap if reached | For selected ATV2 mode, it is not reached. Other A4 paths would consume unbounded heap. |
| DMA buffers | USB and cDMA sources use memory buffers/descriptors | Addressability, cache attributes, alignment, ownership, and stop-before-handoff conditions are not unified or proven. |

These are static ownership risks, not observed collisions. In particular,
neither the fixed framebuffer constant nor the Linux handoff's historical
addresses are a basis for a safe memory reservation.

## DMA shutdown and USB OTG

### A4 cDMA

`plat-a4/a4.c` initializes cDMA with `dma_setup()`. That function turns on the
DMA clock gate. `plat-a4/cdma.c` exposes per-channel activation and cancel
operations and disables a channel in completion/cancel paths, but defines no
platform-wide `dma_shutdown()`. `platform_shutdown()` contains a commented
call to `dma_shutdown()`; the A4 implementation is absent, so a global stop
cannot be inferred from that line.

Channel activity and buffer ownership are runtime-dependent. No source-level
inventory proves every DMA client has completed or cancelled its transfers
before the platform shutdown path.

### USB Synopsys OTG

The A4 build includes `usb-synopsys` and `acm`. The OTG block is source-defined
at `0x86100000`, with PHY at `0x86000000`; the A4 branch of the USB header
defines interrupt `0xD`, OTG clock gate `0x18`, PHY clock gate `0x1D`, and
turnaround value `0x5`. `usb_start()` sets `GAHBCFG_DMAEN`, and ACM submits a
bulk receive after USB enumeration.

`acm_start()` is a module initializer and calls `usb_setup()`. Ordinary module
initializers run in `OpenIBootConsole()`. There is no `MODULE_EXIT` registration
for ACM or the USB core, and `platform_shutdown()` does not call
`usb_shutdown()`. The USB shutdown function soft-disconnects and gates the
clocks, but the inspected body does not explicitly clear `GAHBCFG_DMAEN` or
disable the registered USB interrupt before gating. That is insufficient
source evidence for an ordered DMA/IRQ quiescence guarantee. Whether a USB
transfer is in flight depends on runtime enumeration/traffic and is unknown.

The OTG controller has been added to `docs/platform/mmio-map.csv` as
source-only and hardware-unverified. The register inventory is not a driver
validation or a claim that the ATV2 board exposes a working USB path.

## Risk assessment

| ID | Risk | Evidence and consequence | Status |
| --- | --- | --- | --- |
| MMU-1 | Unknown inherited SCTLR/MMU/cache state | `arm_setup()` toggles I/D cache and modifies ACTLR but does not establish a complete CPU baseline. | Unresolved |
| MMU-2 | XN semantics depend on XP/descriptor format | PTE section constants set bit `0x10`; no source write/validation of SCTLR.XP was found. | Unresolved; not a proven failure |
| MMU-3 | Broad identity map and oversized high alias | Mapping code covers addresses beyond source-declared RAM and grants Domain 0 manager access. | Unresolved |
| MMU-4 | Heap/stack/page-table ownership not enforced | Unbounded `sbrk()`, fixed top-of-RAM table, and unbounded SVC stack have no shared reservation checks. | High-priority static risk |
| MMU-5 | Display memory ownership is not represented | Current ATV2 display path returns before allocating a framebuffer; prior display/DMA memory is unknown. | Unresolved |
| MMU-6 | A4 cDMA has no global shutdown | Platform shutdown call is commented and no A4 `dma_shutdown()` implementation exists. | Shutdown guarantee absent |
| MMU-7 | USB DMA/IRQ quiescence is not wired to exit | USB can be DMA-enabled and ACM starts it; no exit callback calls its shutdown path. | Shutdown guarantee absent |
| MMU-8 | Translation/cache barrier ordering at handoff | Source cache helpers use DSB in selected paths, but the complete SCTLR/MMU transition has not been validated against ARM/Linux requirements. | Unresolved |
| MMU-9 | TLB and vector state are inherited/partially established | TLB is invalidated during setup; vector base selection is not explicitly programmed. | Unresolved |

No finding in this table is hardware-verified. No boot behavior was changed.

## Source provenance

| Source | Symbols / facts | Last relevant source commit |
| --- | --- | --- |
| `arch-arm/arm.c` | `arm_setup`, `arm_disable_caches` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `arch-arm/asmhelpers.sx` | SCTLR/ACTLR/DACR/TTBR0, TLB, cache, DSB helpers | `e005a4b3936ea09f3f528eb40626db7e8b44632e` |
| `includes/mmu.h` | Section size, AP, XN/cache/buffer descriptor bits | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `plat-a4/mmu.c` | `mmu_setup`, `initialize_pagetable`, `mmu_map_section_range`, enable/disable | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `plat-a4/includes/hardware/a4.h` | RAM, high-alias, and `PageTable` definitions | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `plat-a4/a4.c` | Platform setup and shutdown order | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `plat-a4/cdma.c`, `plat-a4/includes/cdma.h` | A4 cDMA API and lack of global shutdown | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `usb-synopsys/usb.c`, `usb-synopsys/includes/hardware/usb.h` | OTG registers, DMA enable, setup/shutdown | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `acm/acm.c`, `plat-a4/SConscript`, `openiboot.c`, `init.c` | ACM startup and module lifecycle | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `plat-a4/clcd.c`, `plat-a4/includes/hardware/clcd.h` | ATV2 display path and framebuffer constant/allocation | `3706916bd295b72c287c8bd4d9f8c91b7f4a9e26` / `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
