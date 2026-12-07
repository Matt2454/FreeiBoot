# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the builder and validator with synthetic archive data only."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/synthetic-initramfs.py"
SPEC = importlib.util.spec_from_file_location("synthetic_initramfs", SCRIPT)
FIXTURE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(FIXTURE)

EXPECTED_ARTIFACT = {
    "size_bytes": 520,
    "sha256": "2bce47ed1036b93cc1f186a0e49c61a3ac9334c8a100b6254ad7360e16d775c5",
}


def replace_bytes(data, offset, value):
    return data[:offset] + value + data[offset + len(value):]


class SyntheticInitramfsTests(unittest.TestCase):
    def setUp(self):
        self.archive = FIXTURE.build_archive()

    def assert_rejected(self, archive, code):
        with self.assertRaises(FIXTURE.ValidationError) as context:
            FIXTURE.validate_archive(archive)
        self.assertEqual(context.exception.code, code)

    def run_cli(self, *args, cwd=None, env=None):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args], cwd=cwd, env=env,
            capture_output=True, text=True, check=False,
        )

    def test_exact_identity_and_scope(self):
        report = FIXTURE.validate_archive(self.archive)
        self.assertEqual(report["artifact"], EXPECTED_ARTIFACT)
        self.assertEqual(report["format"], "newc")
        self.assertTrue(report["valid"])
        self.assertEqual(report["scope"], "validation-only")
        self.assertFalse(report["deployable"])
        self.assertEqual([entry["name"] for entry in report["entries"]], ["NOTICE.txt", "validation.txt"])
        for entry in report["entries"]:
            self.assertEqual(entry["mode"], "100644")
            self.assertEqual((entry["uid"], entry["gid"], entry["mtime"]), (0, 0, 0))

    def test_independent_cli_builds_match_bytes_and_reports(self):
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            reports = []
            archives = []
            for directory, seed, epoch in ((first, "1", "0"), (second, "2", "1796515200")):
                path = Path(directory) / "fixture.cpio"
                env = {**os.environ, "PYTHONHASHSEED": seed, "SOURCE_DATE_EPOCH": epoch}
                build = self.run_cli("build", "--output", path.name, cwd=directory, env=env)
                self.assertEqual(build.returncode, 0, build.stdout + build.stderr)
                validation = self.run_cli("validate", path.name, cwd=directory, env=env)
                self.assertEqual(validation.returncode, 0, validation.stdout + validation.stderr)
                self.assertEqual(json.loads(build.stdout), json.loads(validation.stdout))
                reports.append(json.loads(validation.stdout))
                archives.append(path.read_bytes())
            self.assertEqual(archives[0], archives[1])
            self.assertEqual(reports[0], reports[1])
            self.assertEqual(reports[0]["artifact"], EXPECTED_ARTIFACT)

    def test_truncation_at_every_offset(self):
        for length in range(len(self.archive)):
            with self.subTest(length=length), self.assertRaises(FIXTURE.ValidationError):
                FIXTURE.validate_archive(self.archive[:length])

    def test_magic_and_malformed_hex(self):
        self.assert_rejected(replace_bytes(self.archive, 0, b"070702"), "invalid_magic")
        for value in (b"!", b"+", b" ", b"A"):
            with self.subTest(value=value):
                self.assert_rejected(replace_bytes(self.archive, 6, value), "invalid_header")

    def test_header_size_bounds(self):
        for offset, value in ((54, b"ffffffff"), (94, b"ffffffff"), (94, b"00000000")):
            with self.subTest(offset=offset, value=value):
                self.assert_rejected(replace_bytes(self.archive, offset, value), "invalid_bounds")

    def test_nul_and_both_alignment_paddings(self):
        for offset in (110, 120):
            with self.subTest(name_offset=offset):
                value = b"!" if offset == 120 else b"\0"
                self.assert_rejected(replace_bytes(self.archive, offset, value), "invalid_name")
        for offset in (121, 211):
            with self.subTest(padding_offset=offset):
                self.assert_rejected(replace_bytes(self.archive, offset, b"!"), "invalid_padding")

    def test_metadata_rejects_noncanonical_entries(self):
        for index, value in (
            (0, 2), (1, 0o100755), (1, 0o120777), (1, 0o020644),
            (2, 1), (3, 1), (4, 2), (5, 1), (7, 1), (8, 1), (9, 1), (10, 1), (12, 1),
        ):
            with self.subTest(field=index, value=value):
                encoded = f"{value:08x}".encode("ascii")
                self.assert_rejected(replace_bytes(self.archive, 6 + 8 * index, encoded), "invalid_metadata")

    def test_rejects_unexpected_paths_duplicate_names_and_order(self):
        first, second, trailer = self.archive[:212], self.archive[212:396], self.archive[396:]
        self.assert_rejected(replace_bytes(self.archive, 110, b"../run.txt"), "unexpected_entry")
        self.assert_rejected(first + first + trailer, "unexpected_entry")
        self.assert_rejected(second + first + trailer, "unexpected_entry")

    def test_rejects_changed_file_data_and_trailer_payload(self):
        self.assert_rejected(replace_bytes(self.archive, 124, b"!"), "unexpected_content")
        trailer_payload = replace_bytes(self.archive, 396 + 54, b"00000001") + b"!\0\0\0"
        self.assert_rejected(trailer_payload, "unexpected_content")

    def test_rejects_trailing_zeroes_concatenation_and_oversize(self):
        self.assert_rejected(self.archive + b"\0", "trailing_data")
        self.assert_rejected(self.archive * 2, "trailing_data")
        self.assert_rejected(b"\0" * (FIXTURE.MAX_ARCHIVE_SIZE + 1), "oversized_archive")

    def test_cli_reports_errors_and_preserves_existing_output(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "existing.cpio"
            path.write_bytes(b"invalid")
            rejected = self.run_cli("validate", path.name, cwd=directory)
            self.assertEqual(rejected.returncode, 1)
            self.assertEqual(json.loads(rejected.stdout)["errors"][0]["code"], "truncated_header")
            build = self.run_cli("build", "--output", path.name, cwd=directory)
            self.assertEqual(build.returncode, 1)
            self.assertEqual(json.loads(build.stdout)["errors"][0]["code"], "io_error")
            self.assertEqual(path.read_bytes(), b"invalid")

    def test_cli_refuses_archive_output_inside_checkout(self):
        result = self.run_cli("build", "--output", str(ROOT / "generated.cpio"))
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["errors"][0]["code"], "output_in_repository")


if __name__ == "__main__":
    unittest.main()
