# A4 interrupt-controller audit

## Scope and evidence

This is an offline source audit of the repository snapshot at
`b19c5ca50c9885f688b998b36138e06cc05d0157`. “Verified” below means verified in
that source tree, not confirmed on an Apple A4 or Apple TV 2G device. The
interrupt definitions are in generic `plat-a4` code. Selecting that platform
for an Apple TV 2G build does not establish the board's wiring, interrupt
delivery, or the identity of the underlying IP.

The header comment in `plat-a4/includes/hardware/interrupt.h` says the block
“appears to be a PL192.” This is a source comment, not an independently
verified part identification.

## Source-described topology

The A4 header defines four register windows: `VIC0`–`VIC3` at
`0xBF200000`, `0xBF210000`, `0xBF220000`, and `0xBF230000`. Software defines
`VIC_InterruptSeparator` as 32 and `VIC_MaxInterrupt` as 128, mapping a global
IRQ `n` to controller `n / 32` and bit `n % 32`. This is the software's
addressing model; physical controller count, line count, cascade wiring, and
the meaning of the 64 KiB spacing are not hardware-verified.

`interrupt_setup()` (`plat-a4/interrupt.c`) writes all ones to each
`VICINTENCLEAR`, writes zero to each `VICINTENABLE` and `VICINTSELECT`, sets
each `VICSWPRIORITYMASK` to `0xffff`, and writes 32 global IRQ numbers to each
block's vector slots beginning at `VICVECTADDRS`. The setup therefore intends
to begin with every source routed to IRQ, not FIQ.

`HandleIRQ` (`arch-arm/entry.sx`) checks `VICIRQSTATUS` in the order VIC0,
VIC1, VIC2, VIC3. For the first pending block it reads `VICADDRESS`, uses that
value to select `InterruptHandlerTable`, invokes the installed handler if
present, and writes `1` to that block's `VICADDRESS` on completion. The
dispatcher handles one selected block per exception entry. Peripheral
handlers also perform their own device-specific status operations; the
controller EOI does not establish that a peripheral source has been cleared.

The API's source behavior is:

| API | Source behavior |
| --- | --- |
| `interrupt_install()` | Stores handler, token, and edge-controller flag in the 128-entry table. |
| `interrupt_enable()` | Read-modify-writes the selected block's `VICINTENABLE`. |
| `interrupt_disable()` | Also read-modify-writes `VICINTENABLE`, clearing the selected bit in the value written. |
| `interrupt_clear()` | Writes a read-modify-write value to `VICINTENCLEAR`. |
| `interrupt_set_int_type()` | Selects IRQ/FIQ through the relevant bank's `VICINTSELECT`; edge mode is rejected. |

### Masking, routing, and acknowledgement risks

- On the conventional VIC write-one-to-enable / write-one-to-clear register
  model, clearing a bit in a value written to `VICINTENABLE` does not disable
  that bit; `VICINTENCLEAR` is the disable alias. The source's
  `interrupt_disable()` implementation is therefore a potential masking defect.
  The header's tentative PL192 identification is insufficient to confirm the
  hardware semantics. `interrupt_enable()` and `interrupt_clear()` also rely
  on read-modify-write behavior for registers whose exact semantics are not
  established by this repository.
- `interrupt_set_int_type()` can select FIQ, but the A4 FIQ dispatcher in
  `arch-arm/entry.sx` checks only VIC0 and VIC1, and does not issue the IRQ
  dispatcher's `VICADDRESS` EOI. No A4 callsite routes a source to FIQ:
  audited H2FMI and DMA callers pass type 0, and `interrupt_setup()` initially
  selects IRQ for every bank. FIQ behavior beyond those facts remains
  unverified.
- `interrupt_set_int_type()` returns an error for edge mode; the A4 GPIO path
  instead uses the GPIO interrupt controller and aggregate IRQ `0x74`.
- No A4-specific clock-gate enable or power-on sequence for the VIC is present
  in `platform_init()`. Whether its clock/power state is inherited or controlled
  elsewhere is unresolved.

## IRQ inventory

The complete source-assignment inventory, including conditionally installed
and definition-only entries, is in [irq-map.csv](./irq-map.csv). It is based on
all A4 `interrupt_install()` callsites plus A4 headers and the shared USB
implementation. Key findings:

- Active setup or conditional-handler assignments include timer event `0x06`,
  USB OTG `0x0D`, I2C `0x13–0x15`, UART `0x16–0x1C`, SPI0–2 `0x1D–0x1F`,
  H2FMI `0x22–0x23`, SDIO `0x26`, DMA channels `0x30–0x4F`, and aggregate GPIO
  `0x74`.
- SPI3/4 (`0x20–0x21`), button IRQ constants (`0x29–0x2D`), and watchdog
  `WDT_INT` (`0x33`) are defined in source but have no corresponding A4
  `interrupt_install()` callsite. These are not evidence that the hardware
  lines are connected or unused.
- The source-defined `WDT_INT` value `0x33` overlaps the conditional DMA
  channel-3 IRQ (`DMA_CHANNEL_INTERRUPT_BASE + 3`). This is a source-level
  number collision; no A4 watchdog IRQ handler is installed, so simultaneous
  use and actual routing are unresolved.
- `DMA_INTERRUPT_ERROR` is `0x18` in `dma.h`, but is a DMA register offset,
  not a global IRQ number; it is not counted as an IRQ assignment.
- Unlisted numbers in the 0–127 software range have no A4 consumer identified
  by this audit. They must not be treated as physically unassigned.

## Linux IRQ driver compatibility matrix

This is a register-shape comparison, not a Linux binding or compatibility
claim. No Linux kernel driver source is vendored in this repository; the
existing research dossier mentions `irq-vic` as a candidate, but neither an
exact IP identity nor a compatible string is established here.

| A4 source | Linux candidate | Supporting source evidence | Compatibility gaps / status |
| --- | --- | --- | --- |
| Four VIC-like windows | ARM `irq-vic` / PrimeCell VIC-family irqchip, as a candidate only | A4 defines IRQ status, raw interrupt, select, enable/clear, software priority mask, vector slots, and vector-address registers. | Header says only “appears to be a PL192.” Four-window topology, source wiring, vector-slot semantics, acknowledge behavior, FIQ coverage, and the `INTENABLE` handling must be independently matched. **No drop-in compatibility established.** |
| Event timer and raw timebase | Linux clocksource/clockevent frameworks; no standard IP driver identified | A4 exposes a high/low timebase read and a separate event countdown path on IRQ `0x06`. | Register semantics, oscillator rate, event one-shot/periodic behavior, clock gate, and shared-window aliases are unresolved. **Framework roles are candidates; hardware driver match unknown.** See [timers.md](./timers.md). |
| Seven UART definitions | Samsung S3C/S5P-style serial driver family as a layout lead; not a confirmed match | Register names and offsets resemble a Samsung-style UART and include FIFO, modem-control, baud, and divisor-slot registers. | Exact IP generation, fractional baud behavior, clock source, IRQ status semantics, pinmux, and Apple TV 2G port exposure are unknown. The map is not a 16550 layout. **Driver reuse unverified.** See [uart.md](./uart.md). |

## Platform dependencies and unresolved questions

`platform_init()` (`plat-a4/a4.c`) runs `power_setup()` and `clock_setup()`
before `interrupt_setup()`, then initializes GPIO, timer/event, UART, I2C,
DMA, and SPI. The order is source-verified; its sufficiency for the hardware
is not. `platform_shutdown()` does not disable the VIC, timer, UART, or GPIO
interrupts.

Clock-gate definitions are inconsistent across A4 headers: `GPIO_CLOCKGATE`
and `SPI1_CLOCKGATE` are both `0x2C`; `I2C0_CLOCKGATE` and `SDIO_CLOCKGATE`
are both `0x24`; and the I2C setup table uses gates `0x39–0x3B`, while the I2C
header defines `I2C0_CLOCKGATE=0x24` and `I2C1_CLOCKGATE=0x26`. The GPIO and
I2C header constants are not used by their A4 initializers; the SPI and SDIO
paths do switch their respective gates. These are source-definition
collisions/inconsistencies, not proof of incorrect physical gate assignments.

Questions requiring authoritative SoC documentation or hardware evidence:

1. What exact VIC IP, bank count, source count, register semantics, and CPU
   routing apply to this A4 revision?
2. Are `VICINTENABLE` and `VICINTENCLEAR` write-one aliases, and is the
   source's disable/clear sequence valid?
3. What maps the generic A4 IRQ numbers to Apple TV 2G peripheral wiring?
4. Is watchdog IRQ `0x33` a real A4 line, and how should its overlap with DMA
   channel 3 be resolved?
5. Which declared clock gates and I2C gate values correspond to the actual
   peripherals?

## Source provenance

Audit snapshot: `b19c5ca50c9885f688b998b36138e06cc05d0157`.
Unless otherwise noted, the source files below were last changed by import
commit `aa15a383a3ac1c667a26a40602858f5ac1bdcef8`.

| Source file | Symbols / evidence |
| --- | --- |
| `plat-a4/includes/hardware/interrupt.h` | `VIC0`–`VIC3`, `VIC_MaxInterrupt`, `VIC_InterruptSeparator`, register offsets, tentative PL192 comment |
| `plat-a4/interrupt.c` | `interrupt_setup`, `interrupt_install`, `interrupt_enable`, `interrupt_disable`, `interrupt_clear`, `interrupt_set_int_type` |
| `arch-arm/entry.sx` | `HandleIRQ`, `HandleFIQ`, controller scan order, vector lookup, EOI |
| `plat-a4/a4.c` | `platform_init`, `platform_shutdown` |
| `plat-a4/event.c`; `plat-a4/timer.c` | `event_setup`, `eventTimerHandler`, timer IRQ installation |
| `plat-a4/i2c.c`; `plat-a4/spi.c`; `plat-a4/gpio.c`; `plat-a4/sdio.c`; `plat-a4/cdma.c`; `plat-a4/uart.c` | A4 IRQ installation and enable callsites |
| `usb-synopsys/includes/hardware/usb.h`; `usb-synopsys/usb.c` | A4 `USB_INTERRUPT` selection and USB IRQ installation |
| `plat-a4/includes/hardware/buttons.h`; `plat-a4/includes/hardware/a4.h`; `plat-a4/includes/hardware/dma.h` | Definition-only button/watchdog IRQ numbers and DMA register offsets |
| `plat-a4/h2fmi.c` | H2FMI handler installation; last changed by `8acbb07b66360205494a7e37aa5d65f7cd71171e` |
