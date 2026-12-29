#!/usr/bin/env python3
"""Test a packaged VISE installer against the released manual 0.8.0 archive."""
import argparse
from pathlib import Path
import unittest
from zipfile import ZipFile

import installer

# Full ZIP digest from the v0.8.0 aVIary release entry.
OLD_ZIP = "3b5d1f3f2361c4d83a54ad8a390011514618888068ecaf825d7b61ec8e214053"
PLUGIN = "plugins/ifruit-companion.asi"


class ArchiveUpgrade(installer.Installer):
    def __init__(self, previous, package):
        super().__init__("runTest")
        self.previous = previous
        self.archive = package

    def runTest(self):
        self.assertEqual(installer.digest(self.previous.read_bytes()), OLD_ZIP)
        with ZipFile(self.previous) as old, ZipFile(self.archive) as new:
            self.assertEqual(new.namelist().count(PLUGIN), 1)
            self.assertEqual(new.namelist().count("install.py"), 1)
            previous = old.read(PLUGIN)
            payload = new.read(PLUGIN)
            self.assertNotEqual(payload, previous)
            # Only run the local installer source with its normal checksum substitution.
            source = installer.SOURCE.read_bytes().replace(
                b"@ASI_SHA256@", installer.digest(payload).encode("ascii"))
            self.assertEqual(new.read("install.py"), source)
            self.script.write_bytes(source)
            self.payload.write_bytes(payload)
        self.target.write_bytes(previous)
        self.assertIn("Unmanaged 0.8.0", self.invoke("status"))
        self.invoke("install", False)
        self.assertFalse(self.vault.exists())
        self.guide(f'"{self.root}"\nupgrade-manual\nyes\n')
        self.assertEqual(self.target.read_bytes(), payload)
        self.assertEqual((self.vault / (installer.digest(previous) + ".bak")).read_bytes(), previous)
        self.invoke("rollback")
        self.assertEqual(self.target.read_bytes(), previous)
        self.invoke("rollback", False)
        self.assertEqual(self.target.read_bytes(), previous)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path, help="Original v0.8.0 VISE ZIP")
    parser.add_argument("package", type=Path, help="VISE ZIP built from this checkout")
    args = parser.parse_args()
    result = unittest.TextTestRunner().run(ArchiveUpgrade(args.previous, args.package))
    raise SystemExit(0 if result.wasSuccessful() else 1)
