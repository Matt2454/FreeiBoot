# A4 clock audit

## Scope and evidence

This is an offline source audit of the generic A4 clock implementation as
compiled for the Apple TV 2G target. Addresses, register meaning, clock rates,
and gate behavior below are source claims only; no physical Apple TV 2G or
other A4 hardware was accessed.

The target script selects `CONFIG_ATV_2G` (`plat-a4/aTV2G.SConscript`), while
`plat-a4/SConscript` supplies the generic A4 sources and `CONFIG_A4`. The A4
clock files do not select a separate Apple TV 2G clock tree. The one relevant
clock-table conditional is `CONFIG_IPOD_TOUCH_4G`; therefore the ATV2 build
takes the `#else` initializer values in `clock_init_values[]`.

Primary provenance:

| Source | Symbols | Last-change commit |
| --- | --- | --- |
| `plat-a4/clock.c` | `clocks[]`, `clock_init_values[]`, `clock_setup()`, `clock_frequency()`, `clock_gate_switch()`, `clock_gate_reset()` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `plat-a4/includes/hardware/clock.h` | `PMGR0_BASE`, `CLOCK_BASE_HZ`, PLL and clock-control definitions | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `plat-a4/aTV2G.SConscript` | `CONFIG_ATV_2G` target selection | `8acbb07b66360205494a7e37aa5d65f7cd71171e` |
| `plat-a4/SConscript` | generic A4 source selection | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `plat-a4/clcd.c` | `configureLCDClock()`, `displaypipe_init()` | `3706916bd295b72c287c8bd4d9f8c91b7f4a9e26` |

`docs/platform/clock-map.csv` is the row-level index of the 55 entries in
`clocks[]`, their source-selected mux/divider fields, and named clock-gate
references found in the audited sources. Clock IDs and names are not evidence
that a signal or gate exists as described on the Apple TV 2G board. Where a
row cites multiple files with different last-change commits, the
`source_commit` column lists those commits in the same order as `source_file`,
separated by semicolons.

## Source-defined clock graph

```mermaid
flowchart TD
    REF48["CLOCK_BASE_HZ = 48 MHz<br/>formula input; not measured"]
    FIX24["CalculatedFrequencyTable[0] = 24 MHz<br/>hard-coded source constant"]
    PLL["APLL / MPLL / EPLL / VPLL<br/>rates read from existing PMGR state"]
    CFG["clock_init_clocks()<br/>writes 48 mux/divider words"]
    ROOTS["Clock IDs 1–4<br/>PLL frequency-table entries"]
    CPU["ARMCLK ID 5<br/>source options 1/2/3/0"]
    MID["PREDIV, BASE, MEDIUM,<br/>HPERF/MPERF/LPERF and video/audio outputs"]
    DEV["SDIO, SPI0–4, I2C0–2 clock outputs"]
    GATE["Gate register bank<br/>PMGR0_BASE + 0x1010 .. +0x110C"]
    TIMER["TicksPerSec / timebase<br/>assigned the fixed 24 MHz constant"]
    PHY["USB PHY clock selection<br/>uses FrequencyBaseUsbPhy = fixed entry"]
    CONS["UART, SPI, H2FMI, display,<br/>USB PHY, MIPI, SDIO and DMA consumers"]

    REF48 -. "assumed by PLL formula" .-> PLL
    PLL --> ROOTS
    CFG --> CPU
    CFG --> MID
    CFG --> DEV
    ROOTS --> CPU
    ROOTS --> MID
    MID --> DEV
    FIX24 --> TIMER
    FIX24 --> PHY
    CPU --> CONS
    MID --> CONS
    DEV --> CONS
    GATE --> CONS
```

The graph combines explicit source relationships and source-level consumers;
it is not a validated silicon clock diagram. `PMGR0_BASE` is `0xBF100000`.
`clock.h` labels its definitions as S5L8730 clocks. This is a generic A4
source association, not proof of a board-specific Apple TV 2G mapping.

## PLL roots and runtime behavior

`clock_setup()` has its `clock_reset()`, `clock_init_perf()`, and four
`clock_setup_pll()` calls inside `if (0)`. Consequently the normal source path
does not run those PLL programming, reset, or performance-clock sequences.
The inactive block contains parameter tuples APLL `(P=6,M=200,S=1)`, MPLL
`(6,125,1)`, EPLL `(4,171,1)`, and VPLL `(2,64,5)`. Those are dead-code inputs,
not observed or active ATV2 PLL settings.

`clock_calculate_frequencies()` hard-codes
`CalculatedFrequencyTable[0] = 24000000`, then reads PLL configuration via
`calculate_pll_frequency()`. The calculation uses
`(M * CLOCK_BASE_HZ) / (P << S)` when the PLL enable bit is set;
`CLOCK_BASE_HZ` is a separate `48000000` source constant. No active path in
this implementation verifies either input against a board oscillator or
measured output. The code also has no explicit zero-`P` guard before the
division and `clock_setup_pll()` waits for the lock bit without a timeout.
These are source-level robustness concerns, not claims about observed failure.

The active `clock_init_clocks()` path writes all 48 words of
`clock_init_values[]` to the clock-control region beginning at
`PMGR0_BASE + 0x40`. Mux selection is bits 28–29; the source arrays in
`clocks[]` map the selected field to another clock-table index. Divider slots
use masks/shifts defined in `clock.c`. The source frequency routine divides
the selected parent frequency by the raw field value (and multiplies clock ID
5 by four); a zero divider field produces a calculated frequency of zero.
This describes the implementation's arithmetic, not the hardware encoding.

Notable conflicts and limits:

* `CLOCK_BASE_HZ` is 48 MHz, while the fixed clock entry and `TicksPerSec` are
  24 MHz. `FrequencyBaseFixed`, `FrequencyBaseTimebase`, and
  `FrequencyBaseUsbPhy` all return that fixed entry. Their real rates are
  unresolved.
* `FrequencyNand` returns table index 33, but `clocks[33]` is labelled
  `LPERF1`. `plat-a4/h2fmi.c` consumes the result as `nand_freq`. Whether this
  is an intentional alias or a mistaken label cannot be established from the
  source.
* `FrequencyBaseDisplay` exists in `includes/clock.h`, but
  `clock_get_frequency()` has no corresponding case and returns zero for it.
* The source-selected ATV2 initializer has zero divider fields on several
  derived entries. The source calculator consequently returns zero for those
  outputs; this is not a measurement that the underlying hardware clock is
  stopped.
* `clock_set_divisor()` masks the supplied field into the register and
  recalculates the frequency; it does not validate the divisor against a
  documented hardware encoding.

## Gate controller

`CLOCK_GATE_BASE` is `PMGR0_BASE + 0x1010`; IDs 0 through `CLOCK_GATE_MAX`
(`0x3f`) address words through `+0x110C`. `clock_gate_switch()` sets or clears
the low nibble and spins until that nibble equals the adjacent status nibble.
There is no timeout or error return. `clock_gate_reset()` pulses bit 31 only
for a small source-coded subset: IDs 22, 36, 39, and 41. H2FMI calls it for its
controller gate IDs.

`clock_gate_many()` loops while `num < CLOCK_GATE_MAX`, so its bulk path
skips ID 63. `clock_reset()` would enable default-mask IDs 1, 20, 21, 31, and
55 and disable the others, but that caller is inside the inactive `if (0)`
block. The debug command `enable_all_clocks` does include ID 63; it is not
called by normal startup.

The source contains several gate-name conflicts:

* `GPIO_CLOCKGATE` and `SPI1_CLOCKGATE` are both `0x2C`; the A4 GPIO setup
  does not switch that gate, while SPI1's gate is selected from its SPI table.
* `I2C0_CLOCKGATE` and `SDIO_CLOCKGATE` are both `0x24`, but A4 I2C setup uses
  table values `0x39`, `0x3A`, and `0x3B`.
* `TIMER_CLOCKGATE` (`0x25`) is defined but not switched in the A4 timer
  setup path.
* USB PHY gate `0x1D` is toggled by PMU charger-identification code; the USB
  OTG path separately uses gate `0x18`.

The complete source-indexed entries and their consumers are in
`docs/platform/clock-map.csv`.

## Clock and gate consumers

| Consumer | Source-defined dependency | Evidence and qualification |
| --- | --- | --- |
| Interrupt controller | No explicit clock-frequency accessor or gate switch was found in the A4 VIC setup/dispatch path | `plat-a4/interrupt.c`; absence of a source call does not prove that the VIC has no clock/reset dependency. No VIC clock gate is identified in the audited headers. |
| Timebase and event timing | `TicksPerSec` receives `CalculatedFrequencyTable[0]` (24 MHz); A4 timer does not switch the defined `TIMER_CLOCKGATE` | `plat-a4/clock.c:clock_setup`; `plat-a4/timer.c`; `plat-a4/event.c`. Rate and timer aliases remain unverified. |
| UART | Gates `0x30`–`0x36`; baud calculation chooses `FrequencyBasePeripheral` or `FrequencyBaseFixed` | `plat-a4/uart.c:uart_setup`, baud helper. Seven software instances do not prove ATV2 port wiring. |
| SPI | Gate IDs `0x2B`–`0x2F` are defined; `spi_setup()` enables only SPI0–SPI2. Rate selection uses fixed or peripheral frequency | `plat-a4/spi.c:spi_setup`; `plat-a4/includes/hardware/spi.h`. |
| I2C / PMU | I2C0–2 clock outputs are IDs 52–54; setup enables gates `0x39`–`0x3B`. PMU uses I2C bus 0 | `plat-a4/i2c.c:I2CInit`, `plat-a4/pmu.c:pmu_get_reg`, `pmu_write_reg`. Pin and header-gate conflicts are carried in `power-management.md`. |
| H2FMI | Controller gates `0x27/0x28` and `0x29/0x2A`; `FrequencyNand` maps to ID 33 (`LPERF1` label) | `plat-a4/h2fmi.c`; header last changed at `8acbb07b66360205494a7e37aa5d65f7cd71171e`. NAND is outside this audit's operational scope. |
| USB | OTG gate `0x18`; PHY gate `0x1D`; PHY clock selection uses the fixed 24 MHz table entry | `usb-synopsys/usb.c`, `plat-a4/usbphy.c`, `plat-a4/pmu.c`. Source selection is not evidence of actual PHY frequency. |
| Display | `configureLCDClock()` derives divisors from table entry 3 (EPLL), then writes clock IDs 14 and 36; several display gates are toggled | `plat-a4/clcd.c:configureLCDClock`, `displaypipe_init`. ATV2's selected 720p path returns before framebuffer setup; do not infer generic panel clock programming is reached on that target. |
| MIPI DSI | Gate `0x11`; initialization uses `TicksPerSec` in a calculation | `plat-a4/mipi_dsim.c:mipi_dsim_init`; generic A4 source does not establish ATV2 wiring. |
| cDMA | Gate `0x14` | `plat-a4/cdma.c`; no corresponding PLL rate API was found in its setup path. |
| GPIO and generic power block | GPIO gate macro `0x2C`; `power_setup()` register programming is disabled | `plat-a4/includes/hardware/gpio.h`, `plat-a4/power.c`. `0x2C` also names SPI1; no board-specific resolution was found. |

`platform_init()` calls `clock_setup()` before interrupt, timer, UART, I2C,
DMA, SPI, display, and PMU setup. It calls `i2c_setup()` before the two direct
PMU setup calls. This order is source-defined in `plat-a4/a4.c`; it does not
prove that every subsystem's power or clock prerequisites are complete.

## Linux Common Clock Framework comparison

| Linux component | Reusable source evidence | Missing before a Linux provider can be justified |
| --- | --- | --- |
| Common Clock Framework (CCF) fixed-rate clock | Source has a 24 MHz fixed-table entry | Actual reference rate and relationship to `CLOCK_BASE_HZ` are unverified. |
| CCF PLL clock | Four PLL register pairs, enable/lock bits, and a source formula are defined | PLL topology, rate formula, zero-field behavior, lock timeout, bootloader-owned state, and safe programming sequence are not validated. The source programming path is disabled. |
| CCF mux/divider clocks | 55 table entries, parent-index choices, masks/shifts, and ATV2-compiled mux/divider words | Parent identities and hardware field encodings need authoritative documentation or hardware validation; source indices include aliases and zero fields. |
| CCF gate clocks | Gate range, offsets, set/clear bits, polling behavior, and some consumer IDs exist | Gate-to-peripheral identities conflict; status semantics and gate 63 behavior are unverified; no shared provider/consumer framework is present. |
| Device clock consumers | UART, SPI, USB PHY, display, H2FMI and other code call fixed frequency/gate helpers | Consumers are raw-MMIO and mostly initialized through platform code; no device tree bindings or framework-managed dependency graph exists. |

No Linux clock provider is implemented or proposed by this audit. The
source-defined graph is insufficient to safely program the clocks.

## Unresolved clock questions

1. What are the actual reference oscillator and active PLL rates on Apple TV
   2G, and how do the 24 MHz and 48 MHz constants relate?
2. Which PMGR mux parents and divider encodings correspond to physical
   outputs, especially where a source field is zero or an entry is unnamed?
3. Are `FrequencyNand`/ID 33 and `LPERF1` intentional aliases?
4. What do the gate status nibble and bit-31 reset pulse mean, and does each
   source gate ID identify the named block on ATV2?
5. Are `POWER`, `TIMER`, and `PMGR0` genuinely aliases of one register window,
   or conflicting register definitions?
6. Which clock, gate, reset, and rail dependencies are board-specific rather
   than generic A4 assumptions?

No clock rate in this document is hardware-verified.
