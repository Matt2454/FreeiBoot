# A4 timer and event audit

## Evidence boundary and topology

This is an offline source audit of snapshot
`b19c5ca50c9885f688b998b36138e06cc05d0157`. Register addresses, rates, and
hardware behavior below are source claims only; no physical timer or clock
was measured.

`plat-a4/includes/hardware/timer.h` defines `TIMER` as `0xBF100000`, the same
base as `PMGR0_BASE` and `POWER`. Its seven programmable timer structures use
offsets `0x00`, `0x20`, `0x40`, `0x60`, `0xA0`, `0xC0`, and `0xE0`, with
per-timer configuration, state, count buffers, prescaler, and an unknown
register at offsets `+0x00` through `+0x14`. These overlap named clock/PLL
registers in the same declared window. The source does not establish whether
these are aliases, a shared register space, or conflicting definitions.

The same header defines a raw timebase at `TIMER + 0x2000/+0x2004`, plus event
count and control addresses `0xBF102008` and `0xBF102010`. It also defines
`TIMER_IRQ=0x06`, `EventTimer=4`, and `TIMER_CLOCKGATE=0x25`. The header retains
a commented alternative using IRQ `0x05` and event addresses
`0xBF10200C/0xBF102014`. The A4 event implementation uses the uncommented
`0x06`/`0xBF102008`/`0xBF102010` definitions; `EventTimer` and
`TIMER_CLOCKGATE` have no use in the A4 timer/event implementation.

`timer_setup()` (`plat-a4/timer.c`) writes raw values to `0xBF101000` and
`0xBF101200–0xBF101234`, and sets bit 31 at `0xBF500004`. The source comment
itself says “Let's just assume this is timer setup.” The raw writes are
therefore inventoried, not assigned undocumented semantics.

## Startup and event operation

`platform_init()` (`plat-a4/a4.c`) calls `power_setup()`, `clock_setup()`,
`interrupt_setup()`, `gpio_setup()`, `timer_setup()`, `event_setup()`, then
`uart_setup()` and later bus/DMA/SPI setup. This is the source order; it does
not prove that timer clocks or IRQ wiring are valid.

- `clock_setup()` sets `CalculatedFrequencyTable[0]` to a source constant of
  24 MHz, maps `FrequencyBaseFixed` and `FrequencyBaseTimebase` to that entry,
  and assigns `TicksPerSec` from it. Its PLL reset/programming block is behind
  `if (0)`; `clock_init_clocks()` and source-derived frequency calculation
  still run.
- `timer_get_rtc_ticks()` reads high/low/high at `TIMER + 0x2004`,
  `TIMER + 0x2000`, and `TIMER + 0x2004` until the high values match. It
  returns the assembled 64-bit count and `TicksPerSec` as its seconds divisor.
  This is a software consistency technique, not proof of monotonicity,
  counter width, or a 24 MHz physical rate.
- `event_setup()` sets `RTCHasInit`, initializes the event list, writes
  `TIMER_STATE_MANUALUPDATE` to `TIMER_REGISTER_TICK`, and installs/enables
  `TIMER_IRQ`. `event_add()` converts a microsecond deadline using
  `TicksPerSec / 1,000,000`, writes the countdown to `TIMER_REGISTER`, then
  starts the event timer. The handler manually updates the timer and dispatches
  expired events.
- The generic `timer_init()` / `timer_on_off()` APIs describe seven timers, but
  no A4 callsite of `timer_init()` or `timer_on_off()` outside their own
  definitions was found. The active event path writes its separate raw
  registers directly.
- `platform_shutdown()` does not call `timer_stop_all()` or disable the event
  IRQ. No A4 teardown for the timebase/event path was found.

## Frequency, gate, and alias findings

1. **Shared-base register conflict — high priority.** `TIMER`,
   `PMGR0_BASE`, and `POWER` all declare `0xBF100000`. Timer channel offsets
   overlap PLL and clock-control definitions. The timer raw setup addresses
   around `0xBF101000` are also near the clock-gate register window. The
   underlying physical map cannot be resolved from these source definitions.
2. **Frequency assumption — high priority.** Event conversion and
   `timer_get_system_microtime()` rely on `TicksPerSec=24,000,000` from a fixed
   source constant. `CLOCK_BASE_HZ` is separately 48 MHz for PLL calculations;
   this is not by itself a contradiction, but the actual input and timer rate
   are unverified.
3. **Clock gate — unresolved.** `TIMER_CLOCKGATE=0x25` is declared, but A4
   `timer_setup()` and `event_setup()` do not call `clock_gate_switch()` for
   it. Timer operation may rely on inherited state or another undocumented
   path.
4. **IRQ and register alternatives — unresolved.** The active source selects
   IRQ 6 and one register pair, while the header preserves IRQ 5 and a second
   pair in a comment. No source history or device evidence establishes which
   set is correct for Apple TV 2G.
5. **No named standard timer IP match.** The source supports the conceptual
   Linux clocksource/clockevent roles, but no exact standard timer block or
   compatible Linux timer driver is established.

## Linux compatibility candidate

| Linux mechanism | A4 evidence | Required proof before use |
| --- | --- | --- |
| Clocksource | High/low raw counter read with rollover retry; reported frequency from `TicksPerSec`. | Counter semantics, true rate, stability across clock changes, and address alias resolved. |
| Clockevent | Separate countdown/control registers and IRQ `0x06`; microsecond deadlines converted to ticks. | IRQ routing/acknowledgement, timer mode, reload behavior, minimum/maximum delta, rate, and clock gate verified. |
| Standard IP-specific timer driver | None identified. | Match the exact A4 timer IP and register semantics to an existing Linux driver; otherwise a dedicated driver would be needed. |

These are Linux framework roles, not a finding of drop-in driver compatibility.
The [IRQ audit](./interrupt-controller.md) discusses IRQ-controller matching.

## Source provenance

Audit snapshot: `b19c5ca50c9885f688b998b36138e06cc05d0157`. Source files below
were last changed by `aa15a383a3ac1c667a26a40602858f5ac1bdcef8`.

| Source file | Symbols / evidence |
| --- | --- |
| `plat-a4/includes/hardware/timer.h` | `TIMER`, `TIMER_0`–`TIMER_6`, tick/event register offsets, `TIMER_IRQ`, alternate commented IRQ/registers, `EventTimer`, `TIMER_CLOCKGATE` |
| `plat-a4/timer.c` | `timer_setup`, `timer_init`, `timer_stop_all`, `timer_on_off`, `timer_get_rtc_ticks`, `timer_get_system_microtime` |
| `plat-a4/event.c` | `event_setup`, `event_add`, `eventTimerHandler`, direct event-register programming |
| `plat-a4/clock.c`; `plat-a4/includes/hardware/clock.h` | `clock_setup`, `clock_get_frequency`, `CalculatedFrequencyTable[0]`, `TicksPerSec`, `CLOCK_BASE_HZ` |
| `plat-a4/a4.c` | `platform_init`, `platform_shutdown` |
