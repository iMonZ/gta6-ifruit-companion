import csv
import io
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "android/src/com/gta6/ifruit/Handset.java"


@unittest.skipUnless(shutil.which("javac") and shutil.which("java"), "requires a JDK")
class GyroTraceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        lab = tempfile.TemporaryDirectory()
        cls.addClassCleanup(lab.cleanup)
        subprocess.run(["javac", "--release", "11", "-d", lab.name, SOURCE, HERE / "GyroTrace.java"],
                       check=True, timeout=30)
        cls.command = ["java", "-cp", lab.name, "com.gta6.ifruit.GyroTrace"]

    def replay(self, trace):
        return subprocess.run(self.command, text=True, input=trace, capture_output=True, timeout=15)

    def test_complete_windows(self):
        # Vary sample spacing and leave an incomplete window at the end.
        result = self.replay("0.016 0\n0.024 0\n" * 350)
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = list(csv.DictReader(io.StringIO(result.stdout)))
        self.assertEqual(len(rows), 69)
        self.assertEqual({row["windows"] for row in rows}, {"4"})
        self.assertEqual(float(rows[0]["output_rms"]), 0)
        self.assertTrue(all(float(row["worst_final_rad"]) < .00001 for row in rows))
        cases = {(row["pan_rad_s"], row["noise_hz"], row["amplitude_rad_s"]): row for row in rows}
        self.assertLess(float(cases["0.50", "8", "0.19"]["output_rms"]), .05)

    def test_invalid_trace(self):
        for bad in ("0.02 NaN", "0.2 0", "0.01 1", "0 0", "0.01 0 0"):
            with self.subTest(line=bad):
                result = self.replay("0.02 0\n" * 400 + bad)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("IllegalArgumentException", result.stderr)

    def test_short_trace(self):
        result = self.replay("0.02 0\n" * 200)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Short trace", result.stderr)
