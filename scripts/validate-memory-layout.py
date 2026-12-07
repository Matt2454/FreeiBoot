#!/usr/bin/env python3
"""Validate synthetic memory layouts and ELF load-segment metadata offline."""

import argparse
import json
from pathlib import Path
import re
import struct
import sys


REPORT_VERSION = 1
MAX_U64 = (1 << 64) - 1
EVIDENCE_VALUES = {
    "synthetic",
    "source_only",
    "source_verified",
    "externally_documented",
    "hardware_verified",
    "unknown",
    "unverified",
}


class ELFFormatError(ValueError):
    """Raised when an input file is not a supported, well-formed ELF."""


class DuplicateJSONKeyError(ValueError):
    """Raised when a JSON object contains the same key more than once."""

    def __init__(self, key):
        super().__init__(key)
        self.key = key


class InvalidJSONConstantError(ValueError):
    """Raised for JavaScript numeric constants that are not valid JSON."""

    def __init__(self, value):
        super().__init__(value)
        self.value = value


def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateJSONKeyError(key)
        result[key] = value
    return result


def reject_json_constant(value):
    raise InvalidJSONConstantError(value)


def parse_json_integer(value):
    digits = value[1:] if value.startswith("-") else value
    if len(digits) > 20:
        return -(MAX_U64 + 1) if value.startswith("-") else MAX_U64 + 1
    return int(value)


def add_error(errors, code, location, message, **details):
    error = {
        "code": code,
        "location": location,
        "message": message,
    }
    if details:
        error["details"] = details
    errors.append(error)


def check_keys(value, required, optional, location, errors):
    if not isinstance(value, dict):
        add_error(errors, "invalid_type", location, "Expected an object.")
        return False
    for key in required - value.keys():
        add_error(errors, "missing_field", f"{location}.{key}", "Required field is missing.")
    for key in value.keys() - required - optional:
        add_error(errors, "unknown_field", f"{location}.{key}", "Field is not supported.")
    return True


def parse_uint(value, location, errors):
    if isinstance(value, bool):
        add_error(errors, "invalid_integer", location, "Expected a non-negative integer.")
        return None
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and (
        re.fullmatch(r"0[xX][0-9a-fA-F]+", value)
        or re.fullmatch(r"[0-9]+", value)
    ):
        number = int(value, 16 if value.lower().startswith("0x") else 10)
    else:
        add_error(errors, "invalid_integer", location, "Expected a decimal or 0x-prefixed integer.")
        return None

    if number < 0:
        add_error(errors, "invalid_integer", location, "Negative values are not supported.")
        return None
    if number > MAX_U64:
        add_error(errors, "integer_overflow", location, "Value exceeds the unsigned 64-bit range.")
        return None
    return number


def check_evidence(value, location, errors):
    if not isinstance(value, str) or value not in EVIDENCE_VALUES:
        add_error(
            errors,
            "invalid_evidence",
            location,
            "Evidence must be one of the documented evidence labels.",
        )
    elif value != "synthetic":
        add_error(
            errors,
            "untrusted_evidence",
            location,
            "Only synthetic evidence is accepted; hardware and unverified assumptions are rejected.",
            evidence=value,
        )


def validate_alignment(value, location, errors, allow_zero=False):
    alignment = parse_uint(value, location, errors)
    if alignment is None:
        return None
    if allow_zero and alignment == 0:
        return 1
    if alignment < 1 or alignment & (alignment - 1):
        add_error(errors, "invalid_alignment", location, "Alignment must be a positive power of two.")
        return None
    return alignment


def interval_end(start, size, limit, location, errors):
    end = start + size
    if end > limit:
        add_error(
            errors,
            "integer_overflow",
            location,
            "Range end exceeds its address-space limit.",
            start=start,
            size=size,
            limit=limit,
        )
        return None
    return end


def overlaps(first_start, first_size, second_start, second_size):
    return (
        first_size > 0
        and second_size > 0
        and first_start < second_start + second_size
        and second_start < first_start + first_size
    )


def contained(start, size, parent_start, parent_size):
    return start >= parent_start and start + size <= parent_start + parent_size


def parse_elf(path):
    """Return file size and PT_LOAD metadata without loading the complete ELF."""
    with path.open("rb") as stream:
        file_size = path.stat().st_size
        ident = stream.read(16)
        if len(ident) != 16 or ident[:4] != b"\x7fELF":
            raise ELFFormatError("Missing or truncated ELF identification.")
        elf_class = ident[4]
        data_encoding = ident[5]
        if elf_class not in (1, 2):
            raise ELFFormatError("Unsupported ELF class.")
        if data_encoding not in (1, 2):
            raise ELFFormatError("Unsupported ELF byte order.")
        if ident[6] != 1:
            raise ELFFormatError("Unsupported ELF identification version.")

        endian = "<" if data_encoding == 1 else ">"
        if elf_class == 1:
            header_format = endian + "HHIIIIIHHHHHH"
            program_format = endian + "IIIIIIII"
            expected_header_size = 52
            expected_program_size = 32
        else:
            header_format = endian + "HHIQQQIHHHHHH"
            program_format = endian + "IIQQQQQQ"
            expected_header_size = 64
            expected_program_size = 56

        stream.seek(16)
        header_bytes = stream.read(expected_header_size - 16)
        if len(header_bytes) != expected_header_size - 16:
            raise ELFFormatError("Truncated ELF header.")
        header = struct.unpack(header_format, header_bytes)
        version = header[2]
        program_offset = header[4]
        header_size = header[7]
        program_entry_size = header[8]
        program_count = header[9]
        if version != 1 or header_size != expected_header_size:
            raise ELFFormatError("ELF header version or size is invalid.")
        if program_entry_size != expected_program_size:
            raise ELFFormatError("ELF program-header entry size is invalid.")
        if program_count and program_offset < header_size:
            raise ELFFormatError("ELF program-header table overlaps the ELF header.")

        table_size = program_entry_size * program_count
        if program_offset + table_size > (1 << 64):
            raise ELFFormatError("ELF program-header table arithmetic overflows.")
        if program_offset + table_size > file_size:
            raise ELFFormatError("ELF program-header table exceeds the file.")
        stream.seek(program_offset)
        table = stream.read(table_size)
        if len(table) != table_size:
            raise ELFFormatError("Truncated ELF program-header table.")

    segments = []
    for index in range(program_count):
        fields = struct.unpack_from(program_format, table, index * program_entry_size)
        if elf_class == 1:
            segment_type, file_offset, virtual_address, physical_address, file_bytes, memory_bytes, _, alignment = fields
        else:
            segment_type, _, file_offset, virtual_address, physical_address, file_bytes, memory_bytes, alignment = fields
        if segment_type == 1:
            segments.append(
                {
                    "type": "PT_LOAD",
                    "file_offset": file_offset,
                    "file_size": file_bytes,
                    "virtual_address": virtual_address,
                    "physical_address": physical_address,
                    "memory_size": memory_bytes,
                    "alignment": alignment,
                }
            )
    if not segments:
        raise ELFFormatError("ELF contains no PT_LOAD segments.")
    return file_size, segments, f"ELF{32 if elf_class == 1 else 64}"


def validate_config(config, base_dir=None):
    errors = []
    if not isinstance(config, dict):
        add_error(errors, "invalid_type", "$", "Configuration root must be an object.")
        return make_report(None, errors, [], 0, 0)

    required_root = {"schema_version", "profile", "address_bits", "regions", "reservations", "elf_images"}
    optional_root = {"assumptions"}
    check_keys(config, required_root, optional_root, "$", errors)

    schema_version = config.get("schema_version")
    if (
        isinstance(schema_version, bool)
        or not isinstance(schema_version, int)
        or schema_version != REPORT_VERSION
    ):
        add_error(errors, "unsupported_schema", "$.schema_version", "Only schema_version 1 is supported.")
    if config.get("profile") != "synthetic":
        add_error(
            errors,
            "unsupported_profile",
            "$.profile",
            "Only synthetic layouts are accepted; hardware layouts are not supported.",
        )
    address_bits = config.get("address_bits")
    if (
        isinstance(address_bits, bool)
        or not isinstance(address_bits, int)
        or address_bits not in (32, 64)
    ):
        add_error(errors, "invalid_address_bits", "$.address_bits", "address_bits must be 32 or 64.")
        address_limit = None
    else:
        address_limit = 1 << address_bits

    assumptions = config.get("assumptions", [])
    if not isinstance(assumptions, list):
        add_error(errors, "invalid_type", "$.assumptions", "Expected an array.")
    else:
        for index, assumption in enumerate(assumptions):
            location = f"$.assumptions[{index}]"
            if not check_keys(assumption, {"name", "status"}, set(), location, errors):
                continue
            if not isinstance(assumption.get("name"), str) or not assumption["name"]:
                add_error(errors, "invalid_name", f"{location}.name", "Name must be a non-empty string.")
            check_evidence(assumption.get("status"), f"{location}.status", errors)

    regions_input = config.get("regions")
    reservations_input = config.get("reservations")
    images_input = config.get("elf_images")
    regions_input = regions_input if isinstance(regions_input, list) else []
    reservations_input = reservations_input if isinstance(reservations_input, list) else []
    images_input = images_input if isinstance(images_input, list) else []
    if not isinstance(config.get("regions"), list):
        add_error(errors, "invalid_type", "$.regions", "Expected an array.")
    if not isinstance(config.get("reservations"), list):
        add_error(errors, "invalid_type", "$.reservations", "Expected an array.")
    if not isinstance(config.get("elf_images"), list):
        add_error(errors, "invalid_type", "$.elf_images", "Expected an array.")

    names = {}

    def register_name(name, location):
        if not isinstance(name, str) or not name:
            add_error(errors, "invalid_name", location, "Name must be a non-empty string.")
            return False
        if name in names:
            add_error(
                errors,
                "duplicate_name",
                location,
                "Names must be unique across regions, reservations, and ELF images.",
                first_location=names[name],
            )
            return False
        names[name] = location
        return True

    regions = []
    for index, item in enumerate(regions_input):
        location = f"$.regions[{index}]"
        required = {"name", "space", "start", "size", "kind", "alignment", "evidence"}
        if not check_keys(item, required, set(), location, errors):
            continue
        if not register_name(item.get("name"), f"{location}.name"):
            continue
        check_evidence(item.get("evidence"), f"{location}.evidence", errors)
        space = item.get("space")
        if space not in ("physical", "virtual"):
            add_error(errors, "invalid_address_space", f"{location}.space", "Space must be physical or virtual.")
        kind = item.get("kind")
        if kind not in ("memory", "window"):
            add_error(errors, "invalid_region_kind", f"{location}.kind", "Kind must be memory or window.")
        start = parse_uint(item.get("start"), f"{location}.start", errors)
        size = parse_uint(item.get("size"), f"{location}.size", errors)
        alignment = validate_alignment(item.get("alignment"), f"{location}.alignment", errors)
        if size == 0:
            add_error(errors, "invalid_size", f"{location}.size", "Region size must be greater than zero.")
        if start is not None and alignment is not None and start % alignment:
            add_error(errors, "invalid_alignment", f"{location}.start", "Region start is not aligned.")
        if start is not None and size is not None and address_limit is not None:
            interval_end(start, size, address_limit, location, errors)
        if (
            space in ("physical", "virtual")
            and kind in ("memory", "window")
            and start is not None
            and size is not None
            and size > 0
        ):
            regions.append(
                {
                    "name": item["name"],
                    "space": space,
                    "start": start,
                    "size": size,
                    "kind": kind,
                }
            )

    if not any(region["kind"] == "memory" for region in regions):
        add_error(
            errors,
            "missing_memory_region",
            "$.regions",
            "A layout must declare at least one valid memory region.",
        )

    for index, first in enumerate(regions):
        for second in regions[index + 1 :]:
            if first["space"] == second["space"] and overlaps(
                first["start"], first["size"], second["start"], second["size"]
            ):
                add_error(
                    errors,
                    "overlap",
                    f"$.regions[{second['name']}]",
                    "Regions overlap in the same address space.",
                    space=first["space"],
                    other=first["name"],
                )

    region_by_name = {region["name"]: region for region in regions}
    reservations = []
    for index, item in enumerate(reservations_input):
        location = f"$.reservations[{index}]"
        required = {"name", "space", "start", "size", "within", "alignment", "evidence"}
        if not check_keys(item, required, set(), location, errors):
            continue
        if not register_name(item.get("name"), f"{location}.name"):
            continue
        check_evidence(item.get("evidence"), f"{location}.evidence", errors)
        space = item.get("space")
        if space not in ("physical", "virtual"):
            add_error(errors, "invalid_address_space", f"{location}.space", "Space must be physical or virtual.")
        start = parse_uint(item.get("start"), f"{location}.start", errors)
        size = parse_uint(item.get("size"), f"{location}.size", errors)
        alignment = validate_alignment(item.get("alignment"), f"{location}.alignment", errors)
        if size == 0:
            add_error(errors, "invalid_size", f"{location}.size", "Reservation size must be greater than zero.")
        if start is not None and alignment is not None and start % alignment:
            add_error(errors, "invalid_alignment", f"{location}.start", "Reservation start is not aligned.")
        if start is not None and size is not None and address_limit is not None:
            interval_end(start, size, address_limit, location, errors)
        parent_name = item.get("within")
        parent = region_by_name.get(parent_name) if isinstance(parent_name, str) else None
        if parent is None:
            add_error(errors, "unknown_region", f"{location}.within", "Reservation parent region does not exist.")
        elif space != parent["space"]:
            add_error(errors, "address_space_mismatch", f"{location}.within", "Reservation and parent spaces differ.")
        elif start is not None and size is not None and size > 0 and not contained(
            start, size, parent["start"], parent["size"]
        ):
            add_error(
                errors,
                "out_of_bounds",
                location,
                "Reservation is not fully contained in its parent region.",
                parent=parent["name"],
                space=space,
            )
        if space in ("physical", "virtual") and start is not None and size is not None and size > 0:
            reservations.append(
                {
                    "name": item["name"],
                    "space": space,
                    "start": start,
                    "size": size,
                }
            )

    for index, first in enumerate(reservations):
        for second in reservations[index + 1 :]:
            if first["space"] == second["space"] and overlaps(
                first["start"], first["size"], second["start"], second["size"]
            ):
                add_error(
                    errors,
                    "overlap",
                    f"$.reservations[{second['name']}]",
                    "Reservations overlap in the same address space.",
                    space=first["space"],
                    other=first["name"],
                )

    parsed_images = []
    segment_intervals = {"physical": [], "virtual": []}
    segment_count = 0
    for image_index, image in enumerate(images_input):
        location = f"$.elf_images[{image_index}]"
        if not isinstance(image, dict):
            add_error(errors, "invalid_type", location, "Expected an object.")
            continue
        name = image.get("name")
        if not register_name(name, f"{location}.name"):
            continue
        check_evidence(image.get("evidence"), f"{location}.evidence", errors)
        if "path" in image:
            if set(image) != {"name", "evidence", "path"}:
                check_keys(image, {"name", "evidence", "path"}, set(), location, errors)
                continue
            if not isinstance(image["path"], str) or not image["path"]:
                add_error(errors, "invalid_path", f"{location}.path", "ELF path must be a non-empty string.")
                continue
            path_base = Path(base_dir) if base_dir is not None else Path.cwd()
            elf_path = path_base / image["path"]
            try:
                file_size, segments, elf_class = parse_elf(elf_path)
            except (OSError, ELFFormatError) as error:
                add_error(errors, "elf_input_error", f"{location}.path", str(error))
                continue
        else:
            if set(image) != {"name", "evidence", "file_size", "segments"}:
                check_keys(image, {"name", "evidence", "file_size", "segments"}, set(), location, errors)
                continue
            file_size = parse_uint(image["file_size"], f"{location}.file_size", errors)
            segments = image["segments"]
            elf_class = "metadata"
            if not isinstance(segments, list):
                add_error(errors, "invalid_type", f"{location}.segments", "Expected an array.")
                continue
        if not segments:
            add_error(errors, "invalid_elf_segments", f"{location}.segments", "ELF image must contain a PT_LOAD segment.")
            continue

        if file_size is None:
            continue
        image_result = {
            "name": name,
            "file_size": file_size,
            "format": elf_class,
            "segments": [],
        }
        file_intervals = []
        for segment_index, segment in enumerate(segments):
            segment_location = f"{location}.segments[{segment_index}]"
            required = {
                "type",
                "file_offset",
                "file_size",
                "virtual_address",
                "physical_address",
                "memory_size",
                "alignment",
            }
            if not check_keys(segment, required, set(), segment_location, errors):
                continue
            if segment.get("type") != "PT_LOAD":
                add_error(errors, "unsupported_segment", f"{segment_location}.type", "Only PT_LOAD segments are supported.")
                continue
            file_offset = parse_uint(segment.get("file_offset"), f"{segment_location}.file_offset", errors)
            segment_file_size = parse_uint(segment.get("file_size"), f"{segment_location}.file_size", errors)
            virtual_address = parse_uint(
                segment.get("virtual_address"), f"{segment_location}.virtual_address", errors
            )
            physical_address = parse_uint(
                segment.get("physical_address"), f"{segment_location}.physical_address", errors
            )
            memory_size = parse_uint(segment.get("memory_size"), f"{segment_location}.memory_size", errors)
            alignment_value = parse_uint(segment.get("alignment"), f"{segment_location}.alignment", errors)
            alignment = (
                validate_alignment(
                    alignment_value, f"{segment_location}.alignment", errors, allow_zero=True
                )
                if alignment_value is not None
                else None
            )
            if None in (
                file_offset,
                segment_file_size,
                virtual_address,
                physical_address,
                memory_size,
                alignment,
            ):
                continue
            if memory_size == 0:
                add_error(errors, "invalid_size", f"{segment_location}.memory_size", "Load segment memory size must be greater than zero.")
            if segment_file_size > memory_size:
                add_error(errors, "invalid_segment_size", segment_location, "File size exceeds memory size.")
            file_end = interval_end(
                file_offset, segment_file_size, 1 << 64, f"{segment_location}.file_offset", errors
            )
            if file_end is not None and file_end > file_size:
                add_error(
                    errors,
                    "out_of_bounds",
                    f"{segment_location}.file_offset",
                    "ELF file range exceeds its image.",
                    image=name,
                )
            if alignment > 1 and virtual_address % alignment != file_offset % alignment:
                add_error(
                    errors,
                    "invalid_alignment",
                    segment_location,
                    "ELF virtual address and file offset must be congruent modulo p_align.",
                    alignment=alignment,
                )
            if address_limit is not None:
                virtual_end = interval_end(
                    virtual_address, memory_size, address_limit, f"{segment_location}.virtual_address", errors
                )
                physical_end = interval_end(
                    physical_address, memory_size, address_limit, f"{segment_location}.physical_address", errors
                )
            else:
                virtual_end = physical_end = None

            for space, address, end in (
                ("virtual", virtual_address, virtual_end),
                ("physical", physical_address, physical_end),
            ):
                if end is None:
                    continue
                matching_regions = [
                    region
                    for region in regions
                    if region["space"] == space
                    and contained(address, memory_size, region["start"], region["size"])
                ]
                if len(matching_regions) != 1:
                    add_error(
                        errors,
                        "out_of_bounds",
                        segment_location,
                        f"ELF {space} range must be contained in exactly one declared region.",
                        space=space,
                    )
                for reservation in reservations:
                    if reservation["space"] == space and overlaps(
                        address, memory_size, reservation["start"], reservation["size"]
                    ):
                        add_error(
                            errors,
                            "reserved_overlap",
                            segment_location,
                            f"ELF {space} range overlaps a reserved region.",
                            space=space,
                            reservation=reservation["name"],
                        )
                segment_intervals[space].append(
                    {
                        "image": name,
                        "segment": segment_index,
                        "start": address,
                        "size": memory_size,
                        "location": segment_location,
                    }
                )

            if segment_file_size > 0:
                file_intervals.append(
                    {
                        "segment": segment_index,
                        "start": file_offset,
                        "size": segment_file_size,
                    }
                )
            image_result["segments"].append(
                {
                    "type": "PT_LOAD",
                    "file_offset": file_offset,
                    "file_size": segment_file_size,
                    "virtual_address": virtual_address,
                    "physical_address": physical_address,
                    "memory_size": memory_size,
                    "alignment": alignment_value,
                }
            )
            segment_count += 1

        for index, first in enumerate(file_intervals):
            for second in file_intervals[index + 1 :]:
                if overlaps(first["start"], first["size"], second["start"], second["size"]):
                    add_error(
                        errors,
                        "overlap",
                        f"{location}.segments[{second['segment']}]",
                        "ELF file ranges overlap within the same image.",
                        space="file_offset",
                        other_segment=first["segment"],
                    )
        parsed_images.append(image_result)

    for space, intervals in segment_intervals.items():
        for index, first in enumerate(intervals):
            for second in intervals[index + 1 :]:
                if overlaps(first["start"], first["size"], second["start"], second["size"]):
                    add_error(
                        errors,
                        "overlap",
                        second["location"],
                        f"ELF load segments overlap in {space} address space.",
                        space=space,
                        other_image=first["image"],
                        other_segment=first["segment"],
                    )

    return make_report(config.get("profile"), errors, parsed_images, len(regions), len(reservations), segment_count)


def make_report(profile, errors, images, region_count, reservation_count, segment_count=0):
    return {
        "schema_version": REPORT_VERSION,
        "valid": not errors,
        "profile": profile,
        "errors": errors,
        "elf_images": images,
        "summary": {
            "regions": region_count,
            "reservations": reservation_count,
            "elf_images": len(images),
            "load_segments": segment_count,
        },
    }


def make_input_error(path, code, message, **details):
    error = {
        "code": code,
        "location": str(path),
        "message": message,
    }
    if details:
        error["details"] = details
    return make_report(None, [error], [], 0, 0)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("configuration", type=Path, help="synthetic JSON layout configuration")
    args = parser.parse_args(argv)
    try:
        contents = args.configuration.read_bytes()
    except OSError as error:
        report = make_input_error(args.configuration, "input_error", str(error))
        print(json.dumps(report, indent=2, sort_keys=True))
        return 2

    try:
        text = contents.decode("utf-8")
    except UnicodeDecodeError as error:
        report = make_input_error(
            args.configuration,
            "invalid_encoding",
            "Configuration must be valid UTF-8.",
            byte_offset=error.start,
        )
        print(json.dumps(report, indent=2, sort_keys=True))
        return 2

    try:
        config = json.loads(
            text,
            object_pairs_hook=reject_duplicate_keys,
            parse_int=parse_json_integer,
            parse_constant=reject_json_constant,
        )
    except DuplicateJSONKeyError as error:
        report = make_input_error(
            args.configuration,
            "duplicate_key",
            "JSON objects must not contain duplicate keys.",
            key=error.key,
        )
        print(json.dumps(report, indent=2, sort_keys=True))
        return 2
    except InvalidJSONConstantError as error:
        report = make_input_error(
            args.configuration,
            "invalid_json",
            "JSON does not allow non-finite numeric constants.",
            value=error.value,
        )
        print(json.dumps(report, indent=2, sort_keys=True))
        return 2
    except json.JSONDecodeError as error:
        report = make_input_error(
            args.configuration,
            "invalid_json",
            "Configuration is not valid JSON.",
            line=error.lineno,
            column=error.colno,
            reason=error.msg,
        )
        print(json.dumps(report, indent=2, sort_keys=True))
        return 2
    except RecursionError:
        report = make_input_error(
            args.configuration,
            "invalid_json",
            "JSON nesting exceeds the parser limit.",
        )
        print(json.dumps(report, indent=2, sort_keys=True))
        return 2

    report = validate_config(config, args.configuration.parent)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
