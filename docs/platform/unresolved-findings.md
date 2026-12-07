# Consolidated unresolved platform findings

## Evidence boundary

This register consolidates blockers from the M2.1–M2.8 audits. Source paths
and symbols below establish what FreeiBoot assumes or does; they do not
establish Apple TV 2G silicon behavior. External product specifications and
teardown reports are documentary evidence only. **Hardware-verified findings:
none.**

M2.9 adds a focused source-level register for firmware lifecycle and runtime
risks in [`firmware-runtime-findings.md`](./firmware-runtime-findings.md).
Those findings remain unresolved; the separate register records their
evidence and future resolution gates.

Priority means a blocker to the named future work, not confidence that a
source-defined device exists. “Unblock evidence” describes what would be
required; it does not authorize hardware access. Physical validation,
flashing, NAND operations, and enabling the legacy handoff remain outside the
current project scope.

## Critical blockers

| ID | Finding and source basis | Blocks | Evidence required to unblock |
| --- | --- | --- | --- |
| U-01 | **Physical RAM and ownership unknown.** `plat-a4/includes/hardware/a4.h` defines a generic non-iPhone `[0x40000000, 0x50000000)` interval; `plat-a4/mmu.c::initialize_pagetable` also creates broad identity and high-alias mappings. Link addresses, source constants, and teardown capacity do not establish ATV2 physical placement, usable extent, carveouts, or ownership. | Any board memory node, DT `memory` value, payload placement, handoff, or hardware boot claim. | Authoritative ATV2-specific memory documentation or separately authorized, independently recorded board evidence covering base, extent, reserved ranges, aliases, and ownership. |
| U-02 | **Payload and firmware reservations are not bounded.** `malloc.c::sbrk` has no upper bound; `PageTable`, `GeneralStack`, exception stack, and possible inherited display/DMA buffers are not unified by a reservation system. | Handoff and payload-overlap proof. | Defined region/reservation ownership and static bounds for every live object; a validated layout must include all payloads and firmware reservations. The validator's synthetic pass is insufficient. |
| U-03 | **CPU entry state is incomplete.** `arch-arm/arm.c::arm_setup`, `plat-a4/mmu.c::mmu_setup/mmu_disable`, and `arch-arm/asmhelpers.sx` expose source operations but do not establish inherited SCTLR/ACTLR, XP/vector state, or a complete architecturally reviewed transition. | Any boot handoff. | Reviewed ARM32 entry procedure with explicit mode/masks, MMU/cache/TLB/barrier/vector state and evidence that source implements the procedure. No hardware test is authorized by this milestone. |
| U-04 | **DMA/interrupt quiescence is not guaranteed.** `plat-a4/cdma.c` has no global shutdown; `plat-a4/a4.c::platform_shutdown` comments out `dma_shutdown`; USB enables core DMA, and no registered ACM/USB exit sequence proves quiescence. | Any handoff, buffer reuse, or claim that Linux owns memory after transition. | Per-client stop/idle/acknowledge sequence, controller state checks and failure handling, plus a static lifecycle test proving every bus master is covered. |
| U-05 | **Automatic firmware startup can probe NAND.** `plat-a4/h2fmi.c::h2fmi_init` is `MODULE_INIT`; `init.c::init_modules` runs it through `openiboot.c::OpeniBootConsole`; its source path resets H2FMI, reads chip IDs, and calls VFL/FTL detection. | Running the existing firmware lifecycle in M3/M4 or using it as a kernel test launcher. | The M3 workflow must remain host-only and must not execute this firmware. Any future policy change requires an independent safety review; no NAND operation is allowed here. |
| U-06 | **Register map and subsystem aliasing unresolved.** `PMGR0_BASE`, `POWER`, and `TIMER` all name `0xBF100000` with overlapping offsets; additional raw writes and unnamed accesses exist. | Timer, clock, reset, power-domain and device-tree descriptions. | Authoritative, revision-specific register map resolving aliases, widths, access semantics and register ownership. Do not infer the interpretation from names or builds. |

## High-priority hardware and driver findings

| ID | Finding and source basis | Blocks | Evidence required to unblock |
| --- | --- | --- | --- |
| U-07 | **Clock, timer rate, and gate semantics unknown.** `plat-a4/clock.c` uses a fixed 24 MHz table entry and a separate 48 MHz PLL formula input; active PLL programming is disabled. `TIMER_CLOCKGATE=0x25` is unused by timer setup, and source gate IDs conflict. | Timekeeping, event timers, UART divisors, clock provider, and stable scheduling. | Reference frequency, active parent/rate, timer semantics, divider/gate/reset encodings, and safe programming sequence from authoritative ATV2/A4 documentation. |
| U-08 | **IRQ topology and semantics unknown.** `interrupt.h` only says “appears to be a PL192”; four source windows, cascade wiring, enable/clear semantics, vector behavior and IRQ/FIQ coverage are assumptions. Source code writes `VICINTENABLE` in `interrupt_disable`; watchdog `0x33` collides with DMA channel 3. | Linux irqchip, timer/UART interrupt use, and DT interrupt cells. | Exact controller/revision and topology, source numbering, cascade/parent lines, mask/ack/EOI behavior, and collision resolution. |
| U-09 | **Pinctrl/GPIO pad map absent.** `plat-a4/gpio.c` and `hardware/gpio.h` describe a generic software map; `NUM_GPIO`/arrays do not prove pad count. Active I2C0 pins `0x904/0x903` differ from header macros `0xB02/0xB03`. | UART console, I2C/PMU, SPI, SDIO, keys, and any board peripheral. | ATV2 pad inventory, mux/pull/drive encodings, active routes, and function ownership from authoritative board/SoC material. |
| U-10 | **UART compatibility and console route unknown.** The source layout resembles Samsung/S5L UART and Linux supports `apple,s5l-uart`, but exact IP generation, status clearing, divisor-slot use, clock, pinmux and exposed port are unverified. | Boot diagnostics and serial driver selection. | Exact IP match and a confirmed board-routed port plus register/clock/IRQ evidence. Register resemblance alone is not sufficient. |
| U-11 | **I2C/PMU identity and electrical configuration unknown.** `I2CInit[]` gate and pins conflict with header constants; PMU source address and LDO index do not map to verified board rail names/consumers. | Power sequencing, regulators, and devices behind I2C. | Exact I2C controller, pins/gate, PMU identity/address, LDO rail map, voltage constraints and sequencing from authoritative evidence. |
| U-12 | **USB IP, PHY, role, and connector integration unknown.** Synopsys naming and familiar registers do not establish DWC2 generation, role/capability, PHY, IRQ, DMA, or ATV2 route. | USB driver/DT and any use as a host/gadget or loader. | Core identification/capabilities, PHY integration, role wiring, clock/reset/power, IRQ, DMA and connector facts. |
| U-13 | **SDIO/WLAN path unknown.** Register offsets resemble SDHCI, but conformance is unproven; host setup is explicit-command-only and no A4 WLAN client is selected. | Wi-Fi or card access. | Host conformance plus card identity, board wiring, power/reset, clock/IRQ, firmware and supported Linux function driver. |
| U-14 | **Ethernet and display output chains are unidentified.** Product features do not identify a MAC/PHY/MDIO path or an HDMI transmitter/bridge/EDID route. The ATV2 720p display path returns before framebuffer setup. | Ethernet, DRM/KMS, HDMI, or `simpledrm` configuration. | Exact controller and bridge identities, interconnect/pin/clock/reset dependencies, IRQs, and owned framebuffer memory. |
| U-15 | **Other peripherals lack ATV2 paths.** Audio implementation selected for ATV2 is a no-op; IR decoder, Bluetooth transport, GPU and accelerometer attachment are unestablished. | Optional device nodes and their drivers. | Per-device identity and board route before adding any node or driver. Omit unknown nodes from M3. |

## Software and provenance findings

| ID | Finding | Required handling |
| --- | --- | --- |
| U-16 | The Linux LTS commit IDs and release-window claims were independently checked at the review date; they can become stale as new stable releases or EOL changes occur. | Re-resolve the exact tag and support schedule before each kernel-source pin. Pin immutable commits in build manifests. |
| U-17 | FreeiBoot is GPL-3.0 at the repository root with mixed file provenance; Linux source files have individual SPDX terms. | Record the exact source file, revision, SPDX expression, and origin for any reuse. Do not copy or mechanically port code without a compatible grant and rights review. This is not a legal determination. |
| U-18 | `scripts/validate-memory-layout.py` only proves internal consistency for synthetic input. Its M2.8 guard rejects empty/window-only configurations; the validator cannot elevate source or externally documented values into verified hardware facts. | Keep fixtures artificial. Do not add a hardware profile, use source-derived ATV2 values as authoritative memory, or describe a passing synthetic test as boot validation. |

## Source provenance

The following paths and symbols support the FreeiBoot source claims above.
Commits identify repository revisions, not hardware validation:

| Findings | Exact source path and symbol | Git commit |
| --- | --- | --- |
| U-01, U-02 | `plat-a4/includes/hardware/a4.h::RAMStart,RAMEnd,PageTable,HeapStart,GeneralStack`; `plat-a4/mmu.c::initialize_pagetable,mmu_map_section_range` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| U-02 | `malloc.c::sbrk` | `3706916bd295b72c287c8bd4d9f8c91b7f4a9e26` |
| U-03 | `arch-arm/arm.c::arm_setup,arm_disable_caches`; `plat-a4/mmu.c::mmu_setup,mmu_disable` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| U-03 | `arch-arm/asmhelpers.sx::EnterCriticalSection,CP15/cache/TLB helpers` | `e005a4b3936ea09f3f528eb40626db7e8b44632e` |
| U-04 | `plat-a4/cdma.c::dma_setup,dma_channel_activate,dma_cancel`; `plat-a4/a4.c::platform_shutdown`; `usb-synopsys/usb.c::usb_start,usb_shutdown`; `acm/acm.c::acm_start,acm_stop` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| U-05 | `plat-a4/h2fmi.c::h2fmi_init`; `init.c::init_modules`; `openiboot.c::OpeniBootConsole` | `8acbb07b66360205494a7e37aa5d65f7cd71171e` for H2FMI; `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` for init lifecycle |
| U-06, U-07 | `plat-a4/includes/hardware/clock.h::PMGR0_BASE,CLOCK_BASE_HZ`; `plat-a4/includes/hardware/power.h::POWER`; `plat-a4/includes/hardware/timer.h::TIMER,TIMER_CLOCKGATE`; `plat-a4/clock.c::clock_setup,clock_gate_switch`; `plat-a4/power.c::power_setup` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| U-08 | `plat-a4/includes/hardware/interrupt.h::VIC0-VIC3`; `plat-a4/interrupt.c::interrupt_setup,interrupt_disable`; `arch-arm/entry.sx::HandleIRQ,HandleFIQ` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| U-09, U-11 | `plat-a4/gpio.c::gpio_setup`; `plat-a4/includes/hardware/gpio.h`; `plat-a4/i2c.c::I2CInit,i2c_setup`; `plat-a4/includes/hardware/i2c.h`; `plat-a4/pmu.c::pmu_setup_ldo` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| U-10 | `plat-a4/includes/hardware/uart.h`; `plat-a4/uart.c::uart_setup,uart_set_baud_rate,uartIRQHandler` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| U-12 | `usb-synopsys/usb.c::usb_setup,usb_start,usb_shutdown`; `plat-a4/usbphy.c::usb_phy_init,usb_phy_shutdown`; `acm/acm.c::acm_start` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| U-13 | `plat-a4/sdio.c::sdio_setup,sdio_handle_interrupt`; `plat-a4/includes/hardware/sdio.h` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| U-14 | `plat-a4/clcd.c::displaypipe_init,createWindow`; `plat-a4/includes/hardware/clcd.h::DISPLAY_PIPE1,DISPLAYID,CLCD_FRAMEBUFFER` | `3706916bd295b72c287c8bd4d9f8c91b7f4a9e26` and `aa15a383a3ac1c667a26a40602858f5ac1bdcef8`, respectively |
| U-15 | `audiohw-null.c::audiohw_init,audiohw_play_pcm`; `plat-a4/mcu.c::mcu_init,cmd_mcu_setup`; `plat-a4/accel.c::accel_init` | `8acbb07b66360205494a7e37aa5d65f7cd71171e` for ATV2 audio/target selection; `3706916bd295b72c287c8bd4d9f8c91b7f4a9e26` for MCU; `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` for accelerometer |

## Current go/no-go summary

- **M3:** conditional **GO** for host-only kernel/DTB/initramfs build preparation
  and synthetic layout tests, with no deployable ATV2 memory/peripheral
  configuration and no firmware execution.
- **M4:** **NO-GO** for handoff design that encodes addresses or state until
  U-01–U-04 are resolved and a separate scope review approves the work.
- **M5:** **NO-GO** for ATV2-specific nodes/drivers until the relevant U-06–U-15
  evidence is resolved per peripheral and licensing is reviewed.
- **M6:** **NO-GO** until a separately approved, evidenced RAM-only path is
  established and storage/recovery/licensing gates are met. NAND remains
  excluded.
