# A4 UART audit

## Evidence boundary

This is an offline source audit of snapshot
`b19c5ca50c9885f688b998b36138e06cc05d0157`. The UART addresses, register
layout, clock rate, and behavior are source evidence only. Generic A4
definitions do not show which port or pins, if any, are routed to an Apple TV
2G connector.

## Register map and initialization

`plat-a4/includes/hardware/uart.h` defines seven logical UARTs from
`UART=0x82500000`, at `0x100000` increments through UART6. Each uses the
source-defined register layout:

| Offset | Register |
| --- | --- |
| `+0x00` / `+0x04` | `ULCON` / `UCON` |
| `+0x08` / `+0x0C` | `UFCON` / `UMCON` |
| `+0x10` / `+0x14` | `UTRSTAT` / `UERSTAT` |
| `+0x18` / `+0x1C` | `UFSTAT` / `UMSTAT` |
| `+0x20` / `+0x24` | `UTXH` / `URXH` |
| `+0x28` / `+0x2C` | `UBAUD` / `UDIVSLOT` |

`uart_setup()` (`plat-a4/uart.c`) enables clock gates `0x30–0x36`, selects
external UCLK0 and sample rate 16, configures 8-bit frames (except UART5,
which uses `UART_ULCON_UNKN=0x7`), enables FIFOs, and initially selects polling
mode. It configures flow control off for UART0 and on for UART1–6. It then
installs and enables IRQs `0x16–0x1C`; UART0 is explicitly switched to
interrupt receive mode with a `0x400`-byte buffer. The UART transmit path
remains polling and waits for CTS on ports configured for flow control.

`uart_set_baud_rate()` chooses the peripheral clock only for PCLK mode;
otherwise it uses `FrequencyBaseFixed`, currently a source constant of
24 MHz. The divisor is written to `UBAUD`. Although `UDIVSLOT` appears in the
register map and `HWUarts`, the A4 baud-setting code does not program it.
Consequently, 115200 baud and other calculated rates are not measurements of
the physical UART clock or output.

## Console capabilities supported by source

- `util.c:uartPrint()` sends output through `uart_write(0, ...)` and converts
  newline characters to CRLF.
- `uart_printf_handler()` sends formatted log output through that UART0 path
  after UART initialization.
- `uart_setup()` enables interrupt-driven UART0 receive into a ring buffer and
  starts the UART command-reader task. The source therefore supports a UART0
  command-input path as software behavior.
- `uart_write()` polls FIFO/empty status for transmit; it is not evidence of
  TX-interrupt support.
- Other logical ports have setup and polling APIs, but no source evidence
  identifies their physical connections on Apple TV 2G.

No UART-specific pinmux configuration was found in the A4 UART setup path.
The shared platform initializes GPIO before UART; this does not establish
which GPIO pins are UART signals. The source also does not establish external
clock frequency, voltage, connector, or a usable Apple TV 2G serial console.
`uart_setup()` contains no direct PMU/power-management call; `platform_init()`
does run the generic `power_setup()` before GPIO and UART initialization.

## Linux serial-driver compatibility

The register names and offsets resemble a Samsung S3C/S5P-style UART, making
that driver family a useful investigation lead. This is not an exact IP
identification: the repository does not include Linux serial-driver source,
and does not establish generation-specific status clearing, baud divisor
semantics, clock topology, pinmux, or board routing. The register layout is
not a 16550 layout, so a `serial8250` match is not supported by this source
evidence. Treat a Samsung driver as an unverified candidate, not drop-in
compatibility.

## Dependencies and unresolved questions

- UART clock gates are explicitly enabled in `uart_setup()`, after
  `clock_setup()`. Baud calculations depend on the clock table's fixed 24 MHz
  source value when using UCLK0.
- `uart_read()` timeouts use `timer_get_system_microtime()`, so polling reads
  depend on the timer/timebase assumptions documented in [timers.md](./timers.md).
- UART setup does not configure a UART-specific GPIO pinmux, and the generic
  A4 source does not identify a board-routed port.
- UART5's `ULCON` value is explicitly marked unknown. Flow control on UART1–6
  can block writes waiting for CTS; physical CTS availability is not known.
- The source writes values back to `UTRSTAT` and `UERSTAT` in the IRQ handler.
  Whether these registers are write-one-to-clear, read-to-clear, or otherwise
  handled is not documented or hardware-verified.
- `platform_shutdown()` has no UART teardown path.

## Source provenance

Audit snapshot: `b19c5ca50c9885f688b998b36138e06cc05d0157`. Source files below
were last changed by `aa15a383a3ac1c667a26a40602858f5ac1bdcef8`.

| Source file | Symbols / evidence |
| --- | --- |
| `plat-a4/includes/hardware/uart.h` | `UART`, UART0–6 bases, register offsets, `UART_CLOCKGATE`, `UART_INTERRUPT` |
| `plat-a4/uart.c` | `uart_setup`, `uartIRQHandler`, `uart_set_baud_rate`, `uart_write`, `uart_read`, mode and flow-control behavior |
| `util.c` | `uartPrint`, UART0 output and newline conversion |
| `plat-a4/clock.c`; `plat-a4/includes/hardware/clock.h` | fixed-frequency source and `FrequencyBaseFixed` |
| `plat-a4/a4.c` | GPIO-before-UART startup order and absence of UART shutdown |
