import copy
import json
from pathlib import Path
import tempfile
import unittest

from recording_exit import long_gaps, summarize, verify_clip


class RecordingExit(unittest.TestCase):
    def setUp(self):
        path = Path(__file__).resolve().parents[2] / "docs/camera-exit-recording.json"
        self.runs = json.loads(path.read_text())
        self.run = next(run for run in self.runs if run["mode"] == "hidden")

    def test_published_trials(self):
        pairs = {(g, p, t) for g in ("PengVIn", "Vodka") for p in ("Fold7", "REDMAGIC")
                 for t in (1, 2)}
        self.assertCountEqual([(r["runner"], r["handset"], r["take"]) for r in self.runs], pairs)
        self.assertEqual(len(set(run["sha256"] for run in self.runs)), 8)
        for run in self.runs:
            self.assertGreater(summarize(run)["commit_ms"], 0)

    def test_early_pacing_in_packaged_relays(self):
        path = Path(__file__).resolve().parents[2] / "docs/camera-guard-live.json"
        runs = json.loads(path.read_text())

        def label(run):
            return run["runner"], run["handset"], run["take"]

        self.assertCountEqual(map(label, runs), map(label, self.runs))
        self.assertEqual(sum(run["matched"] for run in runs), 3866)
        seen = set()
        for run in runs:
            self.assertGreater(summarize(run)["commit_ms"], 0)
            report = run["subscription"]
            key = run["runner"], report["sequence"]
            self.assertNotIn(key, seen)
            seen.add(key)
            self.assertTrue(report["guard_enabled"] and report["adaptive"])
            self.assertFalse(report["sharing_enabled"])
            self.assertEqual(report["evicted"], 0)
            self.assertLessEqual(report["guarded_inputs"], report.get("paced", 0))
            decisions = sum(report.get(k, 0) for k in ("paced", "replaced", "stale", "selected"))
            self.assertLessEqual(run["matched"], decisions)
            self.assertLessEqual(run["matched"], run["camera"][0])
            self.assertGreater(run["matched"], run["camera"][0] * .95)
        for runner in ("Vodka", "PengVIn"):
            self.assertTrue(any(r["subscription"]["guarded_inputs"] > 0
                                for r in runs if r["runner"] == runner))

    def test_repeated_exit_on_both_handsets_and_packaged_hosts(self):
        path = Path(__file__).resolve().parents[2] / "docs/camera-double-record.json"
        runs = json.loads(path.read_text())
        self.assertEqual(len({r["sha256"] for r in runs}), 8)
        self.assertCountEqual([(run["runner"], run["handset"], run["take"]) for run in runs],
                              [(game, phone, take) for game in ("PengVIn", "Vodka")
                               for phone in ("Fold7", "REDMAGIC") for take in (1, 2)])
        for run in runs:
            with self.subTest(runner=run["runner"], handset=run["handset"], take=run["take"]):
                result = summarize(run)
                self.assertLess(result["repeat_ms"], result["commit_ms"])
                early = run["handset"] == "REDMAGIC"
                self.assertEqual(run["confirmed"], "early" if early else "standard")
                report = run["subscription"]
                self.assertEqual(report["guard_enabled"], early)
                self.assertTrue(report["adaptive"])
                self.assertFalse(report["sharing_enabled"])
                if not early:
                    self.assertEqual(report["guarded_inputs"], 0)
                self.assertEqual(report["evicted"], 0)
                self.assertGreater(run["matched"], run["camera"][0] * .95)
                self.assertLessEqual(run["matched"], run["camera"][0])

    def test_missing_proof(self):
        for key, bad in (("backs", 2), ("red", [0.9, 0.01]), ("camera", [0, 1]),
                         ("portrait", [1, 4]), ("mode", "phone"), ("after", 0)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                summarize(dict(self.run, **{key: bad}))
        for key, bad in (("seconds", 1), ("changes", 0)):
            with self.assertRaises(ValueError):
                summarize(dict(self.run, media=dict(self.run["media"], **{key: bad})))

    def test_stow_cannot_replace_a_picture(self):
        for index in range(len(self.run["events"])):
            run = copy.deepcopy(self.run)
            del run["events"][index]
            with self.subTest(index=index), self.assertRaises(ValueError):
                summarize(run)

    def test_record_must_precede_exit_on_same_camera(self):
        for index, col, bad in ((0, 2, 0), (1, 1, 100000), (1, 0, "cancel"), (2, 2, 0)):
            run = copy.deepcopy(self.run)
            run["events"][index][col] = bad
            with self.assertRaises(ValueError):
                summarize(run)

    def test_repeated_exit_requires_two_complete_taps_before_the_portrait(self):
        run = copy.deepcopy(self.run)
        run["exit_taps"] = 2
        with self.assertRaises(ValueError):
            summarize(run)
        events = run["events"]
        t = events[2][3] + 35
        camera = run["route"]
        events[4:4] = [["down", t, camera, t], ["up", t + 1, camera, t]]
        result = summarize(run)
        self.assertEqual(result["repeat_ms"], 35)
        self.assertEqual(result["commit_ms"], summarize(self.run)["commit_ms"])
        for key, value in (("backs", 2), ("exit_taps", 1), ("exit_taps", 3)):
            with self.assertRaises(ValueError):
                summarize(dict(run, **{key: value}))
        # A later independent retry must not be credited as a duplicate.
        late = copy.deepcopy(run)
        delta = 350 - result["repeat_ms"]
        for event in late["events"][4:]:
            event[1] += delta
            if event[0] in ("down", "up", "stage", "draw"):
                event[3] += delta
        with self.assertRaisesRegex(ValueError, "two quick Exit"):
            summarize(late)
        for row, field, value in ((4, 0, "cancel"), (5, 0, "cancel"), (4, 2, 0),
                                  (5, 2, 0), (4, 3, t - 35), (5, 3, t - 1),
                                  (4, 1, t - 1), (5, 1, t + 1000)):
            changed = copy.deepcopy(run)
            changed["events"][row][field] = value
            with self.subTest(row=row, field=field), self.assertRaises(ValueError):
                summarize(changed)

    def test_gap_boundary_and_held_last_frame(self):
        packets = [(t, None) for t in [0, 250000, 500001, 520001, 820001]]
        self.assertEqual(long_gaps(packets), [[250000, 250001, False], [520001, 300000, True]])
        with self.assertRaises(ValueError):
            summarize(dict(self.run, gaps=[]))

    def test_wrong_clip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "wrong.mp4"
            path.write_bytes(b"wrong clip")
            with self.assertRaisesRegex(ValueError, "digest"):
                verify_clip(self.run, path)
