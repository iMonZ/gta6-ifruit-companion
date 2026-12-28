#!/usr/bin/env python3
"""Exercise extracted installers without touching a runner or requiring a build."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "install.py"
PE = b"MZ" + bytes(58) + (64).to_bytes(4, "little") + b"PE\x00\x00\x64\x86"


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Installer(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.base = Path(work.name)
        self.root = self.base / "Example game"
        self.plugins = self.root / "plugins"
        self.plugins.mkdir(parents=True)
        self.target = self.plugins / "ifruit-companion.asi"
        self.vault = self.root / ".ifruit-companion"
        self.receipt = self.vault / "receipt.json"
        self.bundle = self.root / "vise-bundle.json"
        self.bundle.write_text(json.dumps(dict(version="0.9.8", target_build="1.0.2.1",
            platform="windows-x64", entry_proxy="xinput1_4.dll", core_library="vise_core.dll")))
        profiles = self.root / "profiles"
        profiles.mkdir()
        (profiles / "1.0.2.1.json").write_text(json.dumps(dict(
            schema="vise.profile.v1", build="1.0.2.1", pe_image_size=184995840,
            coff_timestamp="0x6AF783D4")))
        (profiles / "natives.1.0.2.1.json").write_text(json.dumps(dict(
            schema="vise.native_map.v1", build="1.0.2.1")))
        for name in ("vodka.exe", "SDL3.dll", "xinput1_4.dll", "vise_core.dll"):
            (self.root / name).write_bytes(PE)
        for name in ("data/saves/game", "ifruit_companion.json", "plugins/other.asi"):
            file = self.root / name
            file.parent.mkdir(exist_ok=True, parents=True)
            file.write_bytes(b"untouched")
        (self.base / "plugins").mkdir()
        self.payload = self.base / "plugins" / self.target.name
        self.script = self.base / "install.py"
        self.package(b"one")

    def tearDown(self):
        for name in ("data/saves/game", "ifruit_companion.json", "plugins/other.asi"):
            self.assertEqual((self.root / name).read_bytes(), b"untouched")

    def package(self, data):
        self.payload.write_bytes(data)
        self.script.write_text(SOURCE.read_text().replace("@ASI_SHA256@", digest(data)))

    def invoke(self, action, success=True):
        result = subprocess.run([sys.executable, self.script, action, self.root],
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0 if success else 1, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout if success else result.stderr

    def test_lifecycle(self):
        self.invoke("status")
        self.assertFalse(self.vault.exists())
        self.invoke("install")
        self.invoke("rollback", False)
        self.package(b"two")
        self.invoke("install")
        self.assertIn("Already", self.invoke("install"))
        self.assertEqual(self.target.read_bytes(), b"two")
        self.invoke("rollback")
        self.assertEqual(self.target.read_bytes(), b"one")
        self.bundle.unlink()
        self.invoke("remove")
        self.assertFalse(self.target.exists())
        self.invoke("remove")

    def test_foreign_and_modified(self):
        self.target.write_bytes(b"foreign")
        for action in ("install", "remove", "rollback"):
            self.invoke(action, False)
            self.assertEqual(self.target.read_bytes(), b"foreign")
        self.target.unlink()
        self.invoke("install")
        self.target.write_bytes(b"changed")
        self.invoke("remove", False)
        self.invoke("install", False)
        self.assertEqual(self.target.read_bytes(), b"changed")

    def test_corruption(self):
        self.payload.write_bytes(b"bad")
        self.invoke("install", False)
        self.assertFalse(self.target.exists())
        self.package(b"one")
        self.invoke("install")
        self.package(b"two")
        self.invoke("install")
        (self.vault / (digest(b"one") + ".bak")).write_bytes(b"bad")
        self.invoke("rollback", False)
        self.receipt.write_text('{"installed":null,"previous":"../other"}')
        self.invoke("remove", False)
        self.assertEqual(self.target.read_bytes(), b"two")

    def test_interruption_before_and_after_swap(self):
        self.invoke("install")
        self.package(b"two")
        pending = dict(installed=digest(b"one"), previous=None, pending=digest(b"two"))
        self.receipt.write_text(json.dumps(pending))
        self.invoke("install")
        self.receipt.write_text(json.dumps(pending))
        self.invoke("rollback")
        self.assertEqual(self.target.read_bytes(), b"one")

    def test_runner_scope(self):
        (self.root / "vodka.exe").rename(self.root / "victory.exe")
        self.assertIn("Unsupported", self.invoke("install", False))
        self.assertFalse(self.vault.exists())
        (self.root / "victory.exe").rename(self.root / "victory-amd.exe")
        self.assertIn("Experimental", self.invoke("install"))
        (self.root / "vodka.exe").write_bytes(PE)
        self.invoke("install", False)
        self.invoke("remove")

    def test_preflight(self):
        for name in ("Phone2D.asi", "ifruit-thirdperson.asi", "IFRUIT-COMPANION.ASI",
                     "ifruit_companion_helper.luau"):
            conflict = self.plugins / name
            conflict.touch()
            self.invoke("install", False)
            conflict.unlink()
        self.bundle.write_text(self.bundle.read_text().replace("0.9.8", "0.7.1"))
        self.invoke("install", False)
        self.bundle.write_text(self.bundle.read_text().replace("0.7.1", "0.9.8"))
        (self.root / "SDL3.dll").write_bytes(b"MZ")
        self.invoke("install", False)
        self.assertFalse(self.target.exists())

    def test_wrong_retail_image(self):
        profile = self.root / "profiles/1.0.2.1.json"
        profile.write_text(profile.read_text().replace("0x6AF783D4", "0x12345678"))
        self.assertIn("retail image", self.invoke("install", False))
        self.assertFalse(self.vault.exists())

    def test_link_refusal(self):
        self.target.symlink_to(self.payload)
        self.invoke("install", False)
        self.target.unlink()
        self.vault.symlink_to(self.base, target_is_directory=True)
        self.invoke("install", False)
        self.assertFalse(self.target.exists())


if __name__ == "__main__":
    unittest.main()
