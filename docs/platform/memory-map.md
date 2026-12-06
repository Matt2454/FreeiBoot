# Apple A4 / Apple TV 2G memory audit

## Scope and evidence

This is an offline source audit of the Apple A4 platform code selected for Apple TV 2G. The audited source snapshot is commit `8acbb07b66360205494a7e37aa5d65f7cd71171e`. The platform definitions below originate in the imported OpeniBoot tree at `aa15a383a3ac1c667a26a40602858f5ac1bdcef8`, unless a later source commit is identified. No physical device was accessed and no memory address or register behavior was measured during this audit.

Evidence labels:

- **Source-verified:** the value or behavior is present in the named repository source at the cited revision. This verifies what the software assumes, not that the hardware implements it.
- **Externally documented:** a published vendor specification or teardown states the fact. This audit did not independently verify it on a device.
- **Hardware-verified here:** none. No physical hardware interaction was performed.
- **Inference / unknown:** a consequence or question that source alone does not establish. These must not be used as verified board data.

The required [research dossier](../research/a4linux-platform-research.md) records Apple’s published Apple TV 2G identification as A1378 / Apple A4, and cites a 2010 iFixit teardown reporting 256 MiB package RAM and 8 GB NAND. Those are external documentary claims, not measurements made for this milestone. Apple’s commercial specification does not supply the physical DRAM base, carveouts, or MMIO map. The target identity therefore does not validate any specific address in the source map.

## Source-derived memory regions

The Apple TV 2G target in `plat-a4/aTV2G.SConscript` selects `CONFIG_ATV_2G` and `MACH_ID=3594`, and does not define `CONFIG_IPHONE_4` or `SMALL`. For this target, the non-iPhone branch in `plat-a4/includes/hardware/a4.h` is selected.

| Region / value | Source-derived value for aTV2G | Classification and limitations |
| --- | --- | --- |
| Firmware link text / load convention | `OpenIBootLoad = 0x00000000`; link driver uses `-Ttext=0x0` | Source-verified build convention only. Not proof that physical DRAM starts at zero or that Linux can use this address. The entry assembly has a relocation/copy path around `_start`; its device-state assumptions are not validated here. |
| Broad identity map | `MemoryStart = 0x00000000`; `MemoryEnd = 0xFFFFFFFF` | Source-verified MMU arguments. The section loop maps 1 MiB sections while the section base is below the end value; it maps the section beginning at `0xFFF00000` and then stops after 32-bit wrap. This effectively maps the full 4 GiB in section granularity, although the end argument is not a clean inclusive/exclusive byte-range bound. The intended identity map must not be mistaken for available RAM. |
| RAM interval in the generic A4 header | `[RAMStart, RAMEnd) = [0x40000000, 0x50000000)` for non-iPhone targets | Source-verified 256 MiB interval. It matches the published teardown’s reported capacity, but the physical base and exact usable extent are not hardware-verified. |
| iPhone 4 alternative | `RAMEnd = 0x60000000` | Source-verified conditional 512 MiB interval, incompatible with the externally reported Apple TV 2G RAM capacity. This is a shared A4-family header, not the aTV2G branch. |
| “Large memory” marker | `LargeMemoryStart = 0x46000000` | Source-verified label, 96 MiB above `RAMStart`. Its purpose and board-level reservation status are not established in the header. |
| General heap start | `HeapStart = LargeMemoryStart + 0x02000000 = 0x48000000` | Source-verified default non-`SMALL` allocator start. `malloc.c:sbrk()` advances a pointer without checking a RAM limit or collision with framebuffer, stack, or page-table space. No safe maximum heap size is established. |
| Translation table | `PageTable = RAMEnd - 0x8000 = 0x4FFF8000` | Source-verified start; the header reserves the top 32 KiB of the selected 256 MiB range. `mmu.c` indexes the table by 1 MiB section number; runtime placement, full reservation ownership, and collision checks are not verified. |
| Supervisor/general stack | `GeneralStack = PageTable - 4 = 0x4FFF7FFC` | Source-verified initial stack pointer for this build configuration. The actual downward growth limit and separation from heap/other reservations are unspecified. |
| Exception stack | `ExceptionStack` follows an `ExceptionStackEnd` area reserved with `.rept 0x800` in `arch-arm/entry.sx` | Source-verified 2 KiB static area in the linked firmware image. The exception-mode stacks are initialized to the same label; its loaded physical address and adequacy are not hardware-verified. |
| Exception vectors | `ExceptionVector = MemoryStart = 0x00000000`; `_start` contains the vector branch/load entries | Source-verified convention. It does not prove that the vectors are mapped or usable at the expected address at a future Linux handoff. |
| Apple TV display/framebuffer path | aTV2G selects `DISPLAY_PIPE1` and `DISPLAYID=3`; the `720p` table entry has `unkn1=0xB`. `displaypipe_init()` returns `-1` for that value before `createWindow()`, and `platform_init()` only calls framebuffer setup after successful display initialization. | The audited ATV2 path does not establish a new framebuffer allocation. `CLCD_FRAMEBUFFER=0x4F700000` is a header constant that is not referenced by the A4 C implementation. Existing display memory or DMA state inherited from an earlier stage remains unknown. |
| AMC aperture and alias | `AMC0=[0x84000000,0x84400000)`; `AMC0Higher=[0x84C00000,0x85000000)` | Source-verified windows. `mmu.c` maps the second range onto `AMC0` with cacheability/bufferability disabled. Whether these windows or attributes match Apple TV 2G hardware is unknown. |
| High memory alias | `MemoryHigher=0xC0000000` through the `MemoryEnd` argument, translated starting at `RAMStart` | Source-verified MMU code intends a high alias. It maps far more virtual space than the source-declared 256 MiB RAM interval; the alias extent, wrap behavior, and intended use are unresolved. Do not treat all translated targets as installed DRAM. |
| Peripheral-port constant | `PeripheralPort=0x38000000` | Source-verified generic A4 header constant. The `ARM11` peripheral-remap setup is conditional and is not the Apple TV 2G `ARM_A8` path; no active ATV2 remap is established by this constant. |
| `SMALL` layout alternatives | `PageTable=(OpenIBootLoad+0x24000)` and `HeapStart=PageTable+0x4000` | Source-verified compile-time alternative, not selected by the Apple TV 2G target as configured in the checked SConscript. Do not combine this layout with the default layout. |

### Mapping behavior and placement hazards

`plat-a4/mmu.c:initialize_pagetable()` first maps the broad address range identity, maps the declared RAM interval cacheable/bufferable, maps the AMC window, then installs the high alias. The source does not prove these attributes are appropriate for a modern kernel or every A4 device. Its `MemoryEnd` parameter and section loop deserve separate boundary verification before any use as a physical map.

At startup, `arch-arm/entry.sx` writes the value `2` into the low two bits at raw address `0xBFC00000` under `CONFIG_A4`; the nearby comment calls this the MIU register and says it selects physical memory mode. `plat-a4/miu.c:miu_setup()` does not train DRAM or establish its capacity: it compares a power epoch value and returns an error on mismatch. The source does not specify the hardware meaning of the write beyond its comment.

The heap start, page-table, stack, linked firmware sections, and exception stack do not have a unified allocator or reservation table. Since the allocator’s `sbrk()` has no upper bound, source inspection cannot establish that heap growth avoids fixed top-of-RAM objects or runtime buffers. The selected ATV2 display path returns before allocating a new framebuffer; the source does not establish whether an earlier boot stage left an active display buffer or DMA reservation. No loader-segment, DMA-buffer, or boot-payload carveout is defined here as an Apple TV 2G-verified range.

The clock header defines `CLOCK_BASE_HZ=48000000`; the SDIO header defines nominal base/max frequencies of 51.3/51.9 MHz, while clock and timer code derive runtime values. These are source constants and algorithms, not clock measurements. CP15 system-register operations in `arch-arm/asmhelpers.sx` (SCTLR/ACTLR, DACR, TTBR0, TLB, cache operations, barriers) are CPU control registers rather than MMIO and are therefore not entries in `mmio-map.csv`.

## Platform lifecycle and handoff implications

`plat-a4/a4.c:platform_init()` calls, in order, `arm_setup()`, `mmu_setup()`, `tasks_setup()`, `miu_setup()`, power, clocks, interrupts, GPIO, timer/event, UART, I2C, DMA, SPI, AES, display, and PMU setup. This records the existing firmware dependency order; it is not a Linux initialization recipe.

`platform_shutdown()` calls cache shutdown and `mmu_disable()`, but leaves `dma_shutdown()` commented out and does not itself stop timers or disable the A4 VIC blocks. The A4 cDMA source has per-channel helpers but no platform-wide `dma_shutdown()` implementation. The linked USB/ACM modules can configure USB DMA, but neither registers an exit callback nor is shut down by `platform_shutdown()`. `mmu_disable()` clears control-register bits through the assembly helpers. None of these source paths is sufficient evidence of a safe modern Linux entry state. The Apple TV 2G `kBootLinux` action in `actions.c` returns `ENOTSUP` before loading a kernel; retain this guard.

## Conflicts, assumptions, and unresolved questions

1. **Physical RAM base and usable extent:** source says `0x40000000–0x50000000`; published teardown reports 256 MiB capacity, but no physical base or reserved ranges are hardware-verified here.
2. **Generic-family versus board-specific layout:** the iPhone 4 branch expands RAM to 512 MiB. The research dossier also describes an external iVM `hw/s5l8930.h` map using `0x40000000–0x60000000`; that map is not in this checkout, is described as iPad-associated, and has no audited commit in this repository. It is not evidence for Apple TV 2G.
3. **Heap bounds and collisions:** `HeapStart` is fixed at `0x48000000`; `sbrk()` has no bound. The selected ATV2 display path returns before framebuffer allocation, and the header's `CLCD_FRAMEBUFFER=0x4F700000` is unused in the A4 C sources. No source-level safety proof exists for heap, page-table, stack, runtime display memory, or DMA-buffer ownership and non-overlap.
4. **Page-table sizing / location:** `PageTable` reserves 32 KiB below `RAMEnd`, while the code indexes by section; no linker/runtime assertion checks the location or prevents other allocations from reaching it.
5. **High alias extent:** mapping from `0xC0000000` up to `MemoryEnd` translates a 1 GiB virtual interval, not merely the declared 256 MiB RAM interval. Alias semantics and intended upper bound are unknown.
6. **Address-space end arithmetic:** the section mapper uses a `< rangeEnd` comparison with `MemoryEnd=0xFFFFFFFF`, plus a wrap guard. Section granularity maps the top section, but the end value is not a clean aligned byte-range bound; retain the exact loop behavior in any future boundary analysis.
7. **MIU setup and reset state:** raw `0xBFC00000` programming and the `miu_setup()` epoch check do not document DRAM training, retained bootloader state, or per-board remap behavior.
8. **DMA and shutdown:** DMA is initialized during platform startup but its shutdown call is commented out; no A4 platform-wide `dma_shutdown()` implementation was found. USB OTG is linked and can enable DMA, while no USB/ACM exit callback is registered. Active channels, ownership, and safe quiescence cannot be inferred from this memory audit.
9. **Display reservation:** Apple TV 2G selects the second display pipe, but the selected `720p` path returns before allocating a framebuffer. The `0x4F700000` header constant is unused in the A4 C sources; inherited display memory, if any, remains unknown.
10. **Clock rates and hardware validation:** no MMIO address, register width/semantics, interrupt wiring, clock frequency, or memory alias in this report is hardware-verified by this task; source clock constants are not measurements.

## Provenance

The primary local source files and symbols are [plat-a4/includes/hardware/a4.h](../../plat-a4/includes/hardware/a4.h) (`MemoryStart`, `RAMStart`, `RAMEnd`, `LargeMemoryStart`, `MemoryHigher`, `PageTable`, `HeapStart`, `GeneralStack`, `AMC0`, `PeripheralPort`), [plat-a4/mmu.c](../../plat-a4/mmu.c) (`initialize_pagetable`, `mmu_map_section_range`), [arch-arm/entry.sx](../../arch-arm/entry.sx) (`_start`, `ArmReset`, `ExceptionStack`, `GeneralStack` use), [malloc.c](../../malloc.c) (`sbrk`), [plat-a4/includes/hardware/clcd.h](../../plat-a4/includes/hardware/clcd.h) (`CLCD_FRAMEBUFFER`, `DISPLAY_PIPE`, `DISPLAYID`), [plat-a4/a4.c](../../plat-a4/a4.c) (`platform_init`, `platform_shutdown`), [plat-a4/miu.c](../../plat-a4/miu.c) (`miu_setup`), and [actions.c](../../actions.c) (`kBootLinux` guard).

The A4 platform headers, `plat-a4` implementation files, `plat-a4/aTV2G.SConscript`, and `arch-arm/entry.sx` cited above were imported in commit `aa15a383a3ac1c667a26a40602858f5ac1bdcef8`. The `-Ttext=0x0` linker option in `scons/ARMEnvironment.SConscript` was last changed in `bc9c1cb63974bc21d742792cbe6623db941c5cf9`. [malloc.c](../../malloc.c) and [actions.c](../../actions.c) have relevant later changes in `3706916bd295b72c287c8bd4d9f8c91b7f4a9e26`. The current audited source snapshot is `8acbb07b66360205494a7e37aa5d65f7cd71171e`. The memory claims remain source claims regardless of commit provenance.
