# M2.5 — Complete Peripheral Inventory

## Scope and evidence

This audit examines the repository at source snapshot
`a4862948a9faf818a856f0fd013c90f63a8a14df`. The source-selection files show
which code is compiled for the Apple TV 2G target; they do not prove that a
controller is connected, powered, or working on a physical board. No
hardware-verified facts were established. Apple product specifications and
teardown observations are cited only as external documentary evidence in
[`../research/a4linux-platform-research.md`](../research/a4linux-platform-research.md).

Evidence labels used here:

- **A4 source**: a source definition or implementation exists in the generic
  A4 platform files.
- **ATV2 target source**: the Apple TV 2G build selects that source or
  compile-time branch. This still does not verify board wiring.
- **Product/teardown documentation**: a board-level feature is described by
  the cited external material; it is not a measurement made during this audit.
- **Unknown**: the repository does not establish a controller identity,
  connection, pin, clock, IRQ, or driver path.
- **Hardware-verified**: none.

The CSV companion, [`peripheral-map.csv`](peripheral-map.csv), records each
function's source files, symbols, last-change commits, dependencies, candidate
Linux subsystem, priority, and unresolved questions. Addressed blocks remain
in [`mmio-map.csv`](mmio-map.csv); IRQ and clock cross-references are in
[`irq-map.csv`](irq-map.csv) and [`clock-map.csv`](clock-map.csv).

## ATV2 source selection and lifecycle

`plat-a4/SConscript` supplies the common A4 sources and selects the `acm`,
`usb-synopsys`, VFL/VS-VFL, and YAFTL modules. `plat-a4/aTV2G.SConscript` defines
`CONFIG_ATV_2G` and `MACH_ID=3594`, and adds root-level `audiohw-null.c` and
`plat-a4/mcu.c`. The `#` prefix in `'#audiohw-null.c'` is SCons' repository-root
path notation, not a commented-out source line; the selected implementation is
the dummy audio driver.

Source registration is not equivalent to physical initialization. The
lifecycle distinctions relevant to this inventory are:

| Source path | Source lifecycle | Audit consequence |
| --- | --- | --- |
| `acm/acm.c::acm_start` | Registered with `MODULE_INIT`; calls `usb_setup`. | The firmware's module startup path can initialize the USB device/gadget code. No USB interaction was performed here. |
| `plat-a4/h2fmi.c::h2fmi_init` | Registered with `MODULE_INIT`; resets/probes the H2FMI buses, reads NAND chip IDs, then calls VFL/FTL detection. | A normal firmware module-start path can access NAND without an explicit `nand_read` command. This audit did not execute the firmware or any NAND path. |
| `plat-a4/sdio.c::sdio_setup` | No `MODULE_INIT` registration or call from `platform_init` was found. An explicit command invokes it; `sdio_init` is an unregistered wrapper. | The source can enumerate an SDIO card, but this audit did not invoke it. No A4 Wi-Fi client is selected. |
| `plat-a4/mcu.c::mcu_init` | Its `display_init` initializer is inside a block comment. `mcu_setup` is an explicit command. | UART4 traffic is not evidence that the MCU is an IR receiver or a display controller. No command was run. |
| `audiohw-null.c::audiohw_*` | Selected as the ATV2 audio implementation; methods are empty/no-op. | The target contains no functional audio path through this API. |
| `plat-a4/clcd.c::displaypipe_init` | Called from `platform_init`; the ATV2 720p table selects the early-return branch described below. | The selected path does not proceed to framebuffer allocation or display setup. |

`platform_init` itself calls the generic A4 GPIO, timer, UART, I2C, DMA, SPI,
AES, and display setup routines. The fact that those routines are called is
source evidence only; it does not identify their board-level consumers.

## Peripheral summary

The priorities follow the bring-up ordering in the research dossier. A priority
is a sequencing suggestion, not evidence that a driver is reusable or that a
device is present.

| Peripheral/function | Evidence and ATV2 status | Source-defined dependencies | Linux candidate | Priority / blocker |
| --- | --- | --- | --- | --- |
| Interrupt controller, timer, UART | Previously audited generic A4 sources; UART0 is the source console, while an ATV2-exposed port is unknown. | Clock/power setup; VIC; UART gates and pin routing. | irqchip, clocksource/clockevent, serial/earlycon after IP and wiring validation. | P0/P1; rates, routing, and accessible UART are unverified. See [interrupt-controller.md](interrupt-controller.md), [timers.md](timers.md), and [uart.md](uart.md). |
| GPIO/GPIOIC and pin configuration | Generic A4 implementation; `gpio_setup` initializes the aggregate GPIO interrupt. `NUM_GPIO` is a software array bound, not a verified pad count. | GPIO register block, IRQ 0x74, source-defined reset table, clocks/power. | gpiochip plus pinctrl; no exact Linux IP match. | P1; pad mapping and function encodings are unverified. |
| Buttons | `buttons_is_pushed` reports active-low GPIO state. Button IRQ macros exist, but no A4 button handler or ATV2 mapping was found. | GPIO input/pin configuration. | `gpio-keys`/input only after identifying board pins and semantics. | P3; not evidence for the Apple TV IR remote. |
| I2C0–2 | Generic A4 adapters are initialized. PMU code uses I2C0. | GPIO pinmux, clock gates, IRQs 0x13–0x15, PMU power sequencing. | Linux I2C adapter; controller driver unknown. | P1/P3; active pin/gate values conflict with header definitions (see [power-management.md](power-management.md)). |
| SPI0–4 | Five bases are defined; `spi_setup` initializes indices 0–2 only. No ATV2-attached SPI clients are established. | Clock gates; IRQs 0x1D–0x1F for initialized instances; GPIO/pinmux. | Linux SPI controller plus identified client drivers. | P3; controller IP and board devices unknown. |
| SDIO host | Generic A4 register model and card-enumeration code. `sdio_setup` is explicit-command-only; no WLAN driver is selected by the A4 target. | SDIO gate 0x24, IRQ 0x26, power control, and source GPIO reset value 0x6. | MMC/SDIO host; SDHCI only if compatibility is independently established. | P3; card identity, board route, reset pin, and power sequence unknown. |
| USB OTG core and PHY | A4 target selects Synopsys-named core and PHY code; ACM is the included USB function. Controller and PHY identities remain unverified. | OTG/PHY gates 0x18/0x1D, PHY clock selection, IRQ 0x0D, core DMA enable. | `dwc2` is a candidate only after core version/capabilities match; Linux USB gadget stack for a device role. | P1; role, PHY integration, DMA state, and shutdown are unresolved. |
| Display pipeline / CLCD / RGBOUT | Generic A4 source; ATV2 selects `DISPLAY_PIPE1` and display table entry 3 (`720p`). The path returns before framebuffer setup. | Display clocks/gates, inherited memory/framebuffer ownership, GPIO/PMU dependencies. | DRM/KMS display controller candidate; no exact driver/binding. | P2; output path, clocking, and board-level memory ownership unknown. |
| HDMI transmitter/bridge | Apple product documentation says HDMI up to 720p; no HDMI transmitter, PHY, EDID/DDC, or bridge implementation was identified in A4 sources. | Unknown. | DRM bridge/connector only after controller and physical route identification. | P2; display-pipeline source is not proof of an HDMI block. |
| Ethernet MAC/PHY | Product documentation says 10/100 Ethernet; no A4 MAC/PHY implementation or register base was found in the target source set. | MAC, PHY, MDIO, bus, clock, reset, and IRQ unknown. | Linux netdev plus phylib/phylink after MAC identity is known. | P2; controller identity remains unknown. |
| Wi-Fi | Product documentation and teardown evidence are summarized in the dossier; no A4 WLAN driver or selected A4 radio module exists. | SDIO is a possible bus only; power/reset/firmware and board route are unverified. | Linux MMC/SDIO plus a Broadcom driver only if the exact device and firmware are supported. | P3; product-level capability does not prove a usable software path. |
| Bluetooth | The dossier's BCM4329 teardown evidence does not establish an ATV2 host transport or enable path. No A4 Bluetooth/HCI driver was found. | UART/SDIO transport, enable line, firmware, and clocks unknown. | Linux Bluetooth HCI transport only after transport identification. | P4; no software path established. |
| Audio / optical audio | ATV2 selects the no-op `audiohw-null.c`; no A4 audio engine/codec driver was identified. Product documentation reports optical audio. | Audio clock label exists in the generic clock table; no ATV2 hardware consumer is established. | ASoC only after codec/controller and routing identification. | P3; no functional target audio implementation. |
| IR remote | Product documentation reports an IR receiver; no A4 IR demodulator, decoder, or remote-input path was found. | Unknown; generic button GPIO reads and ATV2 MCU UART code do not establish an IR path. | Linux `rc-core` after controller/protocol identification. | P3; receiver and protocol unknown. |
| ATV2 MCU | ATV2-only source speaks a CRC-framed protocol over UART4 at a source-configured 250000 baud; automatic initializer is commented out. | UART4, task/timer services; external device identity and purpose unknown. | No direct candidate; possibly a custom serial client after protocol/device identification. | P4; do not infer IR/display function from the source filename or commented initializer. |
| cDMA and DMA clients | Generic A4 cDMA supports 32 software channel slots and a fixed endpoint-address table; H2FMI calls the cDMA APIs. USB separately enables its core DMA bit. | Gate 0x14, IRQs 0x30–0x4F, buffers/cache ownership; H2FMI clocks/gates. | Custom DMAEngine provider only after channel, endpoint, cache, and shutdown semantics are validated. | P2; no platform-wide cDMA shutdown path. |
| H2FMI NAND / VFL / FTL | A4 H2FMI, VFL, and YAFTL sources are selected. `CONFIG_ATV_2G` selects NAND metadata tables; the module initializer probes NAND and invokes VFL/FTL detection. | H2FMI0/1, gates 0x27–0x2A, IRQs 0x22–0x23, cDMA, NAND clock. | Custom raw-NAND controller plus MTD/partition layers; VFL/YAFTL are not Linux-compatible by implication. | P4 / separate safety gate; exclude from first RAM-only boot. No storage operation was performed. |
| MIPI DSI | Generic A4 source is compiled; its display call site is not reached by the ATV2 early-return path. | Display clocks/gates and an unidentified panel/host connection. | DRM/MIPI-DSI host only after board connectivity and IP are confirmed. | P5; not evidence for the ATV2 HDMI path. |
| Accelerometer client | `plat-a4/accel.c` and its header describe an I2C client with a LIS331DLH datasheet lead, but `accel.c` is not in the common A4 target source list. | I2C bus 2; ATV2 attachment unknown. | Linux IIO accelerometer subsystem; exact binding/driver pending confirmation. | P4; not an ATV2-selected driver. |
| GPU / acceleration | The research dossier records a historical A4 PowerVR association, but no GPU driver is selected by the ATV2 source list. | GPU identity, memory, firmware, clocks, and display integration unknown. | No driver candidate until the exact block and firmware interface are identified. | P5; not required for first boot. |

## Board-specific unknowns and evidence limits

### Ethernet and network interfaces

The ATV2 product-level Ethernet claim is external documentary evidence, not a
source-derived MAC identity. The A4 source list contains no Ethernet driver;
no MAC/PHY register bases, MDIO implementation, PHY reset GPIO, or network
interrupt path was identified. Linux's generic networking, phylib, and phylink
frameworks are concepts to target after identifying the controller, not a
driver selection.

### Wi-Fi and Bluetooth

The platform header `plat-a4/includes/hardware/radio.h` defines
`RADIO_UART=1`, but the ATV2 source selection does not add a radio module.
`radio-pmb8876` is selected by a different iPhone target, and the shared
`setup_wifi_tags` code is compile-time-gated to iPhone 2G/3G. The A4 tree's
`plat-s5l8900/wlan.c` is not part of the ATV2 target. None of these facts
connects the documented BCM4329 teardown part to A4 SDIO or proves its firmware,
power sequence, or Bluetooth transport.

### Display and HDMI

`plat-a4/includes/hardware/clcd.h` selects `DISPLAY_PIPE1` and
`DISPLAYID=3` for `CONFIG_ATV_2G`. The corresponding `LCDInfoTable` entry is
1280x720 with `unkn1 == 0xB`. In `displaypipe_init`, the code enables the
HPERF2 gate and returns `-1` for that table entry before enabling the RGBOUT
gate, configuring the pipeline, creating a window, or reaching the clock and
framebuffer setup. `platform_init` calls `framebuffer_setup` only when
`displaypipe_init` returns zero. Thus the current source path does not establish
an initialized ATV2 display or framebuffer. The generic `DISPLAY_PIPE`, CLCD,
and RGBOUT addresses do not identify an HDMI transmitter or prove the route to
the product's HDMI connector.

### Audio, IR, and buttons

The selected audio implementation returns immediately from playback, volume,
mute, and initialization functions. It is not a partially implemented
hardware codec driver. The product-level optical audio and IR receiver claims
remain separate from source evidence. `buttons_is_pushed` only reads an
active-low GPIO; the `mcu.c` code is an explicit UART command path, and the
automatic `display_init` block is commented out. No IR decoding or board
button mapping is established.

### Accelerometer, MIPI DSI, and GPU

The A4 directory contains `accel.c`, whose header points to the LIS331DLH
datasheet and expects `WHOAMI == 0x32` on I2C bus 2. However, `accel.c` is not
included in `plat-a4/SConscript::plat_a4_src`, so the ATV2 target does not
select that client. This is a source-intended device lead, not an observed
ATV2 component. The generic MIPI DSI code is compiled, but the ATV2 display
path returns before reaching `pinot_init` and its `mipi_dsim_init` call. No GPU
driver or exact ATV2 GPU identity is established by the target source list.

## DMA and storage ownership

- The central A4 cDMA code has a 32-entry software channel table and a fixed
  table of eight peripheral endpoint register addresses. Their exact peripheral
  ownership is not documented in the table: `0x80000020`, `0x800000A0`,
  `0x800000A4`, `0x81000020`, `0x81200014`, `0x81200018`, `0x81300014`, and
  `0x81300018`. Their overlap with SDIO/H2FMI windows must not be reinterpreted
  as a complete interconnect map.
- H2FMI calls `dma_set_aes` and `dma_init_channel`; this couples the NAND path
  to cDMA and to buffer/cache ownership. The platform shutdown function leaves
  `dma_shutdown()` commented out (see [mmu-cache.md](mmu-cache.md)).
- The USB Synopsys core sets `GAHBCFG_DMAEN`; this is distinct from the A4
  cDMA provider. The USB/ACM path has no platform shutdown invocation.
- The SDIO register structure contains SDMA and ADMA address fields, but the
  A4 SDIO implementation does not read or write those fields. Its setup path
  performs command-based card enumeration and CIS reads when explicitly
  invoked. Do not treat register declarations as an implemented DMA data path.
- The SPI setup source selects the interrupt-mode configuration bit; its
  comment distinguishes that bit from a DMA-mode bit. No SPI DMA data path was
  identified.
- `plat-a4/SConscript` selects H2FMI, VFL, and YAFTL code. The H2FMI module
  initializer calls NAND bus initialization, reads chip IDs, and then invokes
  VFL/FTL detection. This audit only read source; it did not run a firmware
  image, initialize a controller, or access NAND.

## Source-level dependency diagram

Solid arrows below represent source calls or source-declared dependencies,
not hardware-verified connectivity. Dashed arrows mark unresolved board paths.

```mermaid
flowchart TD
    ATV2["ATV2 target<br/>CONFIG_ATV_2G"] --> PI["platform_init"]
    PI --> CLK["A4 clock / power setup"]
    PI --> VIC["VIC + GPIO/GPIOIC"]
    PI --> TIMER["Timer + event timer"]
    PI --> UART["UART setup"]
    PI --> I2C["I2C setup"]
    PI --> SPI["SPI setup"]
    PI --> DMA["cDMA gate setup"]
    PI --> DISP["displaypipe_init"]
    DISP -->|ATV2 720p returns -1| NOFB["framebuffer_setup not reached"]
    I2C --> PMU["PMU I2C client/setup"]
    H2["H2FMI MODULE_INIT"] --> NAND["NAND ID probe"]
    H2 --> DMA
    H2 --> VFL["VFL / FTL detection"]
    ACM["ACM MODULE_INIT"] --> USB["USB device core"]
    USB --> PHY["USB PHY"]
    USB --> UIRQ["VIC IRQ 0x0D"]
    USB --> UDMA["USB core DMA enable"]
    SDIOCMD["Explicit sdio_setup command"] --> SDIO["SDIO host enumeration"]
    SDIO --> GPIO["GPIO reset value 0x6"]
    MCUCMD["Explicit mcu_setup command"] --> MCU["UART4 MCU protocol"]
    MCU -. "IR role unknown" .-> IR["IR receiver"]
    SDIO -. "possible bus only" .-> WIFI["Wi-Fi module"]
    ATV2 -. "product feature; controller unknown" .-> ETH["Ethernet MAC/PHY"]
    DISP -. "product feature; transmitter unknown" .-> HDMI["HDMI transmitter"]
    AUDIO["audiohw-null"] -. "no hardware implementation" .-> OPT["Optical audio"]
```

## Linux compatibility candidates

| Function | Candidate Linux framework/driver | Evidence needed before selecting it |
| --- | --- | --- |
| Interrupt controller | Linux irqchip; prior audit considers ARM VIC compatibility | Controller identity/revision, routing and acknowledge semantics, wiring. |
| Timer/event timer | clocksource/clockevent | Measured rate, register semantics, IRQ and clock ownership. |
| UART console / MCU UART | serial core; earlycon only for a verified console | Exact UART IP, pins, clock and ATV2-exposed port; MCU protocol is separate. |
| GPIO/buttons | gpiochip, pinctrl, gpio-keys/input | Pad numbering, mux/pull semantics, board pin mapping and button polarity. |
| I2C / SPI | Linux I2C adapter / SPI controller frameworks | Exact controller IP, register semantics, bus pins, attached devices and gates. |
| SDIO / Wi-Fi | MMC/SDIO host; Broadcom driver only conditionally | Host compatibility, exact card/driver support, reset/power/clock sequencing and firmware. |
| USB | USB device/gadget core as implemented; host role unknown; `dwc2` candidate only | Core ID/capability registers, role, PHY integration, DMA and quiescence. |
| Display / HDMI | DRM/KMS; bridge/connector framework if needed | Active ATV2 pipeline, HDMI transmitter, clock tree, memory ownership and hotplug/DDC path. |
| Ethernet | netdev plus phylib/phylink | MAC, PHY, MDIO/bus, reset/clock and IRQ identities. No A4-specific driver can yet be named. |
| Audio / optical output | ASoC | Audio controller, codec/transmitter, routing, clocks and DMA. |
| IR | rc-core | Receiver/controller, demodulation, protocol and IRQ/GPIO path. |
| cDMA | DMAEngine provider | Channel/endpoint map, request lines, cache coherency and safe shutdown. |
| H2FMI storage | custom controller/MTD integration | NAND IP and geometry, ECC/metadata, VFL translation, read-only/recovery guarantees. Excluded from first boot. |

## Risks and unresolved questions

1. **Storage side effects are encoded in normal module initialization.** The
   H2FMI initializer is registered as `MODULE_INIT` and calls the NAND probe
   and VFL/FTL detection path. Any future firmware execution must be considered
   capable of storage access even without an explicit shell command. This
   audit did not execute it.
2. **USB and cDMA quiescence is not established.** USB initialization is
   registered through ACM, its core enables DMA, and the A4 shutdown path does
   not call the USB shutdown routine or cDMA shutdown. Do not assume Linux can
   inherit a quiescent controller.
3. **No usable ATV2 display path is established by current source.** The
   selected 720p branch returns before framebuffer setup; the inherited
   framebuffer address remains unowned/unverified.
4. **Controller names are not hardware identities.** Synopsys naming,
   SDHCI-like register offsets, generic display labels, product ports, and
   teardown module names are leads, not verified Linux compatibles.
5. **Board wiring remains open.** Ethernet MAC/PHY, HDMI bridge/EDID, audio
   engine, IR receiver, Wi-Fi host path, Bluetooth transport, external MCU
   identity, peripheral clocks, reset lines, and IRQ wiring remain unknown.
6. **No M2.5 source change enables a peripheral.** No hardware was accessed,
   no storage command was run, no NAND operation was performed, and the legacy
   Linux handoff remains disabled.

## Source provenance

The full source-file/symbol/commit associations are repeated in the CSV for
machine-readable review. Important selection and implementation anchors are:

| Finding | Source files and symbols | Last-change commit(s) |
| --- | --- | --- |
| Common A4 sources and module selection | `plat-a4/SConscript::plat_a4_src`, `env.AddModules` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| ATV2 target selection | `plat-a4/aTV2G.SConscript::atv_2g_src`, `CONFIG_ATV_2G`, `MACH_ID` | `8acbb07b66360205494a7e37aa5d65f7cd71171e` |
| Platform lifecycle | `plat-a4/a4.c::platform_init`, `platform_shutdown` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| Display selection and early return | `plat-a4/includes/hardware/clcd.h::DISPLAY_PIPE`, `DISPLAYID`; `plat-a4/clcd.c::LCDInfoTable`, `displaypipe_init` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8`; `3706916bd295b72c287c8bd4d9f8c91b7f4a9e26` |
| GPIO, I2C, SPI, SDIO | `plat-a4/gpio.c::gpio_setup`; `i2c.c::i2c_setup`; `spi.c::spi_setup`; `sdio.c::sdio_setup`, `sdio_init` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| USB and PHY | `usb-synopsys/usb.c::usb_setup`, `usb_start`, `usb_shutdown`; `acm/acm.c::acm_start`; `plat-a4/usbphy.c::usb_phy_init` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| cDMA and H2FMI | `plat-a4/cdma.c::dma_init_channel`; `plat-a4/h2fmi.c::h2fmi_init`, `h2fmi_init_device`, `h2fmi_dma_execute_async` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8`; `8acbb07b66360205494a7e37aa5d65f7cd71171e` |
| Audio and MCU | `audiohw-null.c::audiohw_*`; `plat-a4/mcu.c::mcu_init`, `display_init`, `cmd_mcu_setup` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8`; `3706916bd295b72c287c8bd4d9f8c91b7f4a9e26` |
| MIPI DSI and accelerometer leads | `plat-a4/mipi_dsim.c::mipi_dsim_init`; `plat-a4/accel.c::accel_init`; `plat-a4/includes/hardware/accel.h::ACCEL_WHOAMI_VALUE` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| Radio/WLAN distinction | `plat-a4/includes/hardware/radio.h::RADIO_UART`; `radio-pmb8876/radio.c::radio_nvram_get`; `plat-s5l8900/wlan.c::wlan_setup`; `actions.c::setup_wifi_tags` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8`; `3706916bd295b72c287c8bd4d9f8c91b7f4a9e26` |
| Product/teardown evidence | `docs/research/a4linux-platform-research.md` | `3b7b690ed3e0070125be95a4e353b0b52c7c2a54` |
