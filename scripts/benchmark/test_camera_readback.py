import copy
import unittest

from camera_readback import compare, measure


def example(phone, take):
    reuse = (take in (1, 4)) == (phone == "Fold7")
    return dict(handset=phone, take=take, reuse=reuse, duration_us=48_000_000,
                captures=[[0, 1080, int(reuse), int(reuse), 1, 2, 3, 4],
                          [47_970_000, 1080, int(reuse), 0, 250000, 1, 2, 3]],
                pressure=[[i * 100000, i * 50, i * 25, 0, 0, 0, 0, 0, 1, 1, 1, 1]
                          for i in range(481)],
                rows=[[1, 30000, 30000], [250002, 280001, 280001]],
                counters=dict(received=2, overflow=0, timed=2, beforeStart=0, sampled=2, encoded=3),
                times=[0, 30000, 280001], desktop=[1, 250002], observer_us=[-10, 249991],
                gaps=[[30000, 250001, True]], media=dict(changes=1, frames=3, over250=1),
                commands=1000, sha256=f"{phone}-{take}")


class ReadbackTest(unittest.TestCase):
    def setUp(self):
        self.batch = [example(phone, i) for phone in ("Fold7", "REDMAGIC") for i in range(1, 5)]

    def test_boundary_miss_and_matching_pause(self):
        item = compare(self.batch)[0]
        self.assertEqual(item["hits"], 1)
        self.assertEqual(item["acquire_over250"], 0)
        self.assertEqual(item["total_over250"], 1)
        self.assertEqual(item["desktop_pauses"], 1)
        self.assertEqual(item["game_stalled_us"], 12000)
        self.assertEqual(item["p95_total_us"], 250006)
        self.assertEqual(item["p95_acquire_us"], 250000)

    def test_unsampled_heartbeat_is_not_a_new_desktop_picture(self):
        item = self.batch[0]
        item["rows"].insert(1, [1, 180000, -1])
        item["desktop"].insert(1, 1)
        item["observer_us"].insert(1, 180000)
        item["counters"].update(received=3, timed=3)
        self.assertEqual(measure(item)["repeats"], 1)
        self.assertEqual(measure(item)["desktop_pauses"], 1)
        item["rows"][1][2] = 180000
        with self.assertRaises(ValueError):
            measure(item)

    def test_allocation_overlap_uses_fastest_observer_offset(self):
        item = self.batch[0]
        item["observer_us"] = [850000, 250201]
        with self.assertRaises(ValueError):
            measure(item)
        item["observer_us"] = [200, 1000000]
        item["captures"][0][4] = 240000
        result = measure(item)
        self.assertEqual(result["publication_pauses"], 1)
        self.assertEqual(result["allocation_overlap_us"], 239800)

    def test_reject_incomplete_or_mixed_comparison(self):
        with self.assertRaises(ValueError):
            compare(self.batch[:-1])
        for key, value in [("handset", "REDMAGIC"), ("take", 4), ("commands", 1),
                           ("sha256", self.batch[1]["sha256"]), ("reuse", False)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                compare([self.batch[0] | {key: value}, *self.batch[1:]])

    def test_reject_missing_coverage_or_contamination(self):
        for key, i, j, value in [("captures", 0, 2, 0), ("captures", 0, 4, -1),
                                  ("captures", 1, 0, 48000000), ("captures", 1, 1, 720),
                                  ("pressure", 0, 0, 1), ("pressure", 1, 2, -1)]:
            run = copy.deepcopy(self.batch[0])
            run[key][i][j] = value
            with self.subTest(key=key, i=i, j=j), self.assertRaises(ValueError):
                measure(run)
        for edit in [dict(desktop=[1]), dict(times=[0, 30000, 280000]), dict(captures=[]),
                     dict(pressure=self.batch[0]["pressure"][::48]),
                     dict(media=dict(changes=0, frames=3, over250=1))]:
            with self.assertRaises(ValueError):
                measure(self.batch[0] | edit)
