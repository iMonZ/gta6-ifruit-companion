import json
import tempfile
import unittest
from pathlib import Path

from build_camera_lock import ANDROID
from build_control_probe import prepare
from control_response import analyze, response, summary, write


def sample(start=100, route=1, camera=1):
    return dict(action="open" if camera else "exit", before=route, after=route+1, events=[
        ["down", start+2, route, start], ["up", start+6, route, start+5],
        ["status", start+63, route+1, camera], ["stage", start+81, route+1, start+80],
        ["draw", start+94, route+1, start+89], ["commit", start+99, route+1, route+1]])


class ControlResponseTests(unittest.TestCase):
    def test_first_draw_can_use_a_newer_image(self):
        self.assertEqual(response(sample()), dict(dispatch=2, up=6, status=63,
                         decoded=89, draw=94, commit=99, decode_to_draw=5, draw_to_commit=5))

    def test_status_can_follow_video(self):
        tap = sample()
        tap["events"].append(tap["events"].pop(2))
        tap["events"][-1][1] = 201
        self.assertEqual(response(tap)["status"], 101)

    def test_reject_broken_links(self):
        for index, field, value in [(0, 2, 2), (1, 0, "cancel"), (2, 3, 0), (3, 2, 1),
                                    (4, 3, 155), (5, 3, 1), (5, 1, 191), (0, 3, 110)]:
            with self.subTest(index=index, field=field, value=value):
                tap = sample()
                tap["events"][index][field] = value
                with self.assertRaises(ValueError):
                    response(tap)
        for length in [0, 1, 5, 7]:
            tap = sample()
            tap["events"] = (tap["events"] * 2)[:length]
            with self.assertRaises(ValueError):
                response(tap)

    def test_observer(self):
        for counts in ([0, 0], [1, 1], [0, 5]):
            with self.assertRaises(ValueError):
                response(dict(sample(), observer=counts))
        response(dict(sample(), observer=[15, 0]))
        response(dict(sample(camera=0), observer=[0, 4]))

    def test_only_camera_frames_have_identifiers(self):
        entry = dict(sample(), camera_only=True)
        leave = dict(sample(300, 2, 0), camera_only=True)
        for event in entry["events"][:2]:
            event[2] = 0
        for event in leave["events"][3:]:
            event[2] = 0
        leave["events"][-1][3] = 0
        rows = analyze(dict(game=[entry, leave]))
        self.assertEqual(rows[1]["action"], "exit_untagged")
        for broken in [dict(leave, camera_only=False), dict(leave, after=4)]:
            with self.assertRaises(ValueError):
                response(broken)
        entry["events"][-1][2] = 0
        with self.assertRaises(ValueError):
            response(entry)

    def test_stow_must_follow_the_returned_picture(self):
        leave = dict(sample(300, 2, 0), returned_mode="hidden")
        with self.assertRaises(ValueError):
            response(leave)
        valid = dict(leave, stowed=["status", 500, 4, 0])
        self.assertEqual(response(valid)["draw"], 94)
        for change in (["status", 399, 4, 0], ["status", 500, 3, 0],
                       ["status", 500, 4, 1], ["down", 500, 4, 0]):
            with self.assertRaises(ValueError):
                response(dict(leave, stowed=change))
        with self.assertRaises(ValueError):
            analyze(dict(game=[sample(), valid, sample(480, 5), sample(650, 6, 0)]))

    def test_confirmed_portrait_then_unconfirmed_status(self):
        leave = dict(sample(300, 2, 0), returned_mode="phone",
                     following_status=["status", 500, 4, 0])
        self.assertEqual(response(leave)["draw"], 94)
        for bad in [dict(leave, returned_mode="hidden"), dict(leave, action="open"),
                    dict(leave, following_status=["status", 500, 3, 0]),
                    dict(leave, following_status=["status", 398, 4, 0]),
                    dict(leave, following_status=["status", 500, 4, 1]),
                    dict(leave, following_status=["down", 500, 4, 0])]:
            with self.assertRaises(ValueError):
                response(bad)
        with self.assertRaises(ValueError):
            analyze(dict(game=[sample(), leave, sample(480, 5), sample(650, 6, 0)]))

    def test_pairs(self):
        rows = analyze(dict(game=[sample(), sample(300, 2, 0)]))
        self.assertEqual([s["draw_p95"] for s in summary(rows)], [94, 94])
        for trials in [[], [sample()], [sample(), sample(300, 5, 0)],
                       [sample(), sample(190, 2, 0)], [sample(), sample()]]:
            with self.assertRaises(ValueError):
                analyze(dict(game=trials))

    def test_recorded_windows(self):
        self.check_windows("control", True)
        self.check_windows("control-route", False)

    def check_windows(self, prefix, camera_only):
        docs = Path(__file__).resolve().parents[2] / "docs"
        data = json.loads((docs / f"{prefix}-traces.json").read_text())
        for game in ["pg", "vod"]:
            self.assertEqual(len(data[game]), 40)
            for trial in data[game]:
                self.assertIn("observer", trial)
                self.assertEqual(trial.get("camera_only", False), camera_only and game == "vod")
        events = analyze(data)
        with tempfile.TemporaryDirectory() as temp:
            for file, rows in [(f"{prefix}-events.csv", events),
                               (f"{prefix}-summary.csv", list(summary(events)))]:
                result = Path(temp) / file
                write(result, rows)
                self.assertEqual(result.read_bytes(), (docs / file).read_bytes())

    def test_instrumentation_is_separate(self):
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "preview"
            prepare(dest)
            with self.assertRaises(FileExistsError):
                prepare(dest)
            self.assertIn("--rename-manifest-package com.gta6.ifruit.preview ", (dest / "build.sh").read_text())
            self.assertEqual((dest / "AndroidManifest.xml").read_bytes(), (ANDROID / "AndroidManifest.xml").read_bytes())
            src = Path("src/com/gta6/ifruit/MainActivity.java")
            self.assertIn("registerFrameCommitCallback", (dest / src).read_text())
            self.assertNotIn("IFControl", (ANDROID / src).read_text())
