# M3.4 — Deterministic validation-only initramfs

## Fixture and licensing

The host-side tool [`scripts/synthetic-initramfs.py`](../../scripts/synthetic-initramfs.py)
builds and inspects a single uncompressed `newc` CPIO archive. The archive is
an offline packaging fixture. It contains two fixed, original ASCII notices
with LF line endings and no executable entries.

| Entry in archive order | Mode | Bytes | SHA-256 | License |
| --- | --- | ---: | --- | --- |
| `NOTICE.txt` | `0100644` | 87 | `56111e1d61046f76c801150af6729b496a11e0773485506138ad772c67ad3326` | CC0-1.0 |
| `validation.txt` | `0100644` | 55 | `e0be06a1603e8d72378e73d8af356308d7b9e252d0e5a01ceadb10765b6f38c6` | CC0-1.0 |

The embedded text in `FIXTURE_FILES` carries the [CC0-1.0 dedication](https://creativecommons.org/publicdomain/zero/1.0/).
The host tool and its tests are GPL-3.0-or-later, consistent with the
repository [license notice](../../README.md). Only the two notices and CPIO
metadata are included in the output. There is no `/init`, shell, binary,
device node, symlink, installer, updater, or storage utility.

## Encoding and verification

The generator writes records in bytewise filename order, followed by one
empty `TRAILER!!!` record. Regular files use mode `0644`, sequential inode
numbers starting at 1, and link count 1. UID, GID, mtime, device fields, and
the `newc` check field are zero. The trailer uses inode and mode zero. The
writer uses fixed-width lowercase hexadecimal fields, NUL-terminated names,
and only the zero bytes needed for four-byte alignment. File contents and
metadata are independent of the host filesystem, clock, and environment.

The validator checks magic and header fields, bounds before reading record
slices, name termination, zero padding, the exact record order, normalized
metadata, exact file bytes, and the final trailer. It rejects duplicate or
unexpected paths and all bytes after the aligned trailer. Reads are capped at
4 KiB plus one byte to detect oversize inputs. This strict profile is specific
to the fixture. The [Linux initramfs buffer format](https://docs.kernel.org/driver-api/early-userspace/buffer-format.html)
also permits encodings and layouts that this tool rejects. The validator
reads bytes and reports metadata without extracting any entries.

## Reproduce the result

Run these commands from the repository root. Each output file must be new.

```sh
a=$(mktemp -d)
b=$(mktemp -d)
python3 scripts/synthetic-initramfs.py build --output "$a/synthetic-validation.cpio" > "$a/report.json"
python3 scripts/synthetic-initramfs.py build --output "$b/synthetic-validation.cpio" > "$b/report.json"
cmp "$a/synthetic-validation.cpio" "$b/synthetic-validation.cpio"
cmp "$a/report.json" "$b/report.json"
python3 scripts/synthetic-initramfs.py validate "$a/synthetic-validation.cpio"
python3 -m unittest discover -s tests/initramfs -v
```

Successful commands emit JSON with archive and entry sizes and SHA-256 hashes,
along with `scope: "validation-only"` and `deployable: false`. Validation
failures return exit status 1 and a machine-readable error code.

| Independent local replica | Archive bytes | SHA-256 |
| --- | ---: | --- |
| A | 520 | `2bce47ed1036b93cc1f186a0e49c61a3ac9334c8a100b6254ad7360e16d775c5` |
| B | 520 | `2bce47ed1036b93cc1f186a0e49c61a3ac9334c8a100b6254ad7360e16d775c5` |

The local regression suite builds independently in two fresh directories
under CPython 3.12.10, varies `PYTHONHASHSEED` and `SOURCE_DATE_EPOCH`, and
compares both the raw archive bytes and the reports. GitHub Actions uses the
already pinned CPython 3.14.4 and full-SHA `actions/setup-python` from the
[provenance manifest](kernel-toolchain-provenance.json). Each existing ARM32
kernel replica checks the active interpreter against that pin, generates a
fresh archive, and reopens it with the validator. CI compares the replica
reports and uploads only the reports. The tool uses the Python standard
library and adds no third-party package or external CPIO dependency.

The fixture does not establish bootability, device compatibility, kernel
unpacking behavior, or a load address. It has no connection to firmware or
the Linux handoff. M3.5 package assembly is outside this milestone.
