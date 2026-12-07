#!/usr/bin/env python3
"""Check ELF metadata for a statically identified ARM32 executable."""

import argparse
import json
from pathlib import Path
import struct
import sys


REPORT_VERSION = 1
ELF_HEADER_SIZE = 52
PROGRAM_HEADER_SIZE = 32
ET_EXEC = 2
EM_ARM = 40
EV_CURRENT = 1
EF_ARM_EABIMASK = 0xFF000000
EF_ARM_EABI_VER5 = 0x05000000
PT_LOAD = 1


def add_error(errors, code, message):
    errors.append({"code": code, "message": message})


def make_report(path, errors, identity=None):
    return {
        "schema_version": REPORT_VERSION,
        "valid": not errors,
        "artifact": str(path),
        "identity": identity,
        "errors": errors,
    }


def check_artifact(path):
    errors = []
    try:
        with path.open("rb") as stream:
            file_size = path.stat().st_size
            ident = stream.read(16)
            if len(ident) != 16 or ident[:4] != b"\x7fELF":
                add_error(errors, "invalid_elf", "File has no complete ELF identification.")
                return make_report(path, errors)
            elf_class = ident[4]
            byte_order = ident[5]
            identity = {
                "class": {1: "ELF32", 2: "ELF64"}.get(elf_class, "unsupported"),
                "byte_order": {1: "little", 2: "big"}.get(byte_order, "unsupported"),
            }
            if elf_class != 1:
                add_error(errors, "wrong_elf_class", "Expected an ELF32 artifact.")
                return make_report(path, errors, identity)
            if byte_order != 1:
                add_error(errors, "wrong_byte_order", "Expected a little-endian ELF artifact.")
                return make_report(path, errors, identity)
            if ident[6] != EV_CURRENT:
                add_error(errors, "invalid_ident_version", "ELF identification version is invalid.")
                return make_report(path, errors, identity)

            header_bytes = stream.read(ELF_HEADER_SIZE - 16)
            if len(header_bytes) != ELF_HEADER_SIZE - 16:
                add_error(errors, "truncated_header", "ELF32 header is truncated.")
                return make_report(path, errors, identity)
            (
                elf_type,
                machine,
                version,
                entry,
                program_offset,
                _,
                flags,
                header_size,
                program_entry_size,
                program_count,
                *_,
            ) = struct.unpack("<HHIIIIIHHHHHH", header_bytes)
            identity.update(
                {
                    "type_name": "ET_EXEC" if elf_type == ET_EXEC else "other",
                    "type": elf_type,
                    "machine_name": "ARM" if machine == EM_ARM else "other",
                    "machine": machine,
                    "abi_flags": f"0x{flags:08x}",
                    "entry_point": f"0x{entry:08x}",
                    "program_headers": program_count,
                }
            )
            if elf_type != ET_EXEC:
                add_error(errors, "wrong_elf_type", "Expected an executable ELF (ET_EXEC).")
            if machine != EM_ARM:
                add_error(errors, "wrong_machine", "Expected ELF machine ARM (EM_ARM).")
            if version != EV_CURRENT or header_size != ELF_HEADER_SIZE:
                add_error(errors, "invalid_header", "ELF32 header version or size is invalid.")
            if flags & EF_ARM_EABIMASK != EF_ARM_EABI_VER5:
                add_error(errors, "wrong_arm_abi", "Expected ARM EABI version 5.")
            if entry & 3:
                add_error(errors, "invalid_entry_alignment", "ARM entry point must be word-aligned.")
            if program_count == 0:
                add_error(errors, "missing_program_headers", "Executable must contain program headers.")
                return make_report(path, errors, identity)
            if program_entry_size != PROGRAM_HEADER_SIZE or program_offset < ELF_HEADER_SIZE:
                add_error(errors, "invalid_program_headers", "ELF32 program-header layout is invalid.")
                return make_report(path, errors, identity)
            table_size = program_entry_size * program_count
            if program_offset + table_size > file_size:
                add_error(errors, "truncated_program_headers", "Program-header table exceeds the file.")
                return make_report(path, errors, identity)
            stream.seek(program_offset)
            table = stream.read(table_size)
            if len(table) != table_size:
                add_error(errors, "truncated_program_headers", "Program-header table is truncated.")
                return make_report(path, errors, identity)
    except OSError as error:
        add_error(errors, "artifact_input_error", str(error))
        return make_report(path, errors)

    if not any(
        struct.unpack_from("<I", table, index * PROGRAM_HEADER_SIZE)[0] == PT_LOAD
        for index in range(program_count)
    ):
        add_error(errors, "missing_load_segment", "Executable must contain at least one PT_LOAD segment.")
    return make_report(path, errors, identity)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path, help="ELF file to inspect; never executed or modified")
    args = parser.parse_args(argv)
    report = check_artifact(args.artifact)
    print(json.dumps(report, indent=2, sort_keys=True))
    if any(error["code"] == "artifact_input_error" for error in report["errors"]):
        return 2
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
