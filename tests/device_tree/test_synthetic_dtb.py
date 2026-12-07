import importlib.util
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "config/device-tree/synthetic-validation.dts"
VALIDATOR_PATH = ROOT / "scripts/validate-synthetic-dtb.py"
SPEC = importlib.util.spec_from_file_location("validate_synthetic_dtb", VALIDATOR_PATH)
VALIDATOR = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(VALIDATOR)
DTC = shutil.which("dtc")


@unittest.skipUnless(DTC, "device-tree-compiler is required for synthetic DTB tests")
class SyntheticDtbTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        cls.valid_path = Path(cls.temp_dir.name) / "valid.dtb"
        subprocess.run(
            [
                DTC,
                "-I", "dts",
                "-O", "dtb",
                "-V", "17",
                "-s",
                "-o", str(cls.valid_path),
                str(SOURCE),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        cls.valid_data = cls.valid_path.read_bytes()

    @classmethod
    def tearDownClass(cls):
        cls.temp_dir.cleanup()

    def assert_rejected(self, data, code):
        with self.assertRaises(VALIDATOR.ValidationError) as raised:
            VALIDATOR.validate_bytes(data)
        self.assertEqual(raised.exception.code, code)

    def compile_dts(self, text):
        source = Path(self.temp_dir.name) / "negative.dts"
        result = Path(self.temp_dir.name) / "negative.dtb"
        source.write_text(text, encoding="utf-8")
        subprocess.run(
            [DTC, "-I", "dts", "-O", "dtb", "-V", "17", "-s", "-o", str(result), str(source)],
            check=True,
            capture_output=True,
            text=True,
        )
        return result.read_bytes()

    def test_synthetic_fixture_passes_with_only_scope_metadata(self):
        metadata = VALIDATOR.validate_bytes(self.valid_data)
        self.assertEqual(metadata["format"], "Flattened Device Tree")
        self.assertEqual(metadata["nodes"], ["/", "/chosen"])
        self.assertEqual(metadata["scope"], "validation-only")
        self.assertFalse(metadata["deployable"])
        self.assertEqual(metadata["reserve_entries"], 0)

    def test_truncated_header_and_invalid_magic_are_rejected(self):
        self.assert_rejected(self.valid_data[:24], "truncated_header")
        invalid = bytearray(self.valid_data)
        struct.pack_into(">I", invalid, 0, 0)
        self.assert_rejected(bytes(invalid), "invalid_magic")

    def test_total_size_and_fdt_version_are_checked(self):
        invalid_size = bytearray(self.valid_data)
        struct.pack_into(">I", invalid_size, 4, len(invalid_size) + 1)
        self.assert_rejected(bytes(invalid_size), "invalid_total_size")
        invalid_version = bytearray(self.valid_data)
        struct.pack_into(">I", invalid_version, 20, 16)
        self.assert_rejected(bytes(invalid_version), "unsupported_fdt_version")

    def test_unexpected_trailing_data_is_rejected(self):
        invalid = bytearray(self.valid_data + b"\0\0\0\0")
        struct.pack_into(">I", invalid, 4, len(invalid))
        self.assert_rejected(bytes(invalid), "unexpected_block_layout")

    def test_bad_structure_offset_is_rejected(self):
        invalid = bytearray(self.valid_data)
        struct.pack_into(">I", invalid, 8, len(invalid) + 6)
        self.assert_rejected(bytes(invalid), "invalid_block_bounds")
        invalid = bytearray(self.valid_data)
        struct.pack_into(">I", invalid, 16, 32)
        self.assert_rejected(bytes(invalid), "invalid_block_bounds")

    def test_unknown_structure_token_is_rejected(self):
        invalid = bytearray(self.valid_data)
        structure_offset = struct.unpack_from(">I", invalid, 8)[0]
        struct.pack_into(">I", invalid, structure_offset, 0xFFFFFFFF)
        self.assert_rejected(bytes(invalid), "invalid_structure_token")

    def test_memory_node_is_rejected_even_without_address_data(self):
        data = self.compile_dts(
            '/dts-v1/; / { chosen { a4linux,scope = "validation-only"; }; memory { }; };'
        )
        self.assert_rejected(data, "unexpected_nodes")

    def test_hardware_properties_are_rejected(self):
        data = self.compile_dts(
            '/dts-v1/; / { interrupts; chosen { a4linux,scope = "validation-only"; }; };'
        )
        self.assert_rejected(data, "unexpected_properties")

    def test_scope_marker_must_be_exact(self):
        data = self.compile_dts(
            '/dts-v1/; / { chosen { a4linux,scope = "board"; }; };'
        )
        self.assert_rejected(data, "invalid_scope_marker")

    def test_cli_returns_structured_validation_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.dtb"
            path.write_bytes(b"not a DTB")
            result = subprocess.run(
                [sys.executable, str(VALIDATOR_PATH), str(path)],
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertFalse(report["valid"])
        self.assertEqual(report["errors"][0]["code"], "truncated_header")


if __name__ == "__main__":
    unittest.main()
