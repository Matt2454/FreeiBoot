# A4 reset, clock, and power-management audit

## Scope and evidence

This is an offline source audit of generic A4 code selected by the Apple TV
2G build. It performs no hardware access and makes no claim that source
addresses, reset effects, PMU rails, or peripheral wiring have been verified
on Apple TV 2G.

The ATV2 target selects `CONFIG_ATV_2G` in `plat-a4/aTV2G.SConscript`; the
common A4 build supplies the same generic A4 platform sources to that target.
The audited clock, power, PMU, I2C, and USB PHY code has no ATV2-specific
clock-tree or PMU branch. Generic source selection is not board-level
evidence.

| Source | Key symbols | Last-change commit |
| --- | --- | --- |
| `plat-a4/a4.c` | `platform_init()`, `platform_shutdown()` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `plat-a4/clock.c` | `clock_setup()`, `clock_gate_switch()`, `clock_gate_reset()` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `plat-a4/includes/hardware/clock.h` | PMGR/PLL/clock/gate constants | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `plat-a4/power.c`, `plat-a4/includes/hardware/power.h` | `power_setup()`, `POWER_*` | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `plat-a4/pmu.c`, `plat-a4/includes/hardware/pmu.h` | PMU I2C, GPIO, LDO and shutdown helpers | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `plat-a4/i2c.c`, `plat-a4/includes/hardware/i2c.h` | `I2CInit[]`, I2C gate and GPIO definitions | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `plat-a4/usbphy.c`, `plat-a4/includes/hardware/usbphy.h` | PHY power/clock/reset writes | `aa15a383a3ac1c667a26a40602858f5ac1bdcef8` |
| `arch-arm/asmhelpers.sx` | `Reboot` A4 raw-register sequence | `e005a4b3936ea09f3f528eb40626db7e8b44632e` |
| `plat-a4/clcd.c` | `displaypipe_init()`, `configureLCDClock()` | `3706916bd295b72c287c8bd4d9f8c91b7f4a9e26` |
| `plat-a4/h2fmi.c` | H2FMI gate/reset and clock consumers | `8acbb07b66360205494a7e37aa5d65f7cd71171e` |

## Register-window conflict

Three hardware headers declare the same base:

* `PMGR0_BASE` in `plat-a4/includes/hardware/clock.h` is `0xBF100000`.
* `POWER` in `plat-a4/includes/hardware/power.h` is `0xBF100000`.
* `TIMER` in `plat-a4/includes/hardware/timer.h` is `0xBF100000`.

The named offsets overlap. Examples include clock PLL/APLL `+0x00` and
`POWER_CONFIG0 +0x00`; PLL MPLL `+0x08` and `POWER_SETSTATE +0x08`; PLL EPLL
`+0x10` and `POWER_OFFCTRL +0x10`; PLL `+0x20` and `POWER_CONFIG1 +0x20`;
clock controls beginning at `+0x40` and timer definitions inside the same
range. `POWER_ID` is at `+0x6000`.

The sources do not establish whether these are banks in a shared address
window, aliases, or conflicting definitions. In `power.c`, code that would
write power configuration and wait for `POWER_STATE` is inside `#if 0`; the
header does not define `POWER_STATE`. Active `power_setup()` simply returns
zero. The source therefore does not establish working SoC power-domain
control through this API.

Other active code does access the declared `POWER_ID` offset: `miu_setup()`
compares its epoch field with the chip-ID epoch, while `gpio_setup()` reads
bit 0 and writes a masked value back. Those accesses show source use of
`POWER + 0x6000`; they do not validate the unrelated overlapping power
configuration offsets or establish a power-domain interface.

## Startup and PMU sequence

`plat-a4/a4.c:platform_init()` orders the relevant calls as follows:

1. `arm_setup()`, `mmu_setup()`, task setup, MIU check, and `power_setup()`.
2. `clock_setup()`, then interrupt and GPIO setup.
3. Timer/event setup, UART, then `i2c_setup()`.
4. DMA, SPI, AES, and display setup.
5. After display, call `pmu_setup_gpio(0, 1, 1)` and
   `pmu_setup_ldo(10, 1800, 0, 1)`; their return values are not checked.

`plat-a4/pmu.c` defines `PMU_I2C_BUS` as 0 and addresses `PMU_SETADDR` /
`PMU_GETADDR` as `0xE9` / `0xE8`. `pmu_setup_ldo()` contains a 19-entry
source table with voltage-step and register/mask fields. Entry 10 is
source-programmed at 1800 mV by `platform_init()`, but no verified rail name
or board consumer is mapped to that index. The call is evidence of intended
source behavior only, not a measured rail voltage.

The PMU boot-stage helpers read/write PMU general-purpose registers. The
separate `pmu_poweroff()` path calls shutdown helpers, changes display
backlight state, and eventually writes a PMU power-off command before
spinning. It is not called by `platform_shutdown()` in the inspected A4
source. This audit did not execute it.

### PMU I2C pin and gate conflicts

`plat-a4/i2c.c:I2CInit[]` initializes bus 0 with SCL GPIO `0x904`, SDA GPIO
`0x903`, and clock gate `0x39`. The `I2CInfo` field order in
`includes/i2c.h` confirms the first literal is SCL and the second SDA.
However, `plat-a4/includes/hardware/i2c.h` declares
`I2C0_SCL_GPIO = 0xB02`, `I2C0_SDA_GPIO = 0xB03`, and
`I2C0_CLOCKGATE = 0x24`. These macros do not match the initializer values.
The implementation also names `SDIO_CLOCKGATE` as `0x24`, while the I2C
initializer uses gates `0x39`, `0x3A`, and `0x3B`.

Because PMU access uses I2C0, the PMU's source-level power configuration
depends on the `I2CInit[]` bus-0 pins and gate, not on independent
verification of the header's I2C0 macro values. The physical pinmux, gate
identity, and Apple TV 2G PMU connection remain unresolved.

## Reset mechanisms found in source

| Mechanism | Source behavior | Limit |
| --- | --- | --- |
| Generic `clock_gate_reset(gate)` | Pulses bit 31 at the gate word for the code-selected IDs 22, 36, 39, and 41 | No reset-controller register map or semantics are documented. H2FMI invokes it for gates 39 and 41. |
| USB PHY | `usb_phy_init()` sets PHY power/clock fields and pulses `ORSTCON_PHYSWRESET`; shutdown sets power-down fields and asserts that reset bit | PHY register semantics and actual electrical state are not hardware-verified. |
| USB OTG core | USB source writes the core soft-reset register during setup | Synopsys-derived register behavior and board wiring remain unverified. |
| SDIO | A4 SDIO code has controller reset handling | It is a peripheral-local reset, not a generic reset provider. |
| MIPI DSI | MIPI code performs local controller/PHY sequencing and disables gate `MIPI_DSIM_CLOCKGATE` after its path | Generic A4 implementation; ATV2 connectivity is not established. |
| A4 `Reboot` assembly | Under `CONFIG_A4`, writes literal addresses `0xBF10202C`, `0xBF102024`, and `0xBF102020` in a sequence | No matching named A4 reset-register definitions were identified; semantics and outcome are unresolved. |
| `power_setup()` | Its apparent device-off/configuration sequence is compiled out with `#if 0` | No active SoC reset/power-domain setup is established by this function. |
| PMU shutdown | `pmu_poweroff()` invokes the PMU-specific shutdown sequence | Separate path, not called from `platform_shutdown()`; not executed. |

The generic A4 header defines watchdog addresses at `0x3E300000` and
`0x3E300004`, while the A4 `Reboot` assembly uses the `0xBF102xxx` literals
above. The normal A4 `platform_shutdown()` has `wdt_disable()` commented out.
No A4 watchdog setup call was found in the inspected A4 startup path. The
relationship, if any, between the header watchdog and reboot literals is
unknown.

`platform_shutdown()` currently has DMA shutdown and watchdog disable
commented out, then disables caches and the MMU. No clock-tree shutdown,
PMU rail shutdown, or generic reset-controller shutdown is established by
that function.

## Subsystem dependency inventory

| Subsystem | Source-visible dependencies | ATV2 distinction / open point |
| --- | --- | --- |
| Interrupt controller | A4 VIC setup/dispatch has no explicit clock accessor or gate switch in the inspected source | Absence of a source call does not prove no external clock/reset prerequisite; no VIC gate mapping identified. |
| Timer/event | `clock_setup()` sets `TicksPerSec` to fixed table entry 0 (24 MHz); timer gate `0x25` is defined but unused in A4 timer setup | Rate and shared PMGR/TIMER aliases are unresolved; no timer hardware test. |
| UART | Gates `0x30`–`0x36`; baud helper uses peripheral or fixed frequency table entries | Generic seven-port source; no ATV2 pinmux/port proof. |
| SPI | Gate definitions `0x2B`–`0x2F`; `spi_setup()` enables SPI0–2 and chooses source clock via fixed/peripheral helper | No ATV2 board device mapping. |
| I2C / PMU | I2C bus 0–2, initializer gates `0x39`–`0x3B`; PMU bus 0 at source addresses `0xE8/0xE9` | Header pin/gate values conflict with active initializer; no rail-to-consumer table. |
| DMA / cDMA | cDMA gate `0x14`; platform shutdown call is commented out | No complete clock/power shutdown dependency is established. |
| USB OTG / PHY | OTG gate `0x18`, PHY gate `0x1D`; PHY clock helper consumes fixed entry 0; controller and PHY have separate soft resets | A4 selects generic PHY code; actual source frequency and ATV2 wiring are unknown. |
| Display | Generic LCD path uses gates `0x0B`, `0x12`, `0x0F`, `0x13`, `0x0D`, and `0x3E`; clock helper reads table entry 3 | ATV2's selected 720p display path returns before framebuffer setup. The generic clock programming path is not evidence it executes on ATV2. |
| MIPI DSI | Gate `0x11`; timing code also consumes `TicksPerSec` | Generic source presence does not prove ATV2 panel or DSI connection. |
| H2FMI | H2FMI0/1 use gates `0x27/0x28` and `0x29/0x2A`; reset helper pulses selected gate bit | Source clock accessor uses index 33 labelled `LPERF1`; NAND is not part of this milestone's operations. |
| GPIO / SoC power | GPIO macro names `0x2C`; `power_setup()` has no active register writes | `0x2C` also names SPI1; no dedicated A4 power-controller provider. |

See `docs/platform/clocks.md` and `docs/platform/clock-map.csv` for the
source-indexed clock graph and gate inventory.

## Linux framework compatibility matrix

| Linux framework | Source analogue | Audit assessment |
| --- | --- | --- |
| Common Clock Framework | PLL, mux/divider table, and gate functions in `plat-a4/clock.c` | A conceptual provider could model these classes, but parent identities, rates, encodings, aliases, and status semantics are unresolved. Current code is direct MMIO, not CCF-managed. |
| Reset controller | Bit-31 gate pulse and peripheral-local USB/SDIO/MIPI reset sequences | No complete reset-ID map, common reset provider, or validated reset sequence exists in the source evidence. |
| Regulator framework | PMU `pmu_setup_ldo()` voltage-step/register table and `pmu_setup_gpio()` | Could resemble regulator and GPIO providers, but PMU identity, rail names, consumer mapping, voltage ranges/steps, bus wiring, and board sequencing are unverified. |
| Power domains | `POWER_*` declarations and disabled `power_setup()` body | No active domain state implementation is demonstrated; overlapping `PMGR0`, `POWER`, and `TIMER` definitions prevent a safe register model. |
| Device links / runtime PM | Startup order and per-device gate toggles | Dependencies are implicit in platform init; no declared graph, runtime-PM state, or balanced teardown is established. |

These are compatibility observations only. This audit does not implement a
Linux driver or recommend enabling the disabled legacy handoff.

## Unresolved questions

1. Are `PMGR0`, `POWER`, and `TIMER` distinct blocks in one address window,
   aliases, or conflicting source definitions?
2. What are the real PMU identity, bus-0 pins/gate, LDO rail names, and
   peripheral consumers on Apple TV 2G?
3. What do the raw A4 reboot writes at `0xBF102020`, `0xBF102024`, and
   `0xBF10202C` control, and how do they relate to watchdog definitions?
4. What are the valid reset IDs, reset pulse semantics, and required clock or
   power ordering for each peripheral?
5. Which subsystem clocks, gates, or PMU rails are required for an ATV2
   Linux boot, rather than merely present in generic A4 source?
6. Which resources must remain enabled for a safe shutdown, given the
   commented-out cDMA and watchdog shutdown calls?

All findings are source-verified only. Hardware-verified facts: none.
