# M3 — Dependency-based kernel preparation plan

## Scope and non-goals

This is a plan only; M3 implementation does not begin in M2.8 or M2.9. The proposed
work is host-side and non-deployable: pin a Linux source revision, build an
ARM32 kernel, build a validation-only empty/synthetic DTB and an in-memory
initramfs, and run static layout tests. It must not create an Apple TV 2G
hardware memory map, claim a peripheral compatible, boot on hardware, or alter
the existing firmware path.

Keep the `CONFIG_ATV_2G` Linux handoff disabled (`ENOTSUP`). Do not execute
FreeiBoot firmware during M3: its normal module initialization includes
`h2fmi_init`, which can reset H2FMI and read NAND chip IDs. Do not access
physical hardware, flash, write NAND, or use storage from the initial payload.

M3 may start only after the M2.8 review and M2.9 remediation CI checks are
green. M3.1 must pin CI dependencies before kernel build work. Its output is
evidence of a reproducible software build only, not ATV2 compatibility.

M3.1's source, toolchain, license, checksum, and CI pins are documented in
[`../platform/kernel-toolchain-provenance.md`](../platform/kernel-toolchain-provenance.md)
and
[`../platform/kernel-toolchain-provenance.json`](../platform/kernel-toolchain-provenance.json).
The GitHub-hosted `ubuntu-24.04` runner image remains mutable even though
workflow-installed Ubuntu packages use an immutable dated snapshot; do not
describe this workflow as fully hermetic.

## Dependency graph

```mermaid
flowchart TD
    M28["M2.8/M2.9 review + CI green"] --> PIN["M3.1 Pin source, toolchain, CI dependencies, and licenses"]
    PIN --> CFG["M3.2 Create minimal ARM32 kernel configuration"]
    PIN --> DT["M3.3 Build validation-only synthetic DTB"]
    PIN --> INIT["M3.4 Build deterministic in-memory initramfs"]
    CFG --> BUILD["M3.5 Reproducible kernel/DTB/initramfs build"]
    DT --> BUILD
    INIT --> BUILD
    BUILD --> LAYOUT["M3.6 Validate payload metadata with synthetic ranges"]
    LAYOUT --> CI["M3.7 CI artifact/provenance checks"]
    CI --> GATE["M3 exit gate: software-prep only; no boot authorization"]
```

M3.2–M3.4 are independent after M3.1. M3.5 depends on all three outputs;
M3.6 needs the resulting metadata; M3.7 depends on the full testable pipeline.

## Atomic tasks and acceptance criteria

| Task | Depends on | Bounded work | Measurable acceptance |
| --- | --- | --- | --- |
| M3.1 Pin source, toolchain, and CI dependencies | M2.8/M2.9 gate | Re-evaluate the LTS recommendation; record exact stable commit/tag, archive digest/signature, Linux-target ARM32 and existing bare-metal toolchain identities, host package source, Python/SCons pins, CI action SHAs, and licenses. Use an immutable dated signed Ubuntu package snapshot; install Python build tools from hash-locked wheels. | The checked-in manifest and offline verifier reject missing digests, floating/mismatched Actions, runner/snapshot drift, and SCons lock drift. Source/toolchain archives can be checked before compilation; the Linux archive signature and signing-key fingerprint are verified. No kernel source is vendored. Any mutable hosted-runner image limitation is explicit and is not described as hermetic reproducibility. |
| M3.2 Minimal ARM32 kernel configuration | M3.1 | Configure a generic ARMv7/Cortex-A8-class Linux ARM32 compile using `ARCH=arm`; build and inspect only `vmlinux`. Do not add an ATV2 machine, RAM value, MMIO node, interrupt controller, timer, UART, or peripheral compatible without resolved evidence. | `ARCH=arm` configuration succeeds; two clean `vmlinux` builds match and pass the M2.9 ELF identity checker; no machine/platform is selected and no guessed ATV2 hardware properties appear; build duration, logs, sizes, and hashes are recorded. No DTB, compressed image, initramfs, or deployable payload is emitted by this task. |
| M3.3 Validation-only DTB | M3.1 | Pin and verify DTC plus runtime packages; compile a minimal test DT source for FDT validation only. It must not describe a usable Apple TV 2G board or claim hardware ranges, interrupt cells, clocks, pins, or compatible strings. | Exact package versions/hashes and upstream DTC version are checked; a structure validator confirms only `/` and `/chosen`, an empty reserve map, and a synthetic scope marker; negative fixtures fail; two clean DTBs match; no `memory` or peripheral node can be mistaken for an ATV2 configuration; artifacts are not wired to firmware handoff. |
| M3.4 Deterministic in-memory initramfs | M3.1 | Produce a small, deterministic cpio archive for build and packaging checks only. Include only explicitly licensed software; no persistent-storage, NAND, VFL, YAFTL, updater, or installer path. | Archive ordering, metadata, ownership, and timestamps are normalized; manifest/hash repeat across clean builds; content inspection proves there are no storage-write tools or device-specific boot scripts. |
| M3.5 Reproducible package build | M3.2, M3.3, M3.4 | Build the kernel, validation DTB, and initramfs in isolated output directories; produce a provenance manifest. | Two independent clean builds have identical normalized artifact hashes; ELF/DTB/cpio parsers report expected classes and lengths; build does not invoke firmware or hardware tools. |
| M3.6 Synthetic payload layout checks | M3.5 | Feed only test-generated regions and payload metadata to the M2.7 validator; test bounds and overlap failures. No source-derived ATV2 address may be used as a passing range. | Positive fixture passes; deliberately overlapping, out-of-bounds, overflowing, and unknown-evidence cases fail with machine-readable error codes; tests do not claim hardware memory validity. |
| M3.7 CI and safety regression | M3.6 | Add a pinned CI job for source verification, kernel build, DT checks, initramfs checks, layout tests, reproducibility comparison, and the existing safety regression suite. | Required jobs pass on two independent replicas; artifacts include hashes and provenance; a static check preserves the ATV2 `ENOTSUP` guard and excludes execution of H2FMI/NAND paths. No binary artifacts are committed. |

## M3 exit gate

M3 is complete only when all tasks above pass and the deliverables remain
non-deployable. The exit report must state:

1. The exact upstream kernel commit and toolchain provenance.
2. Kernel, test-DTB, and initramfs hashes from two independent builds.
3. Synthetic layout test results, including the negative cases.
4. The fact that no ATV2 hardware configuration, handoff, or hardware
   validation was produced.
5. That `kBootLinux` remains guarded, and no physical hardware or NAND path
   was accessed.

Passing M3 is not permission to begin M4. M4 has the separate NO-GO gate in
[`../platform/unresolved-findings.md`](../platform/unresolved-findings.md).
