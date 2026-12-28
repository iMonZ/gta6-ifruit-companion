#!/usr/bin/env python3
"""Exercise extracted installers without touching a runner or requiring a build."""

import contextlib
import hashlib
import io
import os
import runpy
from unittest.mock import patch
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
        for path in (self.root / "data/saves/game", self.root / "ifruit_companion.json", self.plugins / "other.asi"):
            self.assertEqual(path.read_bytes(), b"untouched")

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

    def interrupt(self, action, after=True):
        # Kill the actual installer process at an atomic file operation. The
        # receipt is renamed twice, on either side of the plugin change.
        hook = """
import os, runpy, sys
from pathlib import Path
script, action, root, stage = sys.argv[1:]
target = Path(root) / 'plugins/ifruit-companion.asi'
receipt = Path(root) / '.ifruit-companion/receipt.json'
count = 0
def interrupt(event, args):
    global count
    if event == 'os.rename' and Path(args[1]) == receipt:
        count += 1
        if count == 2 and stage == 'after':
            os._exit(81)
    if stage == 'before' and count == 1:
        if ((event == 'os.rename' and Path(args[1]) == target)
                or (event == 'os.remove' and Path(args[0]) == target)):
            os._exit(81)
sys.addaudithook(interrupt)
sys.argv = [script, action, root]
runpy.run_path(script, run_name='__main__')
"""
        result = subprocess.run([sys.executable, "-c", hook, self.script, action, self.root,
                                 "after" if after else "before"], text=True, capture_output=True)
        self.assertEqual(result.returncode, 81, result.stderr)
        self.assertIn("pending", json.loads(self.receipt.read_text()))

    def test_retry_after_restoration_does_not_reinstall_upgrade(self):
        self.invoke("install")
        self.package(b"two")
        self.invoke("install")
        self.interrupt("rollback")
        self.assertEqual(self.target.read_bytes(), b"one")
        self.invoke("rollback")
        self.assertEqual(self.target.read_bytes(), b"one")
        self.assertNotIn("pending", json.loads(self.receipt.read_text()))
        self.invoke("rollback", False)
        self.assertEqual(self.target.read_bytes(), b"one")
        self.invoke("install")
        self.assertEqual(self.target.read_bytes(), b"two")

    def test_legacy_interrupted_rollback(self):
        self.invoke("install")
        self.package(b"two")
        self.invoke("install")
        self.invoke("rollback")
        self.receipt.write_text(json.dumps(dict(installed=digest(b"two"),
                                                previous=digest(b"one"), pending=digest(b"one"))))
        self.invoke("rollback")
        self.assertEqual(self.target.read_bytes(), b"one")

    def test_retries_complete_receipt_before_and_after_file_change(self):
        for after in [False, True]:
            for action, expected in [("install", b"one"), ("remove", None),
                                     ("rollback", b"one"), ("remove", None)]:
                self.interrupt(action, after)
                raw = self.receipt.read_bytes()
                self.assertIn("Interrupted " + action, self.invoke("status"))
                self.assertEqual(self.receipt.read_bytes(), raw)
                self.invoke(action)
                self.assertNotIn("pending", json.loads(self.receipt.read_text()))
                self.assertEqual(self.target.read_bytes() if self.target.exists() else None, expected)

    def test_status_verifies_available_rollback(self):
        self.invoke("install")
        self.package(b"two")
        self.invoke("install")
        backup = self.vault / (digest(b"one") + ".bak")
        backup.write_bytes(b"bad")
        raw = self.receipt.read_bytes()
        self.assertIn("Backup checksum mismatch", self.invoke("status", False))
        self.assertEqual(self.receipt.read_bytes(), raw)
        self.assertEqual(self.target.read_bytes(), b"two")

    def guide(self, answers, success=True):
        result = subprocess.run([sys.executable, self.script], input=answers, text=True,
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0 if success else 1, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout + result.stderr

    def test_guided_setup_and_cancel(self):
        path = f'"{self.root}"\n'
        for choice in ["", "\n", "install\n", "install\nno\n"]:
            self.guide(path + choice)
            self.assertFalse(self.vault.exists())
        self.guide(path + "install\nyes\n")
        self.assertEqual(self.target.read_bytes(), b"one")
        self.package(b"two")
        self.guide(path + "install\nyes\n")
        self.assertEqual(self.target.read_bytes(), b"two")
        self.guide(path + "rollback\nyes\n")
        self.assertEqual(self.target.read_bytes(), b"one")
        self.guide(path + "remove\nyes\n")
        self.assertFalse(self.target.exists())
        self.guide(path + "rollback\nyes\n")
        self.assertEqual(self.target.read_bytes(), b"one")

    def test_guided_unmanaged(self):
        self.target.write_bytes(b"other phone plugin")
        self.assertIn("Unmanaged", self.guide(f"{self.root}\ninstall\nyes\n", False))
        self.assertEqual(self.target.read_bytes(), b"other phone plugin")
        self.assertFalse(self.vault.exists())

    def test_guide_rechecks_conflicts_after_confirmation(self):
        manage = runpy.run_path(str(self.script))["manage"]
        answers = iter(["install", "yes"])

        def prompt(_):
            value = next(answers)
            if value == "yes":
                (self.plugins / "phone2d.asi").write_bytes(b"other")
            return value

        with patch("builtins.input", prompt), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, "conflicting"):
                manage("setup", self.root)
        self.assertFalse(self.target.exists())
        self.assertFalse(self.vault.exists())

    def test_guide_handles_completed_undo(self):
        self.invoke("install")
        self.package(b"two")
        self.invoke("install")
        self.interrupt("rollback")
        output = self.guide(f"{self.root}\nrollback\nyes\n")
        self.assertIn("Only the receipt", output)
        self.assertEqual(self.target.read_bytes(), b"one")
        self.assertNotIn("pending", json.loads(self.receipt.read_text()))

    def test_mismatched_pending_action(self):
        self.invoke("install")
        for action, dest in [("remove", digest(b"two")), ("rollback", digest(b"two")),
                             ("install", None), ("other", None)]:
            self.receipt.write_text(json.dumps(dict(installed=digest(b"one"), previous=None,
                                                    pending=dest, operation=action)))
            self.assertIn("Invalid pending", self.invoke("remove", False))
            self.assertEqual(self.target.read_bytes(), b"one")

    def test_redirected_output_cannot_report_failure_after_a_successful_install(self):
        self.root = self.root.rename(self.base / "Тест игры")
        self.plugins = self.root / "plugins"
        env = dict(os.environ, PYTHONIOENCODING="ascii:strict")
        for action in ("install", "remove", "rollback"):
            result = subprocess.run([sys.executable, self.script, action, self.root],
                                    capture_output=True, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(f"Verified {action}".encode(), result.stdout)
        self.assertEqual((self.root / "plugins" / self.target.name).read_bytes(), b"one")

    def test_mixed_case_runner_and_existing_installation(self):
        self.invoke("install")
        target = self.target.rename(self.plugins / "IFRUIT-Companion.ASI")
        self.plugins = self.plugins.rename(self.root / "Plugins")
        target = self.plugins / target.name
        self.receipt.rename(self.vault / "Receipt.json")
        self.vault.rename(self.root / ".IFruit-Companion")
        (self.root / "profiles").rename(self.root / "Profiles")
        self.bundle.rename(self.root / "VISE-Bundle.JSON")
        (self.root / "SDL3.dll").rename(self.root / "sdl3.DLL")
        (self.root / "vodka.exe").rename(self.root / "Vodka.EXE")
        self.assertIn("matches this package", self.invoke("status"))
        self.package(b"two")
        self.guide(f'"{self.root}"\ninstall\nyes\n')
        self.assertEqual(target.read_bytes(), b"two")
        self.invoke("rollback")
        self.assertEqual(target.read_bytes(), b"one")
        self.invoke("remove")
        self.assertFalse(target.exists())
        self.invoke("rollback")
        self.assertEqual((target.parent / self.target.name).read_bytes(), b"one")

    def test_mixed_case_conflicts_and_unsupported_runner(self):
        for name in ("Scripts", "MODS"):
            folder = self.root / name
            folder.mkdir()
            file = folder / "iFruit_companion_helper.luau"
            file.write_bytes(b"untouched")
            self.assertIn("conflicting", self.invoke("status", False))
            self.assertIn("conflicting", self.invoke("install", False))
            self.assertEqual(file.read_bytes(), b"untouched")
            file.unlink()
        (self.root / "VIctory.EXE").write_bytes(PE)
        self.assertIn("Unsupported", self.invoke("install", False))
        self.assertFalse(self.target.exists())
        self.assertFalse(self.vault.exists())

    def test_ambiguous_windows_names_block_changes(self):
        if (self.root / "PLUGINS").exists():
            self.skipTest("This filesystem cannot hold case aliases")
        self.invoke("install")
        self.package(b"two")
        for original in (self.plugins, self.target, self.receipt, self.vault,
                         self.root / "vodka.exe", self.root / "profiles"):
            twin = original.with_name(original.name.upper())
            if original.is_dir():
                twin.mkdir()
            else:
                twin.write_bytes(original.read_bytes())
            self.assertIn("Ambiguous", self.invoke("install", False))
            self.assertEqual(self.target.read_bytes(), b"one")
            if twin.is_dir():
                twin.rmdir()
            else:
                twin.unlink()

    def test_guided_case_change_does_not_install_a_second_plugin(self):
        if (self.root / "PLUGINS").exists():
            self.skipTest("This filesystem cannot hold case aliases")
        manage = runpy.run_path(str(self.script))["manage"]
        answers = iter(["install", "yes"])
        foreign = self.plugins / "IFRUIT-COMPANION.ASI"

        def prompt(_):
            value = next(answers)
            if value == "yes":
                foreign.write_bytes(b"manual")
            return value

        with patch("builtins.input", prompt), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(ValueError):
                manage("setup", self.root)
        self.assertEqual(foreign.read_bytes(), b"manual")
        self.assertFalse(self.target.exists())
        self.assertFalse(self.vault.exists())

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
