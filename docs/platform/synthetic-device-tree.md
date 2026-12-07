# M3.3 — Validation-only synthetic Device Tree

## Scope and non-claims

M3.3 builds a tiny FDT solely to exercise the pinned host compiler, DTB format
parser, metadata reporting, and deterministic-build checks. It is not a board
description, a Linux boot input, or a deployable artifact.

[`config/device-tree/synthetic-validation.dts`](../../config/device-tree/synthetic-validation.dts)
contains only `/` and `/chosen`, with the marker
`a4linux,scope = "validation-only"`. It deliberately has no `compatible`,
`model`, CPU, memory, `reg`, `ranges`, interrupt, clock, pinctrl, DMA, storage,
display, USB, Ethernet, or other peripheral property or node. The reserve map
is empty. It contains no physical addresses, IRQ mappings, or Apple TV-specific
information. The marker is synthetic and is not intended for kernel driver
matching.

The FDT header reports version 17, last-compatible version 16, and boot CPU
metadata zero. The zero is the DTC-generated default for this fixture; it is
not a CPU identifier or hardware claim. The output is not connected to the
FreeiBoot build, boot path, or Linux handoff. No firmware or hardware was
accessed.

## Pinned compiler and package provenance

CI obtains DTC from the existing signed Ubuntu Noble snapshot
`20261207T000000Z`; the exact package versions and SHA-256 digests are recorded
in [`kernel-toolchain-provenance.json`](kernel-toolchain-provenance.json).
APT verifies package hashes against the snapshot's signed package indexes. The
three downloaded package archives were independently matched to those hashes:

| Package | Version | SHA-256 |
| --- | --- | --- |
| `device-tree-compiler` | `1.7.0-2build1` | `b2c1e8c86f18b6bda26408f92bfb9ec1a1e40bfdc41f1034600ccd68e82d2ed7` |
| `libfdt1` | `1.7.0-2build1` | `274d20dfab9d6b216b5de85446a93f6ce5b2cd82c847b8dfdc508577f76eb96a` |
| `libyaml-0-2` | `0.2.5-1build1` | `f5271b120d936dcc7ddf17b9e718df41d55386a6075555d0c634925eaef0b2ac` |

The compiler identifies as upstream DTC `1.7.0`. Package copyright notices
identify DTC as GPL-2.0-or-later, `libfdt` as GPL-2.0-or-later or BSD-2-Clause,
and libyaml as MIT. These are host-only dependencies; no DTC package or source
is copied into FreeiBoot or redistributed by this work. The exact notices are
in `/usr/share/doc/device-tree-compiler/copyright`,
`/usr/share/doc/libfdt1/copyright`, and
`/usr/share/doc/libyaml-0-2/copyright` for the pinned package set.

## Build and validation

Run the host-side builder in a new directory outside the repository:

```sh
python3 scripts/build-synthetic-dtb.py --output /tmp/a4linux-dtb-replica-a
python3 scripts/validate-synthetic-dtb.py /tmp/a4linux-dtb-replica-a/synthetic-validation.dtb
```

The builder checks the dependency manifest, verifies the DTC upstream version,
uses fixed locale/timezone settings, sorts nodes and properties, and compiles
with `-V 17`. The validator independently checks FDT header and block bounds,
alignment, structure tokens, strings, empty reserve map, tree paths, permitted
properties, and the exact non-deployable scope marker. It emits machine-readable
JSON with a structured error code on rejection.

Negative automated tests cover malformed/truncated headers, unsupported FDT
versions, out-of-bounds blocks, unknown structure tokens, extra memory-shaped
nodes, hardware-shaped properties, and invalid scope markers. The negative
node/property cases are generated only in temporary test fixtures; they are
not included in the synthetic DT source or build output.

Compilation is deterministic for the pinned source/compiler with
`dtc -I dts -O dtb -V 17 -s`. The temporary `.dtb` is not committed; CI stores
only the build reports and compares the SHA-256 values produced by two clean
independent build jobs.

## Results

Two independent local builds using the hash-verified DTC package produced the
same output:

| Replica | DTB size | SHA-256 |
| --- | ---: | --- |
| A | 130 bytes | `a8792e0a620b43f39ca80e670b4962b76c58e82a547b9baed4b91d36b6764841` |
| B | 130 bytes | `a8792e0a620b43f39ca80e670b4962b76c58e82a547b9baed4b91d36b6764841` |

The source DTS SHA-256 is
`d9cab29b8e6dff8f96a033128b36e01aeab80a7ecca1713a3c897404829fdde7`.
Both outputs validate as FDT version 17 with exactly two nodes, no reserved
address ranges, and `deployable: false`. Final CI run
[47818140473](https://github.com/Matt2454/FreeiBoot/actions/runs/47818140473)
passed all jobs, including two independent DTB builds. Both CI reports record
130 bytes and the same SHA-256
`a8792e0a620b43f39ca80e670b4962b76c58e82a547b9baed4b91d36b6764841`.

## M3.2 local-versus-CI configuration hash investigation

The M3.2 local effective `.config` hash was
`e6a5cb5f870117204f0c09860ad81c359cbe813e63dcd5c30c28898cdce9023c`; both
independent CI replicas reported
`2c5f7db234c714fa746a001d3cc1c7f6c1fd3fa0a5695a016dbb40c955ce90c1`. The
source archive, Linux commit, config fragment hash, Arm cross-toolchain
archive/compiler, and final `vmlinux` hash matched. This establishes that the
difference is in the generated config text but does not identify which
configuration symbols differed.

For this investigation, the pinned kernel source and Arm toolchain were
reverified and Kconfig was rerun on the recorded local host. The generated
local `.config` again hashes to
`e6a5cb5f870117204f0c09860ad81c359cbe813e63dcd5c30c28898cdce9023c`, matching
the M3.2 local report. This reproduces the local side of the discrepancy.

The line-by-line comparison found exactly these differences:

| Config fields | Local | CI |
| --- | --- | --- |
| `CONFIG_RUSTC_VERSION` | `0` | `110001` (Rust `1.100.1`) |
| `CONFIG_RUSTC_LLVM_VERSION` | `0` | `230105` (LLVM `23.1.5`) |
| Six `CONFIG_RUSTC_HAS_*` feature flags | unset | `y` |

This root cause is source-verified in the pinned Linux source
`v6.18.67`, commit `18432203ad73e7a43af5a25973d8c8f0746a8121`:
`init/Kconfig:63` and `:81` define version symbols using Rust compiler
probes; `scripts/Kconfig.include:74–75` calls
`scripts/rustc-version.sh` and `scripts/rustc-llvm-version.sh`;
`init/Kconfig:155–171` derives the six feature flags from Rust version
thresholds; and the top-level `Makefile:539` defaults `RUSTC` to `rustc`.
The local environment has no `rustc`; the CI-generated values prove that the
hosted runner found and queried Rust 1.100.1/LLVM 23.1.5. The generated ARM
configs do not enable `CONFIG_RUST`, and `Kbuild:103` only adds the kernel
`rust/` subtree when `CONFIG_RUST` is enabled. Thus this ambient host compiler
changed metadata and Rust capability symbols, but did not change the generic
ARM kernel binary. Both environments produced identical `vmlinux` SHA-256
`9ad76e5a942b03101e65875baf6d620c2b33b2d9637efe01b392fcca053dd5df`.

M3.3 fixes the unnecessary host input by passing
`RUSTC=/usr/bin/false` on each Kbuild command line; this is necessary because
the top-level Makefile itself assigns `RUSTC=rustc`, which would override an
environment-only setting. This bypasses the runner-installed Rust compiler.
A local Kconfig rerun with the command-line override retains the local hash
`e6a5cb5f870117204f0c09860ad81c359cbe813e63dcd5c30c28898cdce9023c`. The
final M3.3 run
[47818140473](https://github.com/Matt2454/FreeiBoot/actions/runs/47818140473)
confirms both independent CI configs have that same hash and match the local
file byte-for-byte. The config discrepancy is resolved. Uploaded
`effective-config.txt` files are short-lived CI diagnostics, not checked-in
or platform-specific configuration.

## Boundary

This deliverable validates a synthetic FDT encoding only. It does not describe
Apple TV 2G, supply Linux with memory or hardware topology, establish Linux
kernel bootability, authorize a load address, or enable any firmware handoff.
The Apple TV 2G handoff remains disabled.
