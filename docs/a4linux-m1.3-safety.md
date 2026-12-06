# A4Linux Milestone 1.3 storage safety

This branch follows the five high-priority findings in [the Milestone 1 source review](a4linux-m1-review.md). Tests run against synthetic data and mocked storage callbacks. The build remains compile-only, and the Apple TV 2G Linux handoff stays disabled.

| Finding | Change | Regression coverage |
| --- | --- | --- |
| YAFTL control block rotation | Select all replacement blocks before preparation. Write the new YAFTL context before publishing the replacement set through VFL. Retire old blocks only after publication succeeds. The flush path stops on failure, since VFL may have exposed a partial publication. A failed quick flush never erases the prior context to retry. | Partial selection, context write failure, VFL publication failure, retirement failure, and successful ordering. |
| VSVFL bad-block replacement | Validate CE, pool geometry, slot and translated block before updating the map. Use the same byte and bit calculation throughout. Propagate replacement and context-store errors in both erase paths. Address a failed replacement by its original dense block number. | Bitmap guards, repeated remapping, out-of-range translations, exhausted pool, and failure propagation from both erase paths. |
| HFS catalog keys | Validate Unicode length, declared record length, and offset arithmetic before reading the variable part. Release allocations on read failure and handle rejected keys in the B-tree callers. | Empty, one-code-unit and maximum-size names, inconsistent lengths, truncated reads, allocation failure, and offset overflow. |
| NAND special pages | Validate geometry and allocation. Decode the on-page length as an explicit little-endian 32-bit value. Reject a matching page whose payload exceeds the page, while allowing a later valid copy. Limit valid copies to the destination capacity. | Both full-width tags, mismatched trailing signature bytes, short pages, excessive payloads, clipped destination writes, invalid geometry and allocation failure. |
| LwVM chunk maps | Validate partition count, ranges, media size, shifts and mappings. Keep each map by device. Unwind setup and allocation failure and reject missing or out-of-range mapped seeks. | Oversized table counts and media, duplicate mapping, short input and allocation failure, independent devices, all supported partition indices, and unmapped seeks. |

## Run the tests

On x86-64 Ubuntu, install a C compiler and its 32-bit runtime using `gcc-multilib`. Run the following from the repository root.

```bash
bash tests/runtime/run.sh
```

The test programs compile the changed production C code and substitute storage operations with in-memory callbacks. Undefined-behavior checks are enabled. The existing CI workflow runs these tests alongside its two independent ARM builds and SHA-256 comparison.

## Compiler settings

The ARM driver now receives a single `-nostdlib`. The two host converter flags are scoped to a cloned SCons environment. Moving the LwVM state out of its header and declaring the A4 H2FMI globals `extern` lets the target link with `-fno-common`. The GNU89 inline setting, null-pointer optimization flag, and unused-variable exception remain pending separate code-generation audits. The converter's legacy prototype and non-PIE workarounds remain scoped to that program.

## Remaining work

- Mock tests exercise state transitions and error ordering. Power loss during a media write, VFL multi-CE recovery, on-disk compatibility, and device behavior remain unverified. A failed YAFTL publication halts continued storage use in the current session. Recovery after restart still needs a fault-injection model across VFL and YAFTL.
- LwVM chunk-map checks cover table setup and mapped absolute seeks. Partition-relative sequential I/O across mapped-chunk boundaries and other partition formats need independent audits.
- HFS node offsets, traversal depth, and other metadata record types remain separate from this catalog-key validation. VSVFL's broader recovery and error cleanup, the host image converter's input parser, and MCU transport also remain open.
