#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build or inspect the fixed M3.4 validation-only CPIO fixture."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from typing import NamedTuple


ROOT = Path(__file__).resolve().parents[1]
MAGIC = b"070701"
HEADER_SIZE = 110
MAX_ARCHIVE_SIZE = 4096
FILE_MODE = 0o100644
TRAILER = b"TRAILER!!!"
HEX_FIELDS = re.compile(rb"[0-9a-f]{104}")

# The original fixture text is dedicated under CC0-1.0, as marked in each file.
FIXTURE_FILES = {
    b"NOTICE.txt": (
        b"SPDX-License-Identifier: CC0-1.0\n"
        b"A4Linux synthetic packaging fixture. Validation only.\n"
    ),
    b"validation.txt": (
        b"SPDX-License-Identifier: CC0-1.0\n"
        b"scope=validation-only\n"
    ),
}
FILE_NAMES = tuple(sorted(FIXTURE_FILES))


class Header(NamedTuple):
    inode: int
    mode: int
    uid: int
    gid: int
    nlink: int
    mtime: int
    filesize: int
    devmajor: int
    devminor: int
    rdevmajor: int
    rdevminor: int
    namesize: int
    check: int


class ValidationError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def pad_size(offset):
    return -offset % 4


def encode_record(name, content, inode, mode):
    header = Header(inode, mode, 0, 0, 1, 0, len(content), 0, 0, 0, 0, len(name) + 1, 0)
    fields = "".join(f"{field:08x}" for field in header).encode("ascii")
    prefix = MAGIC + fields + name + b"\0"
    # Each record starts at an aligned archive offset.
    return prefix + b"\0" * pad_size(len(prefix)) + content + b"\0" * pad_size(len(content))


def build_archive():
    records = [
        encode_record(name, FIXTURE_FILES[name], inode, FILE_MODE)
        for inode, name in enumerate(FILE_NAMES, start=1)
    ]
    records.append(encode_record(TRAILER, b"", 0, 0))
    return b"".join(records)


def read_record(archive, offset):
    header_end = offset + HEADER_SIZE
    if header_end > len(archive):
        raise ValidationError("truncated_header", f"Incomplete header at byte {offset}.")
    if archive[offset:offset + len(MAGIC)] != MAGIC:
        raise ValidationError("invalid_magic", f"Expected uncompressed newc at byte {offset}.")

    fields = archive[offset + len(MAGIC):header_end]
    if not HEX_FIELDS.fullmatch(fields):
        raise ValidationError("invalid_header", f"Expected canonical lowercase hex fields at byte {offset}.")
    header = Header(*(int(fields[index:index + 8], 16) for index in range(0, len(fields), 8)))
    name_end = header_end + header.namesize
    data_start = name_end + pad_size(name_end)
    data_end = data_start + header.filesize
    next_offset = data_end + pad_size(data_end)
    if header.namesize < 2 or next_offset > len(archive):
        raise ValidationError("invalid_bounds", f"Record name, data, or padding is out of bounds at byte {offset}.")

    name = archive[header_end:name_end]
    if name[-1:] != b"\0" or b"\0" in name[:-1]:
        raise ValidationError("invalid_name", f"Expected one terminating NUL at byte {header_end}.")
    if any(archive[name_end:data_start]) or any(archive[data_end:next_offset]):
        raise ValidationError("invalid_padding", f"Expected zero alignment padding at byte {offset}.")
    return header, name[:-1], archive[data_start:data_end], next_offset


def validate_archive(archive):
    if len(archive) > MAX_ARCHIVE_SIZE:
        raise ValidationError("oversized_archive", f"Fixture exceeds {MAX_ARCHIVE_SIZE} bytes.")

    offset = 0
    entries = []
    for index, expected_name in enumerate((*FILE_NAMES, TRAILER), start=1):
        header, name, content, offset = read_record(archive, offset)
        if name != expected_name:
            expected = expected_name.decode("ascii")
            raise ValidationError("unexpected_entry", f"Record {index} must be {expected}.")

        is_trailer = name == TRAILER
        expected_mode = 0 if is_trailer else FILE_MODE
        expected_inode = 0 if is_trailer else index
        if (
            header.inode != expected_inode or header.mode != expected_mode or header.nlink != 1
            or any((header.uid, header.gid, header.mtime, header.devmajor, header.devminor,
                    header.rdevmajor, header.rdevminor, header.check))
        ):
            raise ValidationError("invalid_metadata", f"Record {index} has noncanonical metadata.")
        if content != FIXTURE_FILES.get(name, b""):
            raise ValidationError("unexpected_content", f"Record {index} has unexpected contents.")
        if not is_trailer:
            entries.append({
                "name": name.decode("ascii"),
                "size_bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
                "mode": f"{header.mode:06o}",
                "uid": header.uid,
                "gid": header.gid,
                "mtime": header.mtime,
            })

    if offset != len(archive):
        raise ValidationError("trailing_data", "Unexpected bytes after the aligned trailer.")

    return {
        "schema_version": 1,
        "valid": True,
        "scope": "validation-only",
        "deployable": False,
        "format": "newc",
        "artifact": {"size_bytes": len(archive), "sha256": hashlib.sha256(archive).hexdigest()},
        "entries": entries,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="write a new validation-only archive")
    build.add_argument("--output", type=Path, required=True, help="new archive file outside the repository")
    validate = commands.add_parser("validate", help="inspect a fixture without extracting it")
    validate.add_argument("archive", type=Path)
    args = parser.parse_args(argv)

    try:
        if args.command == "build":
            output = args.output.resolve()
            if output.is_relative_to(ROOT):
                raise ValidationError("output_in_repository", "Output file must be outside the repository.")
            archive = build_archive()
            report = validate_archive(archive)
            with output.open("xb") as stream:
                stream.write(archive)
        else:
            with args.archive.open("rb") as stream:
                archive = stream.read(MAX_ARCHIVE_SIZE + 1)
            report = validate_archive(archive)
    except (OSError, ValidationError) as error:
        code = error.code if isinstance(error, ValidationError) else "io_error"
        print(json.dumps({"valid": False, "errors": [{"code": code, "message": str(error)}]}))
        return 1

    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
