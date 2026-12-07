# Offline synthetic memory-layout validator

## Purpose and safety boundary

[`../../scripts/validate-memory-layout.py`](../../scripts/validate-memory-layout.py)
checks synthetic memory regions, reservations, and ELF `PT_LOAD` segments. It
is a host-side audit utility; it does not change firmware, create a boot
payload, access hardware, flash storage, or perform NAND operations.

The input format is deliberately synthetic-only. `profile` and every evidence
field must be `synthetic`; unknown, unverified, source-only, externally
documented, and hardware-verified labels are rejected. There is no
`--allow-unverified` option, and unknown configuration fields are errors.
Consequently, a passing result establishes only that the supplied synthetic
ranges are internally consistent. It does not validate any Apple A4 or Apple
TV 2G address, RAM extent, reservation, ELF load address, or hardware behavior.

The existing source audit describes a RAM interval of
`[0x40000000, 0x50000000)`, but does not verify its physical placement or
usable extent on Apple TV 2G. Link addresses, source constants, and the
firmware's ELF are not hardware evidence. The validator and example
configurations do not import those values. See
[`memory-map.md`](./memory-map.md),
[`arm-startup.md`](./arm-startup.md), and
[`linux-boot-requirements.md`](./linux-boot-requirements.md) for the recorded
limitations and unresolved prerequisites.

## Run

The validator uses only the Python standard library:

```sh
python3 scripts/validate-memory-layout.py tests/layout/fixtures/valid-synthetic.json
python3 -m unittest discover -s tests/layout -v
python3 scripts/check-arm32-artifact.py path/to/artifact.elf
python3 -m unittest discover -s tests/artifacts -v
```

The command prints a JSON report to standard output. Exit status is `0` for a
valid synthetic layout, `1` when validation rejects the configuration, and
`2` when the configuration file cannot be read or parsed. Configuration input
must be valid UTF-8 JSON with no duplicate object keys or non-standard
`NaN`/`Infinity` constants. Malformed JSON, duplicate keys, invalid UTF-8, and
unreadable paths produce distinct structured input errors. Parsed numeric
values that are not supported integers (including non-finite floats) produce
structured validation errors rather than exceptions. The report uses
`schema_version: 1`, a boolean `valid`, structured `errors` (stable `code`,
`location`, and `message` fields), normalized `elf_images`/segment metadata,
and a `summary`. No warnings or success-shaped fallback are emitted.

## Configuration schema

The root object has these fields:

| Field | Requirement |
| --- | --- |
| `schema_version` | Integer `1`. |
| `profile` | Must be `synthetic`; hardware profiles are rejected. |
| `address_bits` | `32` or `64`; sets the exclusive end limit for physical and virtual ranges. |
| `regions` | Array of named `physical` or `virtual` regions. At least one valid `memory` region is required. Each has `start`, non-zero `size`, `kind` (`memory` or `window`), power-of-two `alignment`, and `evidence: "synthetic"`. |
| `reservations` | Array of named, non-zero ranges. Each has a `space`, `start`, `size`, `within` parent-region name, power-of-two `alignment`, and `evidence: "synthetic"`. |
| `elf_images` | Array of synthetic ELF metadata. Each image either references a local ELF `path`, or embeds `file_size` and `segments`; each has `evidence: "synthetic"`. |
| `assumptions` | Optional array of `{ "name": "...", "status": "synthetic" }`; every other status is rejected. |

Integers may be JSON non-negative integers or decimal/`0x` strings. Booleans,
negative values, floats, and values greater than unsigned 64-bit are invalid.
Ranges are half-open: `[start, start + size)`. An exclusive end exactly equal
to `2 ** address_bits` is valid; arithmetic beyond it is an overflow.

Embedded segment entries and normalized parser results use these fields:

| Field | Address-space meaning |
| --- | --- |
| `file_offset` | Byte offset in the named ELF image; bounded by that image's file size. |
| `file_size` | Number of bytes occupied in the ELF file. |
| `virtual_address` | Start of the segment's virtual memory range. |
| `physical_address` | Start of its physical memory range; required rather than inferred from the virtual address. |
| `memory_size` | Size of the virtual and physical ranges, including zero-filled bytes. Must be at least `file_size`. |
| `alignment` | ELF `p_align`; zero/one means no alignment requirement, otherwise a power of two. The ELF congruence rule `p_vaddr % p_align == p_offset % p_align` is checked. |

Each segment must fit exactly one declared region in both physical and virtual
spaces and must not intersect a reservation in either space. Regions are
container bounds; a reservation contained by its named region is an expected
overlay, not a conflict. Regions in the same address space may not overlap;
reservations may not overlap each other. Load segments may not overlap in
physical or virtual memory, and file ranges may not overlap within one ELF
image. Equal numeric ranges in different address spaces are independent.

For `path` images, the validator reads ELF32 or ELF64 program headers
(little- or big-endian) using the standard library and validates `PT_LOAD`
entries. Paths are resolved relative to the configuration file. The tool does
not execute, load, or modify the ELF file. Embedded segment metadata supports
small text-only fixtures without committing generated binary files.

## Synthetic examples and tests

[`tests/layout/fixtures/valid-synthetic.json`](../../tests/layout/fixtures/valid-synthetic.json)
demonstrates separate physical, virtual, and file-offset ranges. The
[`invalid-unknown-hardware.json`](../../tests/layout/fixtures/invalid-unknown-hardware.json),
[`invalid-overlap.json`](../../tests/layout/fixtures/invalid-overlap.json),
and [`invalid-overflow.json`](../../tests/layout/fixtures/invalid-overflow.json)
fixtures demonstrate fail-closed evidence handling and representative invalid
layouts. The tests additionally exercise ELF32/ELF64 parsing, address-space
separation, containment, alignment, file bounds, segment/reservation
collisions, malformed inputs, machine-readable output, and CLI exit statuses.
ELF parser test files are generated in temporary directories and are not
committed.

The existing workflow runs the focused layout tests and validates the passing
synthetic example independently of the mocked-storage regressions and ARM
build jobs.

## ARM32 artifact identity

[`../../scripts/check-arm32-artifact.py`](../../scripts/check-arm32-artifact.py)
is a separate host-side ELF metadata check. It requires an ELF32,
little-endian, `ET_EXEC`, `EM_ARM`, ARM EABI5 image with a word-aligned entry
point and at least one load segment. It prints a structured JSON report and
never executes or modifies the file. The report establishes file-header
identity only; it is not evidence that the image is safe to boot or compatible
with Apple A4 or Apple TV 2G hardware.

[`../../tests/artifacts/test_arm32_identity.py`](../../tests/artifacts/test_arm32_identity.py)
constructs temporary synthetic ELF fixtures for accepted and rejected
identities. CI runs these tests and checks the independently built ARM
artifact with the host-side identity checker.

## Validation dependency graph

```mermaid
flowchart TD
    SCOPE["Synthetic profile and evidence gate"] --> SCHEMA["Strict schema and integer parsing"]
    SCHEMA --> REGIONS["Physical/virtual region bounds, alignment, and overlap"]
    SCHEMA --> RES["Reservation containment and overlap"]
    SCHEMA --> ELF["ELF32/ELF64 PT_LOAD metadata"]
    REGIONS --> SEG["File/virtual/physical segment bounds"]
    RES --> SEG
    ELF --> SEG
    SEG --> RESULT["Machine-readable JSON report and exit status"]
```

The validator does not resolve missing platform facts. Physical RAM placement,
usable memory extent, hardware carveouts, DMA ownership, and a Linux handoff
contract remain prerequisites; a synthetic pass is not evidence that these
unknowns are resolved.

## M3.6 package artifact layout

[`validate-synthetic-artifact-layout.py`](../../scripts/validate-synthetic-artifact-layout.py)
accepts the `artifacts/` directory from the
[M3.5 offline build](reproducible-offline-artifact-package.md). It reopens
all three files with the existing ELF, FDT, and CPIO validators and checks
their observed sizes, digests, licensing records, and validator metadata
against the canonical `provenance.json`. It also checks the provenance
schema, recorded dependency pins, lock and source input digests, configuration
metadata, and the reported Python, cross-compiler, and DTC versions.

```sh
python3 scripts/validate-synthetic-artifact-layout.py /tmp/replica-a/artifacts
python3 -m unittest discover -s tests/offline_package -v
```

The layout adapter takes only the verified file lengths. It represents the
files as reservations in three invented, adjacent test regions of 3,000,000
bytes each, with byte alignment. The layout validator's `physical` space
serves as a synthetic coordinate space for this test. No input can supply
region coordinates or evidence labels. The adapter passes an empty
`elf_images` array because this test checks file lengths. ELF program-header
addresses, expanded memory sizes, and hardware alignment requirements are
outside its scope.

The command emits sorted UTF-8 JSON with LF line endings. On success it
reports the manifest SHA-256, three file identities, and a summary of three
regions and three reservations. Reports contain no output directory paths;
CI compares the results from both real M3.5 build replicas byte-for-byte.
The exit code is 0 for a pass and 1 for rejection. Invalid packages yield
`invalid_package`; missing or inconsistent provenance yields
`inconsistent_provenance`. Layout rejections carry the existing validator
error codes, including `overlap`, `integer_overflow`, `out_of_bounds`,
and `untrusted_evidence`.

The cap is a test invariant. A file larger than its invented region fails
even if its manifest and header are valid. The manifest is unsigned, and
this pass checks local consistency. It cannot authenticate the original
producer, source and signature files absent from the package, or the effective
configuration file kept in the separate build reports. The result establishes
synthetic containment and separation only. It supplies no hardware placement
or runtime evidence.
