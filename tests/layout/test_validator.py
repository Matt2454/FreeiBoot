import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "validate-memory-layout.py"
FIXTURES = Path(__file__).parent / "fixtures"
SPEC = importlib.util.spec_from_file_location("validate_memory_layout", SCRIPT)
VALIDATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VALIDATOR)


def valid_config():
    return json.loads((FIXTURES / "valid-synthetic.json").read_text(encoding="utf-8"))


def synthetic_elf(path, elf_class=1, byte_order=1):
    endian = "<" if byte_order == 1 else ">"
    ident = b"\x7fELF" + bytes((elf_class, byte_order, 1, 0)) + bytes(8)
    if elf_class == 1:
        program_offset = 52
        program_size = 32
        header = struct.pack(
            endian + "HHIIIIIHHHHHH",
            2,
            40,
            1,
            0xC0001000,
            program_offset,
            0,
            0,
            52,
            program_size,
            1,
            0,
            0,
            0,
        )
        program = struct.pack(
            endian + "IIIIIIII",
            1,
            0x1000,
            0xC0001000,
            0x10001000,
            0x1000,
            0x2000,
            5,
            0x1000,
        )
    else:
        program_offset = 64
        program_size = 56
        header = struct.pack(
            endian + "HHIQQQIHHHHHH",
            2,
            183,
            1,
            0xC0001000,
            program_offset,
            0,
            0,
            64,
            program_size,
            1,
            0,
            0,
            0,
        )
        program = struct.pack(
            endian + "IIQQQQQQ",
            1,
            5,
            0x1000,
            0xC0001000,
            0x10001000,
            0x1000,
            0x2000,
            0x1000,
        )
    path.write_bytes(ident + header + program + bytes(0x2000 - len(ident) - len(header) - len(program)))


class LayoutValidatorTests(unittest.TestCase):
    def codes(self, report):
        return {error["code"] for error in report["errors"]}

    def test_synthetic_fixture_passes_and_reports_segment_address_spaces(self):
        report = VALIDATOR.validate_config(valid_config(), FIXTURES)
        self.assertTrue(report["valid"], report["errors"])
        self.assertEqual(report["summary"]["load_segments"], 2)
        segment = report["elf_images"][0]["segments"][0]
        self.assertEqual(segment["file_offset"], 0x1000)
        self.assertEqual(segment["virtual_address"], 0xC0001000)
        self.assertEqual(segment["physical_address"], 0x10001000)

    def test_fixtures_reject_unknown_hardware_and_overlaps_and_overflow(self):
        cases = (
            ("invalid-unknown-hardware.json", "untrusted_evidence"),
            ("invalid-overlap.json", "overlap"),
            ("invalid-overflow.json", "integer_overflow"),
        )
        for filename, code in cases:
            with self.subTest(filename=filename):
                config = json.loads((FIXTURES / filename).read_text(encoding="utf-8"))
                report = VALIDATOR.validate_config(config, FIXTURES)
                self.assertFalse(report["valid"])
                self.assertIn(code, self.codes(report))

    def test_empty_or_window_only_layout_is_not_accepted_as_memory(self):
        config = valid_config()
        config["regions"] = []
        config["reservations"] = []
        config["elf_images"] = []
        self.assertIn("missing_memory_region", self.codes(VALIDATOR.validate_config(config)))

        config["regions"] = [
            {
                "name": "synthetic-window",
                "space": "physical",
                "start": "0x20000000",
                "size": "0x1000",
                "kind": "window",
                "alignment": "0x1000",
                "evidence": "synthetic",
            }
        ]
        self.assertIn("missing_memory_region", self.codes(VALIDATOR.validate_config(config)))

    def test_non_synthetic_profile_and_evidence_cannot_be_overridden(self):
        config = valid_config()
        config["profile"] = "hardware"
        self.assertIn("unsupported_profile", self.codes(VALIDATOR.validate_config(config)))

        for status in ("unknown", "unverified", "source_only", "hardware_verified"):
            with self.subTest(status=status):
                config = valid_config()
                config["assumptions"] = [{"name": "RAM", "status": status}]
                self.assertIn("untrusted_evidence", self.codes(VALIDATOR.validate_config(config)))

        config = valid_config()
        config["allow_unverified"] = True
        self.assertIn("unknown_field", self.codes(VALIDATOR.validate_config(config)))

        config = valid_config()
        config["regions"][0]["evidence"] = "unknown"
        self.assertIn("untrusted_evidence", self.codes(VALIDATOR.validate_config(config)))

        config = valid_config()
        config["address_bits"] = 32.0
        self.assertIn("invalid_address_bits", self.codes(VALIDATOR.validate_config(config)))

        config = valid_config()
        config["schema_version"] = True
        self.assertIn("unsupported_schema", self.codes(VALIDATOR.validate_config(config)))

    def test_physical_virtual_and_file_offset_ranges_are_distinct(self):
        config = valid_config()
        config["regions"][1]["start"] = "0x10000000"
        config["regions"][1]["size"] = "0x100000"
        config["elf_images"][0]["segments"][0]["virtual_address"] = "0x10001000"
        config["elf_images"][0]["segments"][1]["virtual_address"] = "0x10005000"
        report = VALIDATOR.validate_config(config)
        self.assertTrue(report["valid"], report["errors"])

    def test_region_and_reservation_alignment_and_bounds_are_checked(self):
        config = valid_config()
        config["regions"][0]["start"] = "0x10000001"
        self.assertIn("invalid_alignment", self.codes(VALIDATOR.validate_config(config)))

        config = valid_config()
        config["reservations"][0]["start"] = "0x10100000"
        self.assertIn("out_of_bounds", self.codes(VALIDATOR.validate_config(config)))

        config = valid_config()
        config["reservations"].append(
            {
                "name": "overlapping-table",
                "space": "physical",
                "start": "0x10008000",
                "size": "0x1000",
                "within": "synthetic-ram",
                "alignment": "0x1000",
                "evidence": "synthetic",
            }
        )
        self.assertIn("overlap", self.codes(VALIDATOR.validate_config(config)))

    def test_half_open_address_limit_is_valid_but_one_byte_past_is_not(self):
        config = valid_config()
        config["regions"][0]["start"] = "0xFFFFF000"
        config["regions"][0]["size"] = "0x1000"
        config["reservations"] = []
        config["elf_images"] = []
        self.assertTrue(VALIDATOR.validate_config(config)["valid"])

        config["regions"][0]["size"] = "0x1001"
        self.assertIn("integer_overflow", self.codes(VALIDATOR.validate_config(config)))

    def test_segment_bounds_reservations_overlaps_and_alignment_are_checked(self):
        config = valid_config()
        config["elf_images"][0]["segments"][0]["physical_address"] = "0x100FF000"
        self.assertIn("out_of_bounds", self.codes(VALIDATOR.validate_config(config)))

        config = valid_config()
        config["elf_images"][0]["segments"][0]["physical_address"] = "0x10008000"
        self.assertIn("reserved_overlap", self.codes(VALIDATOR.validate_config(config)))

        config = valid_config()
        config["elf_images"][0]["segments"][1]["virtual_address"] = "0xC0003000"
        self.assertIn("overlap", self.codes(VALIDATOR.validate_config(config)))

        config = valid_config()
        config["elf_images"][0]["segments"][0]["alignment"] = 3
        self.assertIn("invalid_alignment", self.codes(VALIDATOR.validate_config(config)))

        config = valid_config()
        config["elf_images"][0]["segments"][0]["virtual_address"] = "0xC0002001"
        self.assertIn("invalid_alignment", self.codes(VALIDATOR.validate_config(config)))

    def test_file_bounds_and_u64_arithmetic_are_checked(self):
        config = valid_config()
        config["elf_images"][0]["segments"][0]["file_offset"] = "0x7FFF"
        self.assertIn("out_of_bounds", self.codes(VALIDATOR.validate_config(config)))

        config = valid_config()
        segment = config["elf_images"][0]["segments"][0]
        segment["file_offset"] = "0xFFFFFFFFFFFFFFFF"
        segment["file_size"] = 2
        segment["memory_size"] = 2
        self.assertIn("integer_overflow", self.codes(VALIDATOR.validate_config(config)))

        config = valid_config()
        config["elf_images"][0]["segments"][0]["file_offset"] = "0x10000000000000000"
        self.assertIn("integer_overflow", self.codes(VALIDATOR.validate_config(config)))

        config = valid_config()
        config["elf_images"][0]["segments"][0]["file_size"] = "0x3001"
        self.assertIn("invalid_segment_size", self.codes(VALIDATOR.validate_config(config)))

    def test_invalid_numeric_values_produce_structured_errors(self):
        cases = (
            ("start", -1, "invalid_integer"),
            ("start", True, "invalid_integer"),
            ("start", 1.5, "invalid_integer"),
            ("start", float("inf"), "invalid_integer"),
            ("start", 1 << 64, "integer_overflow"),
            ("alignment", 1.5, "invalid_integer"),
        )
        for field, value, expected_code in cases:
            with self.subTest(field=field, value=value):
                config = valid_config()
                config["regions"][0][field] = value
                report = VALIDATOR.validate_config(config)
                self.assertFalse(report["valid"])
                self.assertIn(expected_code, self.codes(report))
                self.assertTrue(all(isinstance(error, dict) for error in report["errors"]))

        for field, value, expected_code in (
            ("schema_version", float("inf"), "unsupported_schema"),
            ("address_bits", 32.0, "invalid_address_bits"),
        ):
            with self.subTest(field=field, value=value):
                config = valid_config()
                config[field] = value
                report = VALIDATOR.validate_config(config)
                self.assertFalse(report["valid"])
                self.assertIn(expected_code, self.codes(report))

    def test_elf32_and_elf64_files_are_parsed(self):
        for elf_class, byte_order, address_bits in ((1, 1, 32), (2, 1, 64), (1, 2, 32)):
            with self.subTest(elf_class=elf_class, byte_order=byte_order):
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "synthetic.elf"
                    synthetic_elf(path, elf_class, byte_order)
                    config = valid_config()
                    config["address_bits"] = address_bits
                    config["elf_images"] = [
                        {
                            "name": "parsed-elf",
                            "evidence": "synthetic",
                            "path": path.name,
                        }
                    ]
                    report = VALIDATOR.validate_config(config, directory)
                    self.assertTrue(report["valid"], report["errors"])
                    self.assertEqual(report["elf_images"][0]["format"], f"ELF{32 if elf_class == 1 else 64}")
                    self.assertEqual(report["summary"]["load_segments"], 1)

    def test_malformed_elf_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.elf"
            path.write_bytes(b"not an ELF")
            config = valid_config()
            config["elf_images"] = [{"name": "bad", "evidence": "synthetic", "path": path.name}]
            report = VALIDATOR.validate_config(config, directory)
            self.assertIn("elf_input_error", self.codes(report))

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "truncated.elf"
            synthetic_elf(path)
            path.write_bytes(path.read_bytes()[:60])
            config = valid_config()
            config["elf_images"] = [{"name": "truncated", "evidence": "synthetic", "path": path.name}]
            report = VALIDATOR.validate_config(config, directory)
            self.assertIn("elf_input_error", self.codes(report))

        config = valid_config()
        config["elf_images"][0]["segments"] = []
        self.assertIn("invalid_elf_segments", self.codes(VALIDATOR.validate_config(config)))

    def test_cli_emits_json_and_uses_distinct_exit_codes(self):
        valid = subprocess.run(
            [sys.executable, str(SCRIPT), str(FIXTURES / "valid-synthetic.json")],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(valid.returncode, 0, valid.stderr)
        self.assertTrue(json.loads(valid.stdout)["valid"])

        invalid = subprocess.run(
            [sys.executable, str(SCRIPT), str(FIXTURES / "invalid-overlap.json")],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(invalid.returncode, 1, invalid.stderr)
        self.assertFalse(json.loads(invalid.stdout)["valid"])

    def test_cli_reports_malformed_json_duplicate_keys_and_invalid_encoding(self):
        cases = (
            ("malformed.json", b"{", "invalid_json"),
            (
                "duplicate.json",
                b'{"schema_version":1,"profile":"synthetic","profile":"hardware"}',
                "duplicate_key",
            ),
            ("nested-duplicate.json", b'{"outer":{"value":1,"value":2}}', "duplicate_key"),
            ("bad-encoding.json", b"\xff\xfe", "invalid_encoding"),
            ("utf16.json", '{"schema_version":1}'.encode("utf-16"), "invalid_encoding"),
            ("non-standard-number.json", b'{"value":NaN}', "invalid_json"),
        )
        with tempfile.TemporaryDirectory() as directory:
            for filename, contents, expected_code in cases:
                with self.subTest(filename=filename):
                    path = Path(directory) / filename
                    path.write_bytes(contents)
                    result = subprocess.run(
                        [sys.executable, str(SCRIPT), str(path)],
                        check=False,
                        capture_output=True,
                        text=True,
                    )
                    self.assertEqual(result.returncode, 2, result.stderr)
                    report = json.loads(result.stdout)
                    self.assertFalse(report["valid"])
                    self.assertEqual(report["errors"][0]["code"], expected_code)
                    self.assertEqual(report["errors"][0]["location"], str(path))

    def test_cli_non_finite_json_number_has_structured_validation_error(self):
        contents = (FIXTURES / "valid-synthetic.json").read_text(encoding="utf-8")
        contents = contents.replace('"start": "0x10000000"', '"start": 1e999', 1)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "non-finite-number.json"
            path.write_text(contents, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(path)],
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertFalse(report["valid"])
        self.assertIn("invalid_integer", {error["code"] for error in report["errors"]})

    def test_cli_oversized_json_integer_has_structured_overflow_error(self):
        contents = (FIXTURES / "valid-synthetic.json").read_text(encoding="utf-8")
        contents = contents.replace('"start": "0x10000000"', f'"start": {"9" * 5000}', 1)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "oversized-integer.json"
            path.write_text(contents, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(path)],
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertFalse(report["valid"])
        self.assertIn("integer_overflow", {error["code"] for error in report["errors"]})

if __name__ == "__main__":
    unittest.main()
