# M2.8 — Final platform review

## Review scope and disposition

This review covers the M2.1–M2.7 deliverables on branch
`a4linux/m2-platform-audit`, at review base
`9e6637ae4eccf81a8bd9d0f4c14f38e11795d6e3`. The underlying FreeiBoot source
claims cite the snapshot and per-file commits in the individual audits; the
review did not inspect hardware or execute the firmware. The review did not
start M3 implementation.

**Disposition:** the audits are internally useful and generally distinguish
source evidence from board evidence. No M2 document establishes Apple TV 2G
hardware behavior. M3 may proceed only as non-deployable software preparation
under the bounded plan in [`../plans/m3-kernel-port.md`](../plans/m3-kernel-port.md).
M4 handoff design, M5 hardware-specific driver implementation, and M6
distribution remain **NO-GO** until their separate evidence and authorization
gates are met. The Apple TV 2G `kBootLinux` `ENOTSUP` guard must remain.

## Review method and validation

- Read the M2 memory/MMIO, startup/MMU, interrupt/timer/UART, clock/power,
  peripheral, Linux compatibility, and validator reports and their CSV
  companions.
- Cross-checked the table shapes: MMIO 21 data rows/8 columns; IRQ 17/10;
  clock 83/14; peripheral 19/12; Linux driver map 21/10. Each table parsed
  with a consistent row width.
- Checked source path/commit provenance and the lifecycle statements against
  the named repository source. The lifecycle facts are static source evidence;
  nothing was run on device.
- Resolved the stable tag references from the Linux stable Git repository.
  The M2.6 hashes are the peeled commit IDs for `v6.18.67`,
  `v6.12.121`, and `v6.6.164`, respectively. The LTS release dates and
  projected support windows agree with the kernel.org release listing checked
  on 2026-12-07. The recommendation is a software maintenance choice, not
  device-compatibility evidence.
- Checked representative Linux source/binding paths, compatible strings, and
  SPDX headers at `v6.18.67`. The conditional VIC, Apple S5L UART, DWC2, and
  SDHCI candidates remain candidates only; source resemblance does not prove
  A4 or Apple TV 2G compatibility.
- GitHub Actions run [47795621969](https://github.com/Matt2454/FreeiBoot/actions/runs/47795621969)
  for M2.7 completed successfully for layout tests, mocked-storage
  regressions, both clean ARM build replicas, and the checksum comparison.
  Independent local M2.7 builds also matched. These results validate source
  reproducibility and static checks only.

## M2.1–M2.7 technical review

| Milestone | Review finding | Qualification / action |
| --- | --- | --- |
| M2.1 memory and MMIO | The audit correctly distinguishes source-defined `[0x40000000, 0x50000000)` from a confirmed ATV2 physical map, and records the broad identity/high-alias mappings and shared MMIO definitions. | Keep every such range labelled source-derived. External teardown evidence for RAM capacity does not establish physical base, usable extent, carveouts, or ownership. |
| M2.2 startup, MMU, and handoff | ELF/link addresses, page-table/stack conventions, cache/MMU source operations, and missing DMA shutdown are described as source observations rather than proof of a safe kernel entry. | No DT handoff or deployable layout follows from the ELF inspection. Preserve `ENOTSUP`; transition ordering and inherited CPU state remain blockers. |
| M2.3 interrupt, timer, and UART | Candidate VIC topology, IRQ inventory, timer frequency/register alternatives, and UART register resemblance are appropriately qualified. | The PL192 identity, IRQ mapping, 24 MHz rate, UART IP, and exposed port remain unverified. IRQ `0x33`/DMA channel-3 number reuse is a source collision, not proof of shared physical routing. |
| M2.4 clock and power | The audit identifies the `PMGR0_BASE`/`POWER`/`TIMER` overlap, inactive PLL programming, gate-name collisions, I2C pin/gate conflicts, and inactive `power_setup()` path. | Do not resolve those definitions by choosing one source constant. They block clock, reset, regulator, power-domain, and timer DT descriptions until authoritative evidence exists. |
| M2.5 peripheral inventory | The source-selection and lifecycle distinctions are strong: source presence is not board wiring, ATV2 display exits early, SDIO is explicit-command-only, and Ethernet/HDMI/audio/IR routes are unknown. | Product/teardown statements remain external documentary claims. The inventory does not select compatible strings or establish a working peripheral. |
| M2.6 Linux compatibility | Driver and binding paths, version comparison, and file-level license examples are traceable. Exact peeled stable commits and sampled compatible/SPDX claims were independently checked. | Keep all reuse conditional. Do not copy code or infer a binding from register similarity. For future reuse, re-check each exact source file's SPDX terms and the rights of FreeiBoot code separately. |
| M2.7 layout validator | The validator keeps physical, virtual, and file-offset intervals distinct and rejects non-synthetic evidence. Independent review found that an empty layout with no memory region could nevertheless return valid. | M2.8 adds a required valid `memory` region and a negative regression test. The validator still validates synthetic consistency only; it is not a hardware map or a boot configuration. |

### Inventory consistency

The map row counts and widths agree with the CSV headers. Shared claims remain
consistent across the MMIO, IRQ, clock, and peripheral inventories:

- The timer uses source IRQ `0x06`; the alternate IRQ/register pair remains a
  commented source definition, not an alternative validated configuration.
- UART source setup describes seven software instances, but no inventory
  promotes one to a proven ATV2 connector.
- SDIO remains an explicit-command source path; it is not an initialized
  ATV2 WLAN path.
- The source-defined watchdog/DMA number collision is carried through the IRQ
  audit without claiming physical contention.
- Display source selection and early return are consistently distinguished
  from a framebuffer or HDMI implementation.
- H2FMI/NAND is identified as selected and initialized by ordinary module
  startup, while storage operations were not performed during M2.

Priority labels vary by document because they describe different bring-up
scopes; they are sequencing judgments, not verified hardware requirements.
The common prerequisites—RAM ownership, CPU entry state, IRQ, timer, clocks,
and a proven console—remain the controlling dependencies.

### Upstream revision and license review

M2.6's three recorded hashes are correct peeled commit IDs for the stable tags:

| Tag | Peeled commit | Projected upstream support end |
| --- | --- | --- |
| `v6.18.67` | `18432203ad73e7a43af5a25973d8c8f0746a8121` | December 2028 |
| `v6.12.121` | `9d1a0a88d90ae4f45ec1a123b0a20ffd35ae54e4` | December 2028 |
| `v6.6.164` | `5988c32aec6c8c13172e7cbec889a6f68e1baf6c` | December 2027 |

The `v6.18.67` source confirms, among the sampled claims,
`irq-vic.c` (`GPL-2.0-or-later`), `samsung_tty.c` (`GPL-2.0`),
`dwc2/platform.c` (`GPL-2.0+ OR BSD-3-Clause`), `sdhci.c`
(`GPL-2.0-or-later`), `sdhci-pltfm.c` (`GPL-2.0-only`), and the cited
bindings' SPDX identifiers. The Linux tree's `COPYING` states its baseline
as `GPL-2.0 WITH Linux-syscall-note` and explicitly says other licenses may
apply. It is not a substitute for checking each file header. The FreeiBoot
top-level GPL-3 license and mixed per-file provenance remain a separate
constraint; no license compatibility conclusion for a future combined work
is made here.

Sources checked: [kernel.org active releases](https://www.kernel.org/releases.html);
stable tag refs in `git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git`;
[`irq-vic.c` at the pinned revision](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/irqchip/irq-vic.c?id=18432203ad73e7a43af5a25973d8c8f0746a8121);
[`samsung_tty.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/tty/serial/samsung_tty.c?id=18432203ad73e7a43af5a25973d8c8f0746a8121);
[`samsung_uart.yaml`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/Documentation/devicetree/bindings/serial/samsung_uart.yaml?id=18432203ad73e7a43af5a25973d8c8f0746a8121);
[`dwc2/platform.c`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/drivers/usb/dwc2/platform.c?id=18432203ad73e7a43af5a25973d8c8f0746a8121);
and [`COPYING`](https://git.kernel.org/pub/scm/linux/kernel/git/stable/linux.git/tree/COPYING?id=18432203ad73e7a43af5a25973d8c8f0746a8121).

## Automatic storage and DMA lifecycle

**Source-verified lifecycle:** `plat-a4/h2fmi.c::h2fmi_init` is registered
with `MODULE_INIT`. `init.c::init_modules` executes ordinary module
initializers, and `openiboot.c::OpenIBootConsole` calls it. The H2FMI
initializer resets both buses, reads chip IDs, and proceeds to VFL/FTL
detection. Therefore a normal firmware startup path can touch NAND without
an explicit interactive storage command. This is not a claim that the M2
audit executed that path. Future software-only Linux build work must not
invoke the firmware or start this module lifecycle.

**Source-verified DMA gaps:** `plat-a4/a4.c::platform_shutdown` leaves
`dma_shutdown()` commented out; the A4 cDMA implementation provides channel
operations but no platform-wide shutdown. `usb-synopsys/usb.c::usb_start`
sets `GAHBCFG_DMAEN`; ACM registers `acm_start` as an ordinary module, while
no module-exit registration wires `acm_stop` or `usb_shutdown` into
`exit_modules`. The existence of `usb_shutdown()` does not establish that it
runs at handoff or drains active DMA. Accordingly, no future handoff can
claim bus-master quiescence from the current source.

No DMA ownership, active channel state, or NAND operation was observed.
NAND/H2FMI/VFL/YAFTL remain excluded from the initial RAM-only path and from
all M3 tests.

## Final M2 review findings

No M2 source change is recommended beyond the M2.8 validator guard. The
unresolved facts and required evidence are consolidated in
[`unresolved-findings.md`](./unresolved-findings.md). The dependency-ordered,
non-deployable software plan for M3 is
[`../plans/m3-kernel-port.md`](../plans/m3-kernel-port.md).

The M2 evidence supports offline build preparation only. A passing build,
test suite, CI run, source audit, or synthetic layout must never be reported
as evidence that Apple TV 2G hardware works.
