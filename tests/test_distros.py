import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "genisolist.py"
STUBS = ROOT / "utils" / "rsync-stub-generator.py"


def run_cli(*args):
    return subprocess.run([sys.executable, *args], capture_output=True, text=True)


class DistroSelectionTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.ini = self.root / "test.ini"
        self.ini.write_text(
            f"""[%main%]
root = {self.root}
urlbase = /mirror/
[%alias%]
repo = local
[%distro%]
d1 = Other
[one]
distro = Linux 测试版
distro[en_US] = Test Edition
location_0 = repo/iso/*.iso
location_1 = repo/img/*.img
pattern = .*
version = 1
[two]
distro = Linux 测试版
location = repo/iso/*.zip
pattern = .*
version = 1
[three]
distro = Other
location = other/*.bin
pattern = .*
version = 1
[unrelated]
distro = Broken
location = broken/*
pattern = [
""",
            encoding="utf-8",
        )

    def test_only_selected_distros_are_scanned(self):
        for name in (
            "local/iso/a.iso",
            "local/iso/b.zip",
            "local/img/c.img",
            "other/d.bin",
        ):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        result = run_cli(
            GENERATOR,
            self.ini,
            "--strict",
            "-T",
            "Linux 测试版",
            "Other",
            "--lang",
            "en_US",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        other, selected = json.loads(result.stdout)
        self.assertEqual(other["distro"], "Other")
        self.assertEqual(selected["distro"], "Test Edition")
        self.assertCountEqual(
            [item["url"] for item in selected["urls"]],
            [
                "/mirror/local/iso/a.iso",
                "/mirror/local/iso/b.zip",
                "/mirror/local/img/c.img",
            ],
        )

    def test_unknown_distro_is_reported(self):
        result = run_cli(GENERATOR, self.ini, "--test", "Other", "Typo")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Unknown distro", result.stderr)
        self.assertIn("Typo", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_rejects_unbounded_or_outside_listings(self):
        source = self.root / "empty"
        source.mkdir()
        for location in ("*/file.iso", "/repo/*", "../repo/*"):
            with self.subTest(location=location):
                self.ini.write_text(f"[bad]\ndistro = Bad\nlocation = {location}\n")
                result = run_cli(
                    STUBS,
                    source,
                    "--dist",
                    self.root / "stubs",
                    "--ini",
                    self.ini,
                    "-T",
                    "Bad",
                )
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn(location, result.stderr)

    @unittest.skipUnless(shutil.which("rsync"), "requires rsync")
    def test_stubs_use_selected_locations(self):
        source = self.root / "source"
        for name in ("local/iso/a.iso", "local/img/c.img", "other/d.bin"):
            path = source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"data")
        result = run_cli(
            STUBS, source, "--dist", self.root, "--ini", self.ini, "-T", "Linux 测试版"
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.root / "local/iso/a.iso").stat().st_size, 0)
        self.assertTrue((self.root / "local/img/c.img").is_file())
        self.assertFalse((self.root / "other").exists())
