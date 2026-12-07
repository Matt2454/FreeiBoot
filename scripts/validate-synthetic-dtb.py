#!/usr/bin/env python3
"""Validate the structure and non-deployable scope of an M3.3 synthetic DTB."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys


MAGIC = 0xD00DFEED
FDT_HEADER_SIZE = 40
FDT_BEGIN_NODE = 1
FDT_END_NODE = 2
FDT_PROP = 3
FDT_NOP = 4
FDT_END = 9
EXPECTED_VERSION = 17
EXPECTED_LAST_COMPATIBLE_VERSION = 16
EXPECTED_SCOPE = b"validation-only\0"
ALLOWED_NODES = {"", "/chosen"}
ALLOWED_PROPERTIES = {"": set(), "/chosen": {"a4linux,scope"}}


class ValidationError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def fail(code, message):
    raise ValidationError(code, message)


def checked_region(offset, size, total_size, label):
    if offset < FDT_HEADER_SIZE or size < 0 or offset > total_size or size > total_size - offset:
        fail("invalid_block_bounds", f"{label} block is outside the DTB.")
    return (offset, offset + size)


def region_overlaps(left, right):
    return left[0] < right[1] and right[0] < left[1]


def parse_tree(data, struct_start, struct_size, strings_start, strings_size):
    struct_end = struct_start + struct_size
    strings = data[strings_start : strings_start + strings_size]
    cursor = struct_start
    stack = []
    nodes = set()
    properties = {}
    root_seen = False
    ended = False

    def read_string(offset):
        if offset >= len(strings):
            fail("invalid_property_name", "Property name offset is outside the strings block.")
        end = strings.find(b"\0", offset)
        if end < 0:
            fail("invalid_property_name", "Property name is not NUL-terminated.")
        try:
            return strings[offset:end].decode("utf-8")
        except UnicodeDecodeError as error:
            fail("invalid_property_name", f"Property name is not UTF-8: {error}.")

    def read_name():
        nonlocal cursor
        end = data.find(b"\0", cursor, struct_end)
        if end < 0:
            fail("invalid_node_name", "Node name is not NUL-terminated.")
        try:
            name = data[cursor:end].decode("utf-8")
        except UnicodeDecodeError as error:
            fail("invalid_node_name", f"Node name is not UTF-8: {error}.")
        cursor = (end + 4) & ~3
        if cursor > struct_end:
            fail("invalid_node_name", "Padded node name extends beyond the structure block.")
        return name

    while cursor + 4 <= struct_end:
        token = struct.unpack_from(">I", data, cursor)[0]
        cursor += 4
        if token == FDT_BEGIN_NODE:
            name = read_name()
            if not stack:
                if root_seen or name:
                    fail("invalid_tree_root", "DTB must contain exactly one empty-name root node.")
                path = ""
                root_seen = True
            else:
                if not name or "/" in name:
                    fail("invalid_node_name", "Child node names must be non-empty path components.")
                path = f"{stack[-1]}/{name}" if stack[-1] else f"/{name}"
            if path in nodes:
                fail("duplicate_node", f"Duplicate node path: {path or '/'}")
            nodes.add(path)
            properties[path] = {}
            stack.append(path)
        elif token == FDT_END_NODE:
            if not stack:
                fail("unexpected_end_node", "FDT_END_NODE has no open node.")
            stack.pop()
        elif token == FDT_PROP:
            if not stack or cursor + 8 > struct_end:
                fail("invalid_property", "FDT_PROP is outside a node or has a truncated header.")
            length, name_offset = struct.unpack_from(">II", data, cursor)
            cursor += 8
            if length > struct_end - cursor:
                fail("invalid_property", "Property value extends beyond the structure block.")
            value = data[cursor : cursor + length]
            cursor = (cursor + length + 3) & ~3
            if cursor > struct_end:
                fail("invalid_property", "Padded property value extends beyond the structure block.")
            name = read_string(name_offset)
            if name in properties[stack[-1]]:
                fail("duplicate_property", f"Duplicate property {name!r} in {stack[-1] or '/'}")
            properties[stack[-1]][name] = value
        elif token == FDT_NOP:
            continue
        elif token == FDT_END:
            if stack or not root_seen:
                fail("invalid_tree_end", "FDT_END occurred before the root node was closed.")
            if any(data[cursor:struct_end]):
                fail("invalid_tree_end", "Non-zero data follows FDT_END.")
            ended = True
            break
        else:
            fail("invalid_structure_token", f"Unknown FDT structure token {token}.")

    if not ended:
        fail("missing_tree_end", "FDT structure block has no FDT_END token.")
    return nodes, properties


def validate_bytes(data):
    if len(data) < FDT_HEADER_SIZE:
        fail("truncated_header", "DTB is shorter than the 40-byte FDT header.")
    fields = struct.unpack_from(">10I", data)
    (
        magic,
        total_size,
        struct_offset,
        strings_offset,
        reserve_offset,
        version,
        last_compatible_version,
        boot_cpu_id,
        strings_size,
        struct_size,
    ) = fields
    if magic != MAGIC:
        fail("invalid_magic", "DTB magic is not 0xd00dfeed.")
    if total_size != len(data):
        fail("invalid_total_size", "FDT totalsize must equal the file size.")
    if version != EXPECTED_VERSION or last_compatible_version != EXPECTED_LAST_COMPATIBLE_VERSION:
        fail("unsupported_fdt_version", "DTB must use FDT version 17 with last-compatible version 16.")
    if boot_cpu_id != 0:
        fail("unexpected_boot_cpu_id", "Synthetic DTB must retain the compiler's zero boot CPU metadata.")
    if struct_offset % 4 or strings_offset % 4 or reserve_offset % 8:
        fail("invalid_block_alignment", "FDT structure/strings/reserve-map offsets are misaligned.")
    if reserve_offset < FDT_HEADER_SIZE:
        fail("invalid_block_bounds", "FDT reserve map must start after the header.")

    struct_region = checked_region(struct_offset, struct_size, total_size, "structure")
    strings_region = checked_region(strings_offset, strings_size, total_size, "strings")
    if struct_size % 4:
        fail("invalid_structure_size", "FDT structure block size must be 4-byte aligned.")
    if region_overlaps(struct_region, strings_region):
        fail("overlapping_blocks", "FDT structure and strings blocks overlap.")

    reserve_cursor = reserve_offset
    reserve_entries = 0
    reserve_limit = min(struct_offset, strings_offset, total_size)
    while reserve_cursor + 16 <= reserve_limit:
        address, size = struct.unpack_from(">QQ", data, reserve_cursor)
        reserve_cursor += 16
        if address == 0 and size == 0:
            break
        reserve_entries += 1
    else:
        fail("unterminated_reserve_map", "FDT reserve map has no zero terminator.")
    reserve_region = (reserve_offset, reserve_cursor)
    if region_overlaps(reserve_region, struct_region) or region_overlaps(reserve_region, strings_region):
        fail("overlapping_blocks", "FDT reserve map overlaps another block.")
    if reserve_entries:
        fail("nonempty_reserve_map", "Synthetic DTB must not reserve physical address ranges.")
    if (
        reserve_offset != FDT_HEADER_SIZE
        or reserve_region[1] != struct_offset
        or struct_region[1] != strings_offset
        or strings_region[1] != total_size
    ):
        fail("unexpected_block_layout", "Synthetic FDT blocks must be contiguous with no padding or trailing data.")

    nodes, properties = parse_tree(data, struct_offset, struct_size, strings_offset, strings_size)
    if nodes != ALLOWED_NODES:
        unexpected = sorted(nodes - ALLOWED_NODES)
        missing = sorted(ALLOWED_NODES - nodes)
        fail(
            "unexpected_nodes",
            f"Synthetic tree permits only / and /chosen; unexpected={unexpected}, missing={missing}.",
        )
    for path, node_properties in properties.items():
        allowed = ALLOWED_PROPERTIES[path]
        unexpected = sorted(set(node_properties) - allowed)
        if unexpected:
            fail(
                "unexpected_properties",
                f"Properties are not allowed in {path or '/'}: {unexpected}.",
            )
    if properties["/chosen"].get("a4linux,scope") != EXPECTED_SCOPE:
        fail("invalid_scope_marker", "/chosen must contain a4linux,scope = \"validation-only\".")

    return {
        "format": "Flattened Device Tree",
        "fdt_version": version,
        "last_compatible_version": last_compatible_version,
        "boot_cpu_id": boot_cpu_id,
        "reserve_entries": reserve_entries,
        "nodes": ["/", "/chosen"],
        "scope": "validation-only",
        "deployable": False,
    }


def validate_file(path):
    data = path.read_bytes()
    metadata = validate_bytes(data)
    return {
        "schema_version": 1,
        "valid": True,
        "artifact": {
            "path": str(path),
            "size_bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        },
        "metadata": metadata,
        "errors": [],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dtb", type=Path, help="DTB built from the committed synthetic DTS source")
    args = parser.parse_args(argv)
    try:
        report = validate_file(args.dtb)
    except ValidationError as error:
        report = {
            "schema_version": 1,
            "valid": False,
            "artifact": {"path": str(args.dtb)},
            "metadata": None,
            "errors": [{"code": error.code, "message": str(error)}],
        }
    except OSError as error:
        report = {
            "schema_version": 1,
            "valid": False,
            "artifact": {"path": str(args.dtb)},
            "metadata": None,
            "errors": [{"code": "input_error", "message": str(error)}],
        }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
