import importlib.util
import os
from pathlib import Path
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = ROOT / "scripts/build-arm32-kernel.py"
SPEC = importlib.util.spec_from_file_location("build_arm32_kernel", SCRIPT_PATH)
BUILD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILD)


class KernelBuildTests(unittest.TestCase):
    def test_generic_armv7_configuration_is_accepted(self):
        config = """\
CONFIG_ARM=y
CONFIG_MMU=y
CONFIG_ARCH_MULTIPLATFORM=y
CONFIG_ARCH_MULTI_V7=y
CONFIG_ARCH_MULTI_V6_V7=y
CONFIG_CPU_V7=y
CONFIG_AEABI=y
CONFIG_VMSPLIT_3G=y
CONFIG_LOCALVERSION="-m3.2-generic"
# CONFIG_ARCH_VIRT is not set
"""
        BUILD.validate_kernel_config(
            config,
            {"ARCH_MULTI_V7", "ARCH_MULTI_V6_V7", "ARCH_VIRT"},
        )

    def test_platform_selection_is_rejected(self):
        config = """\
CONFIG_ARM=y
CONFIG_MMU=y
CONFIG_ARCH_MULTIPLATFORM=y
CONFIG_ARCH_MULTI_V7=y
CONFIG_ARCH_MULTI_V6_V7=y
CONFIG_CPU_V7=y
CONFIG_AEABI=y
CONFIG_VMSPLIT_3G=y
CONFIG_LOCALVERSION="-m3.2-generic"
CONFIG_ARCH_VIRT=y
"""
        with self.assertRaisesRegex(BUILD.BuildError, "Platform-specific CONFIG_ARCH_VIRT"):
            BUILD.validate_kernel_config(
                config,
                {"ARCH_MULTI_V7", "ARCH_MULTI_V6_V7", "ARCH_VIRT"},
            )

    def test_machine_selection_is_rejected(self):
        config = """\
CONFIG_ARM=y
CONFIG_MMU=y
CONFIG_ARCH_MULTIPLATFORM=y
CONFIG_ARCH_MULTI_V7=y
CONFIG_ARCH_MULTI_V6_V7=y
CONFIG_CPU_V7=y
CONFIG_AEABI=y
CONFIG_VMSPLIT_3G=y
CONFIG_LOCALVERSION="-m3.2-generic"
CONFIG_MACH_SYNTHETIC_BOARD=y
"""
        with self.assertRaisesRegex(BUILD.BuildError, "CONFIG_MACH_"):
            BUILD.validate_kernel_config(config, {"ARCH_MULTI_V7", "MACH_SYNTHETIC_BOARD"})

    def test_required_armv7_selection_cannot_be_omitted(self):
        config = """\
CONFIG_ARM=y
CONFIG_MMU=y
CONFIG_ARCH_MULTIPLATFORM=y
CONFIG_ARCH_MULTI_V7=y
CONFIG_ARCH_MULTI_V6_V7=y
CONFIG_AEABI=y
CONFIG_VMSPLIT_3G=y
CONFIG_LOCALVERSION="-m3.2-generic"
"""
        with self.assertRaisesRegex(BUILD.BuildError, "CONFIG_CPU_V7"):
            BUILD.validate_kernel_config(config, {"ARCH_MULTI_V7"})

    def test_output_must_be_outside_repository(self):
        self.assertFalse(BUILD.output_path_is_safe(ROOT / "build-output"))
        self.assertTrue(BUILD.output_path_is_safe(Path("/tmp/a4linux-kernel-output")))

    def test_job_count_must_be_a_positive_integer(self):
        self.assertEqual(BUILD.positive_integer("2"), 2)
        for value in ("0", "-1", "two"):
            with self.subTest(value=value), self.assertRaises(BUILD.argparse.ArgumentTypeError):
                BUILD.positive_integer(value)

    def test_build_metadata_is_fixed_and_utc(self):
        with patch.dict(
            os.environ,
            {
                "MAKEFLAGS": "-j99",
                "KCFLAGS": "-DBAD",
                "CC": "host-cc",
                "RUSTC": "host-rustc",
                "KBUILD_BUILD_ID": "random",
            },
        ):
            env = BUILD.build_environment(Path("/tmp/toolchain/bin"))
        self.assertEqual(env["SOURCE_DATE_EPOCH"], "1796515200")
        self.assertEqual(env["KBUILD_BUILD_TIMESTAMP"], "2026-12-06 00:00:00 +0000")
        self.assertEqual(env["TZ"], "UTC")
        self.assertEqual(env["ARCH"], "arm")
        self.assertEqual(env["CROSS_COMPILE"], "arm-none-linux-gnueabihf-")
        self.assertEqual(env["CC"], "arm-none-linux-gnueabihf-gcc")
        self.assertEqual(env["HOSTCC"], "gcc")
        self.assertEqual(env["RUSTC"], "/usr/bin/false")
        self.assertNotIn("MAKEFLAGS", env)
        self.assertNotIn("KCFLAGS", env)
        self.assertNotIn("KBUILD_BUILD_ID", env)

    def test_every_kbuild_target_overrides_ambient_rustc(self):
        for target in ("allnoconfig", "olddefconfig", "vmlinux"):
            with self.subTest(target=target):
                command = BUILD.make_command(Path("/tmp/linux"), Path("/tmp/build"), target)
                self.assertIn("RUSTC=/usr/bin/false", command)


if __name__ == "__main__":
    unittest.main()
