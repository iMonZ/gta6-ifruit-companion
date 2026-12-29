import unittest

from camera_writes import analyze, check_live_batch, relative_age, replays


def trial():
    return dict(subscription=dict(writes_at_least_80ms=1, max_write_us=250000, socket_bytes=5000,
                                  evicted=0, writes_evicted=0,
                                  slow_writes=[dict(begin_us=0, duration_us=32000, bytes=2000),
                                               dict(begin_us=60000, duration_us=250000, bytes=1000)]),
                decisions=[[10, "selected"], [30, "replaced"], [20, "paced"], [40, "selected"]],
                decision_us=[[35000, 1000], [51000, 2000], [50000, 20], [315000, 34000]],
                times=[0, 10000, 300000], rows=[[10, 18000, 10000], [40, 310000, 300000]])


class CameraWriteTest(unittest.TestCase):
    def test_count_only_intersections_with_selection(self):
        run = trial()
        stats = analyze(run)
        self.assertEqual(stats["writes"], 2)
        self.assertEqual(stats["max_input_us"], 231020)
        self.assertEqual(stats["selection_gaps"], 1)
        self.assertEqual(stats["overlap_us"], 250000)
        self.assertEqual(stats["pauses"], [dict(start_us=10000, duration_us=290000,
                                                   selection_us=280000, overlap_us=250000)])
        run["decision_us"][0][0] = 100000
        self.assertEqual(analyze(run)["overlap_us"], 210000)

    def test_opening_and_intermediate_samples(self):
        run = trial()
        run["times"] = [0, 280000, 560000]
        run["rows"] = [[10, 290000, 280000], [20, 370000, -1], [40, 600000, 560000]]
        run["decisions"][2][1] = "selected"
        result = analyze(run)
        self.assertEqual(len(result["pauses"]), 2)
        self.assertIsNone(result["pauses"][0]["overlap_us"])
        self.assertEqual(result["pauses"][1]["overlap_us"], 250000)

    def test_missing_mismatched_or_truncated_events(self):
        for key in ["evicted", "writes_evicted", "max_write_us", "writes_at_least_80ms", "socket_bytes"]:
            run = trial()
            run["subscription"][key] += 1 if key != "socket_bytes" else -4000
            with self.subTest(key=key), self.assertRaises(ValueError):
                analyze(run)
        for key, i, row in [("decision_us", 0, [-1, 1]), ("decision_us", 1, [10, 11]),
                            ("decision_us", 3, [34999, 1]), ("decisions", 0, [10, "stale"])]:
            run = trial()
            run[key][i] = row
            with self.subTest(key=key), self.assertRaises(ValueError):
                analyze(run)
        run = trial()
        run["subscription"]["slow_writes"][1]["begin_us"] = 10000
        with self.assertRaises(ValueError):
            analyze(run)


class LiveBatchTest(unittest.TestCase):
    def test_matched_pairs(self):
        runs = [dict(handset=phone, take=take, runner="Vodka", chunked=take == 4,
                     confirmed="early" if phone == "REDMAGIC" else "standard",
                     replay_seconds=60, commands=100, sha256=f"{phone}-{take}")
                for phone in ("Fold7", "REDMAGIC") for take in (4, 5)]
        check_live_batch(runs)
        for edit in [dict(take=5), dict(runner="PengVIn"), dict(chunked=False),
                     dict(commands=99), dict(replay_seconds=30), dict(confirmed="early"),
                     dict(sha256=runs[1]["sha256"])]:
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                check_live_batch([runs[0] | edit, *runs[1:]])


class HeldPictureTest(unittest.TestCase):
    def test_constant_offset_and_time_holding_last_picture(self):
        rows = [[1, 10, 0], [100001, 100010, 100000], [200001, 400010, 200000]]
        first = relative_age(rows)
        self.assertEqual(first, relative_age([[s, a+900000, p] for s, a, p in rows]))
        self.assertEqual(first["held_p95_us"], 270000)
        self.assertEqual(first["held_over250_pct"], 10.0)
        with self.assertRaises(ValueError):
            relative_age([[0, 0, 0]])


class ReplayTest(unittest.TestCase):
    def setUp(self):
        self.runs = []
        for phone in ("Fold7", "REDMAGIC"):
            for take in range(1, 5):
                item = trial()
                item["subscription"].update(sharing_enabled=False, guard_enabled=phone == "REDMAGIC", adaptive=True)
                item.update(handset=phone, take=take, sha256=f"{phone}-{take}",
                            chunked=(phone == "Fold7") == (take in (1, 4)),
                            local=[[i*1000000//44, i*1000000//44+20, 1024] for i in range(890)],
                            counters=dict(received=2, overflow=0, timed=2, beforeStart=0, sampled=2, encoded=3),
                            media=dict(frames=3, changes=1, seconds=22, over250=1,
                                       max_ms=21960, excess250_ms=21710))
                for decision in item["decisions"]:
                    decision[0] = 1 + (decision[0] // 10 - 1) * 1000000 // 44
                item["rows"][0][0] = 1
                item["rows"][1][0] = 1 + 3000000 // 44
                item["times"][-1] = item["rows"][-1][2] = item["counters"]["spanUs"] = 21970000
                item["gaps"] = [[10000, 21960000, True]]
                self.runs.append(item)

    def test_complete_and_corrupt_batch(self):
        self.assertEqual(len(list(replays(self.runs))), 8)
        for edit in [dict(chunked=False), dict(handset="REDMAGIC"), dict(local=[]),
                     dict(sha256=self.runs[1]["sha256"]), dict(gaps=[])]:
            with self.assertRaises(ValueError):
                list(replays([self.runs[0] | edit, *self.runs[1:]]))

    def test_repeated_source_sizes_and_cadence(self):
        self.runs[-1]["local"][301][2] += 1
        with self.assertRaisesRegex(ValueError, "local 44 Hz"):
            list(replays(self.runs))
        self.runs[-1]["local"][301][2] -= 1
        self.runs[-1]["decisions"][1][0] += 1
        with self.assertRaisesRegex(ValueError, "phone replay input"):
            list(replays(self.runs))
