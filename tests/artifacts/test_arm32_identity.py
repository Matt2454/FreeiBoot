import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check-arm32-artifact.py"
MODULE_SPEC = importlib.util.spec_from_file_location("check_arm32_artifact", SCRIPT)
CHECKER = importlib.util.module_from_spec(MODULE_SPEC)
MODULE_SPEC.loader.exec_module(CHECKER)


def synthetic_elf32(
    *,
    elf_class=1,
    byte_order=1,
    elf_type=2,
    machine=40,
    flags=0x05000000,
    entry=0x1000,
    program_offset=52,
    program_entry_size=32,
    program_types=(1,),
):
    endian = "<" if byte_order == 1 else ">"
    ident = b"\x7fELF" + bytes((elf_class, byte_order, 1, 0)) + bytes(8)
    header = struct.pack(
        endian + "HHIIIIIHHHHHH",
        elf_type,
        machine,
        1,
        entry,
        program_offset,
        0,
        flags,
        52,
        program_entry_size,
        len(program_types),
        0,
        0,
        0,
    )
    program_headers = b"".join(
        struct.pack(endian + "IIIIIIII", segment_type, 0, entry, entry, 4, 4, 5, 4)
        for segment_type in program_types
    )
    return ident + header + bytes(max(0, program_offset - 52)) + program_headers


class Arm32ArtifactIdentityTests(unittest.TestCase):
    def write_fixture(self, directory, data):
        path = Path(directory) / "synthetic.elf"
        path.write_bytes(data)
        return path

    def test_synthetic_arm32_eabi5_executable_is_identified(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_fixture(directory, synthetic_elf32())
            report = CHECKER.check_artifact(path)
        self.assertTrue(report["valid"], report["errors"])
        self.assertEqual(report["identity"]["class"], "ELF32")
        self.assertEqual(report["identity"]["type_name"], "ET_EXEC")
        self.assertEqual(report["identity"]["machine_name"], "ARM")
        self.assertEqual(report["identity"]["machine"], 40)
        self.assertEqual(report["identity"]["entry_point"], "0x00001000")

    def test_non_arm_or_non_arm32_identities_are_rejected(self):
        cases = (
            (synthetic_elf32(machine=3), "wrong_machine"),
            (synthetic_elf32(elf_class=2), "wrong_elf_class"),
            (synthetic_elf32(byte_order=2), "wrong_byte_order"),
            (synthetic_elf32(elf_type=1), "wrong_elf_type"),
            (synthetic_elf32(flags=0), "wrong_arm_abi"),
            (synthetic_elf32(entry=0x1002), "invalid_entry_alignment"),
            (synthetic_elf32(program_types=(0,)), "missing_load_segment"),
        )
        for fixture, expected_code in cases:
            with self.subTest(expected_code=expected_code):
                with tempfile.TemporaryDirectory() as directory:
                    path = self.write_fixture(directory, fixture)
                    report = CHECKER.check_artifact(path)
                self.assertFalse(report["valid"])
                self.assertIn(expected_code, {error["code"] for error in report["errors"]})

    def test_malformed_and_truncated_elf_files_are_structured(self):
        cases = (
            (b"not ELF", "invalid_elf"),
            (b"\x7fELF" + bytes(12), "wrong_elf_class"),
            (synthetic_elf32()[:40], "truncated_header"),
            (synthetic_elf32(program_offset=0x1000)[:64], "truncated_program_headers"),
        )
        for fixture, expected_code in cases:
            with self.subTest(expected_code=expected_code):
                with tempfile.TemporaryDirectory() as directory:
                    path = self.write_fixture(directory, fixture)
                    report = CHECKER.check_artifact(path)
                self.assertFalse(report["valid"])
                self.assertIn(expected_code, {error["code"] for error in report["errors"]})

    def test_cli_prints_machine_readable_result_and_distinct_status(self):
        with tempfile.TemporaryDirectory() as directory:
            valid_path = self.write_fixture(directory, synthetic_elf32())
            valid = subprocess.run(
                [sys.executable, str(SCRIPT), str(valid_path)],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(valid.returncode, 0, valid.stderr)
            self.assertTrue(json.loads(valid.stdout)["valid"])

            invalid_path = self.write_fixture(directory, synthetic_elf32(machine=3))
            invalid = subprocess.run(
                [sys.executable, str(SCRIPT), str(invalid_path)],
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(invalid.returncode, 1, invalid.stderr)
        report = json.loads(invalid.stdout)
        self.assertFalse(report["valid"])
        self.assertIn("wrong_machine", {error["code"] for error in report["errors"]})


if __name__ == "__main__":
    unittest.main()
