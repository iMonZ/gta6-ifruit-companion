import tempfile
import unittest
import xml.etree.ElementTree as xml
from pathlib import Path

from build_camera_lock import ANDROID, prepare


class RadioPreviewTest(unittest.TestCase):
    def test_separate_diagnostic_app(self):
        with tempfile.TemporaryDirectory() as root:
            preview = Path(root) / 'preview'
            prepare(preview)
            self.assertNotIn("KEYSTORE", (preview / "build.sh").read_text())
            with self.assertRaises(FileExistsError):
                prepare(preview)
            android = '{http://schemas.android.com/apk/res/android}'

            def permissions(folder):
                manifest = xml.parse(folder / 'AndroidManifest.xml')
                return {e.get(android + 'name') for e in manifest.findall('uses-permission')}

            self.assertIn('android.permission.WAKE_LOCK', permissions(preview))
            self.assertFalse(permissions(preview) - permissions(ANDROID) - {'android.permission.WAKE_LOCK'})
            self.assertIn('--debug-mode --rename-manifest-package com.gta6.ifruit.preview ',
                          (preview / 'build.sh').read_text())
            app = 'src/com/gta6/ifruit/MainActivity.java'
            self.assertNotIn('radio-trial', (ANDROID / app).read_text())
            activity = (preview / app).read_text()
            self.assertIn('WIFI_MODE_FULL_LOW_LATENCY', activity)
            self.assertIn('resumed && cameraMode', activity)
            self.assertIn('radio-trial', activity)
            self.assertEqual(activity.count('updateRadioTrial();'), 4)
