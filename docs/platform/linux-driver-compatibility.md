# M2.6 — Linux driver compatibility audit

## Scope and evidence boundary

This is a documentation-only comparison of the FreeiBoot source snapshot
`2ec668a75d46b3e2b0e7088f2be70498e8cb5142` with upstream Linux ARM32 sources.
No driver, device tree, build configuration, or boot behavior was changed. No
physical hardware was accessed, no NAND operation was performed, and the
Apple TV 2G Linux handoff remains disabled.

The FreeiBoot platform sources describe generic A4 code selected by the
Apple TV 2G build. “Source-verified” means the repository contains that
definition or behavior; it does not confirm the silicon, address map, clock,
IRQ wiring, board route, or working peripheral. “Upstream support verified”
means the named Linux source and/or binding exists at the revision below;
that alone does not establish that the FreeiBoot block is compatible.

**Result:** no Apple TV 2G peripheral has a fully verified Linux driver match
from the available evidence. The strongest conditional matches are the ARM
PL192 VIC and Apple S5L UART support. USB DWC2 and SDHCI are architectural
leads only. Unknown IP and board-level dependencies must be resolved before a
Linux `compatible` is selected.

## Kernel revision and recommendation

The sources were compared against stable-tree point releases current on
2026-12-07. The hashes below are the peeled commit IDs for the corresponding
stable tags, not abbreviated hashes or hardware validation results.

| Stable LTS baseline | Exact upstream commit | Upstream projected EOL | Audit use |
| --- | --- | --- | --- |
| Linux 6.18.67 | `18432203ad73e7a43af5a25973d8c8f0746a8121` | December 2028 | **Recommended baseline**; newest LTS series at audit time, active stable maintenance, and the source revision used for the driver/binding map. |
| Linux 6.12.121 | `9d1a0a88d90ae4f45ec1a123b0a20ffd35ae54e4` | December 2028 | Suitable fallback/comparison baseline. It has the same projected support horizon; no A4-specific compatibility advantage was established. |
| Linux 6.6.164 | `5988c32aec6c8c13172e7cbec889a6f68e1baf6c` | December 2027 | Still an LTS option, but has a shorter remaining upstream support window. |

Use **Linux 6.18.y** for subsequent software investigation and pin the exact
stable commit used by each build. It is the newest maintained LTS line and
has the same current projected EOL as 6.12. The recommendation is a
maintenance choice, not a claim that 6.18 supports Apple TV 2G. Linux 6.12.y
remains a reasonable fallback if an independently verified dependency
requires it. Older 5.10/5.15 lines are poor new baselines at this date because
their upstream LTS windows are ending in December 2026.

Kernel.org describes 6.18 and 6.12 as longterm releases projected through
December 2028, and 6.6/6.1 through December 2027. These dates are projections
and may change. The comparison does not build a Linux kernel or DTB; ARM32
configuration, compiler support, and bootability on A4 remain untested.

## Prioritized compatibility findings

| Priority | Block | Upstream support and binding | Assessment and required work |
| --- | --- | --- | --- |
| P0 | Interrupt controller | `drivers/irqchip/irq-vic.c`; `Documentation/devicetree/bindings/interrupt-controller/arm,vic.yaml`. Linux registers `arm,pl192-vic`; the binding permits PL190, PL192, and Versatile VIC compatibles. | **Conditional reuse, not verified compatibility.** The A4 header says the block “appears to be a PL192”; its software model has four 32-source windows (128 software IRQs), while physical controller count, cascade/output topology, and semantics are unknown. Verify exact IP/revision, bank topology, source masks, IRQ/FIQ behavior, acknowledgement, and whether Linux's controller model represents the four windows. Otherwise write an A4 irqchip driver and binding. |
| P0 | Clocks, reset, and power | Linux Common Clock Framework (`drivers/clk/clk.c`, `include/linux/clk-provider.h`); reset and regulator frameworks. No A4 provider/binding identified. | **Framework reusable; provider required.** A4 source has PLL/mux/divider/gate operations but conflicting register aliases, disabled PLL programming, inconsistent IDs, and unverified rates. Establish the register map, parent tree, field encodings, gate/reset semantics, reference rates, and PMU rails before implementing providers. Do not reuse a Samsung clock provider from naming or register resemblance. |
| P0 | Pinctrl and GPIO | Linux pinctrl/gpiolib frameworks; Samsung implementation candidate `drivers/pinctrl/samsung/pinctrl-samsung.c`. No A4-compatible binding or exact matching Linux controller identified. | **New SoC pinctrl/GPIO driver likely.** A4 sources provide GPIO and GPIO interrupt operations, but pin count, mux/pull encodings, numbering, and Apple TV 2G pad routes are unknown. Samsung pinctrl is not a match merely because other A4 blocks resemble Samsung IP. |
| P0 | Timer / clocksource / clockevent | Linux clocksource/clockevent frameworks (`drivers/clocksource/`, `include/linux/clocksource.h`, `include/linux/clockchips.h`). No matching IP-specific driver or binding identified. | **New timer driver likely.** A4 source uses separate raw timebase and event-count registers, a source-assumed 24 MHz rate, IRQ `0x06`, and an unresolved shared `0xBF100000` window. Verify counter width/rollover, event semantics, frequency, gate, IRQ acknowledgement, and shutdown. A generic ARM timer driver is not established by this source. |
| P0 | UART / early console | `drivers/tty/serial/samsung_tty.c`; `Documentation/devicetree/bindings/serial/samsung_uart.yaml`. Linux supports the `apple,s5l-uart` compatible and an early console. | **Strong conditional reuse candidate.** A4's `ULCON` through `UDIVSLOT` offsets match the Samsung/S5L-style register map, and this Linux driver explicitly supports Apple S5L UARTs. However, the A4 source does not identify its exact UART IP or establish that it is the IP described by this compatible. Confirm status/error clearing, divisor-slot behavior, FIFO layout, clock selection, IRQ handling, and board pin/port before using the existing driver or compatible. Otherwise adapt or write a UART driver. |
| P1 | I2C / PMU | Linux I2C core (`drivers/i2c/i2c-core-base.c`); comparison candidate `drivers/i2c/busses/i2c-s3c2410.c` and `Documentation/devicetree/bindings/i2c/samsung,s3c2410-i2c.yaml`. | **New controller driver likely; reuse I2C core.** The Samsung S3C driver is not a verified match: its register definitions include `IICSTAT` at `+0x04`, while the A4 header declares no register at that offset and instead uses `+0x00`, `+0x08`, `+0x0C`, `+0x10`, `+0x14`, `+0x18`, `+0x20`, and `+0x24`. A4 also has active pin/gate conflicts. Resolve exact controller semantics, pinmux, gate, IRQ, bus devices, and PMU identity before adding DT nodes or regulator consumers. |
| P1 | USB OTG and PHY | Candidate `drivers/usb/dwc2/` and `Documentation/devicetree/bindings/usb/dwc2.yaml`; Linux USB gadget/host frameworks. | **Conditional DWC2 reuse only.** FreeiBoot calls the core Synopsys-derived and uses familiar OTG register names, but does not establish a DWC2 generation, role, core ID, PHY integration, or capability match. Confirm core identity, role, DMA behavior, PHY and clocks/resets; otherwise a different controller/PHY implementation is required. The FreeiBoot ACM device role is not evidence that the board's Linux role is known. |
| P1 | Memory and handoff prerequisites | ARM32 Linux boot protocol; no driver/binding. See `linux-boot-requirements.md` and `memory-map.md`. | **Blocking platform prerequisites.** Physical RAM placement/reservations, CPU cache/MMU state, DMA quiescence, interrupt state, and a DT-only entry contract remain unverified. These are not solved by selecting a kernel or reusing an individual driver. The existing Apple TV 2G `ENOTSUP` guard must remain. |
| P2 | SDIO host / Wi-Fi | Linux SDHCI core `drivers/mmc/host/sdhci.c`, platform helper `drivers/mmc/host/sdhci-pltfm.c`, and generic `Documentation/devicetree/bindings/mmc/mmc-controller.yaml`; a Wi-Fi function driver is separate. | **SDHCI is a conditional candidate, not a match.** A4 offsets resemble common SDHCI registers, but register width/access, capability registers, clocking, reset, status/interrupt behavior, and DMA mode are not validated. Existing A4 code does not use its declared SDMA/ADMA fields. Reuse SDHCI only after full conformance; otherwise add a host driver. The card, board connection, power/reset sequence, firmware, and supported WLAN function are unknown. |
| P2 | Ethernet MAC/PHY | Linux netdev core (`net/core/dev.c`) and PHY framework (`drivers/net/phy/phy_device.c`); no A4 MAC, PHY, MDIO driver, or binding identified. | **Controller implementation required after identification.** The product-level 10/100 Ethernet feature does not identify a MAC, PHY, bus, clock, reset, IRQ, or source path. Do not select a generic MAC driver based on product capability. |
| P2 | Display pipe / CLCD / HDMI | Linux DRM/KMS core (`drivers/gpu/drm/drm_drv.c`); no exact A4 display-controller or HDMI transmitter driver/binding identified. | **New DRM driver or exact compatible upstream driver, unresolved.** A4's ATV2 720p source path exits before framebuffer allocation. No HDMI transmitter, EDID/DDC route, memory ownership, or initialized display output is established. `simpledrm` is not a substitute without a valid inherited framebuffer and reserved-memory contract. |
| P2 | cDMA | Linux DMAEngine core (`drivers/dma/dmaengine.c`); no matching A4 provider identified. USB core DMA is separate. | **New DMAEngine provider only after ownership is known.** A4 has a fixed endpoint table and 32 software channels without a verified request-line map, buffer/cache contract, or platform-wide shutdown. Keep NAND/H2FMI outside the first Linux path. |
| P2 | SPI | Linux SPI core (`drivers/spi/spi.c`) and controller-driver framework. No exact A4 controller match or compatible identified. | **New controller driver likely.** A4 initializes SPI0–2 only; controller identity, register semantics, pinmux, clocks, and ATV2 clients are unresolved. |
| P3 | Buttons / IR | Linux input core (`drivers/input/input.c`), gpio-keys, and rc-core (`drivers/media/rc/rc-main.c`). No ATV2 input-controller binding identified. | **Framework reuse only.** Generic A4 button macros and active-low GPIO reads do not identify Apple TV 2G buttons, IR receiver, decoder, protocol, pins, or IRQs. |
| P3 | Audio / optical audio | Linux ASoC core (`sound/soc/soc-core.c`); no A4 audio engine/codec/transmitter driver identified. | **New component driver(s) after identity is known.** ATV2 selects `audiohw-null.c`; the generic audio clock label does not prove a hardware audio consumer or route. |
| P3 | Bluetooth | Linux HCI core (`net/bluetooth/hci_core.c`); no A4 transport/driver identified. | **No driver selection possible.** A teardown/module lead does not establish whether the radio is attached by UART or SDIO, nor firmware, enable line, clock, or IRQ. |
| P4 | MIPI DSI | Linux DRM MIPI-DSI core (`drivers/gpu/drm/drm_mipi_dsi.c`); no A4-matched host driver/binding identified. | **Not an ATV2 path established by source.** The target display path returns before the generic MIPI initialization call. A generic A4 source file is not proof of board connectivity. |
| P4 | MCU serial protocol | Linux serial core can provide a transport; no matching device/protocol driver identified. | **Custom protocol client only after identification.** The ATV2 source's explicit UART4 command path does not document the external MCU role. |
| P4 | H2FMI / NAND / VFL / YAFTL | Linux MTD/NAND frameworks exist, but no A4 NAND IP driver or verified binding identified. | **Separate safety and driver project; excluded from first boot.** The existing firmware module initializer can probe NAND. Linux reuse of FreeiBoot's VFL/YAFTL is not implied. No NAND path was run for this audit. |
| P4 | Accelerometer | Linux IIO framework and possible LIS331DLH family driver; no ATV2 binding or selected FreeiBoot client. | **Unconfirmed device lead.** `plat-a4/accel.c` is omitted from the A4 source list; neither its I2C bus nor the physical component is established for ATV2. |
| P5 | GPU | Linux DRM core (`drivers/gpu/drm/drm_drv.c`); no A4 GPU identity, firmware interface, or driver identified. | **No candidate.** Historical SoC-family association does not establish the ATV2 GPU or a usable driver. |

The machine-readable row inventory, including exact source paths, revision,
license, evidence class, and required action, is in
[linux-driver-map.csv](linux-driver-map.csv).

## Implementation dependency graph

Solid arrows are prerequisite relationships inferred from Linux integration
requirements. They are not verified Apple TV 2G hardware connections. Dashed
arrows indicate optional or still-unidentified devices.

```mermaid
flowchart TD
    EVID["Board/IP identification + authoritative register map<br/>BLOCKER: not available"]
    MEM["Verified RAM reservations + ARM32 entry contract<br/>BLOCKER: source-only; handoff disabled"]
    EVID --> VIC["IRQ topology + irqchip DT node"]
    EVID --> CCF["Clock/reset/power providers + DT descriptions"]
    EVID --> PIN["Pinctrl/GPIO provider + pad map"]
    EVID --> UARTID["Confirm A4 UART IP and board-routed port"]
    VIC --> TIMER["Clocksource/clockevent driver"]
    CCF --> TIMER
    CCF --> UART["Samsung/S5L reuse if exact match; otherwise UART driver"]
    PIN --> UART
    VIC --> UART
    CCF --> I2C["I2C host driver + verified PMU client"]
    PIN --> I2C
    VIC --> I2C
    CCF --> SPI["SPI host driver"]
    PIN --> SPI
    VIC --> SPI
    CCF --> USBPHY["PHY/clock/reset integration"]
    VIC --> USB["DWC2 candidate + gadget/host role"]
    USBPHY --> USB
    MEM --> USB
    CCF --> SDIO["SDHCI candidate or new MMC host"]
    PIN --> SDIO
    VIC --> SDIO
    I2C -. "only if confirmed board power/reset device" .-> SDIO
    EVID -. "MAC/PHY identity + MDIO route" .-> ETH["Ethernet netdev/PHY"]
    EVID -. "display IP + transmitter/connector" .-> DISP["DRM/KMS + memory reservation"]
    CCF -.-> DISP
    PIN -.-> DISP
    MEM --> DISP
    SDIO -. "only if exact WLAN module, firmware, and power path" .-> WIFI["Wi-Fi function driver"]
```

### Suggested future order (not implementation authorization)

1. Resolve board identity, physical RAM/DT reservations, exact IP revisions,
   MMIO aliases, IRQ topology, and board routes. Keep all unknown nodes absent
   or disabled.
2. Establish clock/reset/power and pinctrl/GPIO semantics alongside a verified
   irqchip model; these are cross-cutting dependencies, not safe guesses from
   source names.
3. Validate one routed UART and its clock/pin configuration for diagnostics.
   Only then decide whether Linux's `apple,s5l-uart` implementation applies.
4. Implement a clocksource/clockevent driver after frequency, IRQ, register,
   and clock-gate semantics are established.
5. Add I2C/PMU, then USB or SDIO only after their board-level PHY, role, power,
   reset, and DMA dependencies are known.
6. Treat Ethernet, display/HDMI, audio, wireless, GPU, and storage as separate
   identification and driver efforts. Keep NAND/VFL/YAFTL out of initial
   RAM-only boot work.

## Licensing boundary

The repository's top-level [LICENSE.txt](../../LICENSE.txt) contains the GNU
GPL version 3 text. Source headers are not uniform: for example, `util.c`
declares GPL version 3-or-later, while
`plat-s5l8900/wm8958.c` declares GPL version 2-or-later. The inspected A4
driver files do not carry a uniform SPDX header in their file preambles, so
their exact copyright and license provenance must be checked before copying
or relicensing any implementation.

License provenance in this checkout: `LICENSE.txt` was last changed in
`d0551ad35d63353f140150bb180a6a6506ba8e86`; the sampled `util.c` and
`plat-s5l8900/wm8958.c` headers were last changed in
`aa15a383a3ac1c667a26a40602858f5ac1bdcef8`. The audited A4 code has the
same imported-source commit noted below, but its files do not uniformly
repeat a license identifier.

At Linux revision `18432203ad73e7a43af5a25973d8c8f0746a8121`, `COPYING`
identifies the kernel as `GPL-2.0 WITH Linux-syscall-note`; individual source
files can carry their own compatible SPDX terms. Examples in this map include
`irq-vic.c` (`GPL-2.0-or-later`), `samsung_tty.c` (`GPL-2.0`),
`pinctrl-samsung.c` (`GPL-2.0+`), `dwc2/platform.c`
(`GPL-2.0+ OR BSD-3-Clause`), `sdhci.c` (`GPL-2.0-or-later`), and
`sdhci-pltfm.c` (`GPL-2.0-only`). The VIC, Samsung UART, DWC2, and MMC YAML
bindings identify `GPL-2.0`; the Samsung S3C I2C binding is
`GPL-2.0-only OR BSD-2-Clause`, and its comparison driver is
`GPL-2.0-or-later`.

Do not copy or mechanically port GPL-3.0-or-later FreeiBoot implementation
code into a GPL-2.0-only Linux kernel component without a separate compatible
license grant from the relevant rights holders. Likewise, keep Linux driver
code under its upstream file license; a `MODULE_LICENSE` string does not
change the source's copyright license. Prefer an independently authored
Linux driver based on verified register documentation and compatible
upstream interfaces, with provenance and license reviewed before
distribution. Booting two separate programs via an established protocol is
not itself permission to combine or relicense their source; this audit is not
legal advice and makes no distribution determination.

## Missing prerequisites and unresolved dependencies

1. Exact interrupt-controller IP/revision; whether the four source windows
   are four devices or banks; cascade/wire-OR topology; valid sources,
   IRQ/FIQ routes, status semantics, and acknowledgement behavior.
2. Physical Apple TV 2G RAM base, usable extent, carveouts, memory ownership,
   payload placement, and ARM32 Linux entry state. Existing source and build
   addresses do not verify these.
3. A resolved register map for the overlapping `PMGR0_BASE`, `POWER`, and
   `TIMER` definitions; actual reference/PLL/timer rates; mux/divider and
   gate/reset semantics; PMU rails and consumers.
4. The actual UART compatible, exposed port, pinmux, divisor behavior, and
   accessible console route.
5. GPIO/pinctrl pad inventory, mux/pull/drive encodings, and Apple TV 2G
   assignments; I2C/SPI client inventory and controller identities.
6. For USB: core ID/generation, host/device role, PHY integration, connector,
   IRQ and DMA semantics, and a safe quiescence contract.
7. For SDIO: host conformance, card/module identity, power/reset route,
   firmware support, and clock/IRQ semantics. No wireless client is proven.
8. Ethernet MAC/PHY and MDIO identity; display engine, framebuffer memory,
   HDMI transmitter and EDID/DDC path; audio codec/transmitter; IR receiver;
   Bluetooth transport; GPU identity. Product-level features do not settle
   any of these.
9. A safe policy for the selected firmware modules: `h2fmi_init` is
   registered at module initialization and may probe storage. The Linux
   first-boot design must not inherit that storage path.
10. Per-file license/provenance review for any future implementation or
    copied binding content.

No values for these gaps are inferred or invented by this audit.

## Source provenance

### FreeiBoot source claims

Audit snapshot: `2ec668a75d46b3e2b0e7088f2be70498e8cb5142`. The A4 platform
sources and hardware headers listed below were imported in
`aa15a383a3ac1c667a26a40602858f5ac1bdcef8`, unless otherwise stated.
Apple TV 2G source selection is in
`plat-a4/aTV2G.SConscript` (`CONFIG_ATV_2G`, `MACH_ID`) at
`8acbb07b66360205494a7e37aa5d65f7cd71171e`.

| Source path | Symbols / facts used |
| --- | --- |
| `plat-a4/includes/hardware/interrupt.h` | `VIC0`–`VIC3`, `VIC_MaxInterrupt`, register offsets, tentative PL192 comment |
| `plat-a4/interrupt.c`; `arch-arm/entry.sx` | `interrupt_setup`, enable/disable, IRQ/FIQ routing, `HandleIRQ`, `HandleFIQ`, EOI |
| `plat-a4/includes/hardware/timer.h`; `plat-a4/timer.c`; `plat-a4/event.c` | Timebase/event addresses, `timer_get_rtc_ticks`, `event_setup`, `event_add`, IRQ and rate assumptions |
| `plat-a4/includes/hardware/uart.h`; `plat-a4/uart.c` | UART bases/offsets, `uart_setup`, `uart_set_baud_rate`, status/FIFO/IRQ behavior |
| `plat-a4/clock.c`; `plat-a4/includes/hardware/clock.h`; `plat-a4/power.c`; `plat-a4/pmu.c` | `clock_setup`, `clock_gate_switch`, frequency/gate tables, power and PMU paths |
| `plat-a4/gpio.c`; `plat-a4/includes/hardware/gpio.h` | GPIO configuration, aggregate interrupt, source table and register definitions |
| `plat-a4/sdio.c`; `plat-a4/includes/hardware/sdio.h` | SDIO register structure, `sdio_setup`, IRQ, enumeration, unused DMA fields |
| `usb-synopsys/usb.c`; `usb-synopsys/includes/hardware/usb.h`; `plat-a4/usbphy.c` | Synopsys-derived USB code, register names, `usb_start`, core DMA enable, PHY setup |
| `plat-a4/SConscript`; `plat-a4/aTV2G.SConscript`; `docs/platform/peripheral-map.csv` | Target source selection and evidence for peripherals without an identified implementation; peripheral inventory at audit snapshot `2ec668a75d46b3e2b0e7088f2be70498e8cb5142` |
| `plat-a4/clcd.c`; `plat-a4/includes/hardware/clcd.h` | ATV2 display mode and early return; relevant display source last changed in `3706916bd295b72c287c8bd4d9f8c91b7f4a9e26` |
| `plat-a4/mmu.c`; `plat-a4/a4.c`; `actions.c` | `mmu_setup`, `platform_shutdown`, and ATV2 `kBootLinux` guard; source commits `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` and `3706916bd295b72c287c8bd4d9f8c91b7f4a9e26` |
| `docs/platform/interrupt-controller.md`; `timers.md`; `uart.md`; `clocks.md`; `power-management.md`; `peripherals.md` | Existing M2 source audits; source-versus-hardware evidence limits and open findings |

### Linux upstream source claims

Driver and binding paths in [linux-driver-map.csv](linux-driver-map.csv) are
from stable revision `v6.18.67`,
`18432203ad73e7a43af5a25973d8c8f0746a8121`. License identifiers were checked
in the corresponding source headers and `COPYING`. The LTS list and projected
support windows are from [kernel.org/releases.html](https://www.kernel.org/releases.html),
checked 2026-12-07. The compared 6.12 and 6.6 revisions are exact stable
release commits recorded above.

Key upstream paths:

- [`drivers/irqchip/irq-vic.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/irqchip/irq-vic.c?id=18432203ad73e7a43af5a25973d8c8f0746a8121)
- [`Documentation/devicetree/bindings/interrupt-controller/arm,vic.yaml`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/devicetree/bindings/interrupt-controller/arm%2Cvic.yaml?id=18432203ad73e7a43af5a25973d8c8f0746a8121)
- [`drivers/tty/serial/samsung_tty.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/tty/serial/samsung_tty.c?id=18432203ad73e7a43af5a25973d8c8f0746a8121)
- [`Documentation/devicetree/bindings/serial/samsung_uart.yaml`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/devicetree/bindings/serial/samsung_uart.yaml?id=18432203ad73e7a43af5a25973d8c8f0746a8121)
- [`drivers/i2c/busses/i2c-s3c2410.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/i2c/busses/i2c-s3c2410.c?id=18432203ad73e7a43af5a25973d8c8f0746a8121)
- [`Documentation/devicetree/bindings/i2c/samsung,s3c2410-i2c.yaml`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/devicetree/bindings/i2c/samsung%2Cs3c2410-i2c.yaml?id=18432203ad73e7a43af5a25973d8c8f0746a8121)
- [`drivers/usb/dwc2/platform.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/usb/dwc2/platform.c?id=18432203ad73e7a43af5a25973d8c8f0746a8121)
- [`Documentation/devicetree/bindings/usb/dwc2.yaml`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/devicetree/bindings/usb/dwc2.yaml?id=18432203ad73e7a43af5a25973d8c8f0746a8121)
- [`drivers/mmc/host/sdhci.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/mmc/host/sdhci.c?id=18432203ad73e7a43af5a25973d8c8f0746a8121)
- [`drivers/mmc/host/sdhci-pltfm.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/mmc/host/sdhci-pltfm.c?id=18432203ad73e7a43af5a25973d8c8f0746a8121)
- [`Documentation/devicetree/bindings/mmc/mmc-controller.yaml`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/devicetree/bindings/mmc/mmc-controller.yaml?id=18432203ad73e7a43af5a25973d8c8f0746a8121)
- [`drivers/pinctrl/samsung/pinctrl-samsung.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/pinctrl/samsung/pinctrl-samsung.c?id=18432203ad73e7a43af5a25973d8c8f0746a8121)
- [`COPYING`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/COPYING?id=18432203ad73e7a43af5a25973d8c8f0746a8121)
