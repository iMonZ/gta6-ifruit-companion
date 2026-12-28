import unittest

from startup import summarize


class StartupTest(unittest.TestCase):
    def setUp(self):
        # Desktop us and phone ms have independent origins. Picture 1 was
        # rejected, 2 was accepted between samples, 3 is the first we see.
        self.run = dict(
            control=0, setup=105, deferred=1, epoch_change_ns=100,
            clocks=[[0, 20000, -10]] * 3 + [[20000000, 20020000, 19990]] * 3,
            jpeg=[[-100, 0], [-40, 40000]],
            avc=[[1, 0, 200], [2, 80, 100], [3, 120, 80], [4, 1000, 70]],
            relay=[[110000, 5, 1, 200], [111000, 6, 1, 205],
                   [130000, 5, 2, 100], [131000, 6, 2, 204],
                   [160000, 5, 3, 80], [162000, 6, 3, 204],
                   [1030000, 5, 4, 70], [1032000, 6, 4, 204]],
            observations=[[60000, 80000, -40, 50], [110000, 130000, 0, 51],
                          [150000, 170000, 80, 12], [180000, 200000, 120, 50],
                          [1080000, 1100000, 1000, 50], [1120000, 1140000, 1000, 50]],
        )

    def test_acceptance_and_observation_are_independent(self):
        result = summarize(**self.run)
        self.assertEqual((result['accepted_first'], result['observed_first']), (2, 3))
        self.assertEqual(result['reply_gap_ms'], 91)
        self.assertEqual(result['visible_gap_ms'], 120)
        self.assertEqual(result['to_observation_ms'], 150)
        self.assertEqual(result['age_median_ms'], 90)
        self.assertEqual(result['age_p95_ms'], 110)
        self.assertEqual(result['distinct'], 1)
        self.assertEqual(result['assembly_to_observation_median_ms'], 60)
        self.assertEqual(result['assembly_to_observation_p95_ms'], 60)
        self.assertEqual(result['over_250'], 0)

    def test_missing_last_jpeg_is_unknown(self):
        self.run['observations'].pop(0)
        self.assertIsNone(summarize(**self.run)['visible_gap_ms'])

    def test_ambiguous_stamps_do_not_identify_video(self):
        self.run['avc'][1][1] = 120
        self.assertEqual(summarize(**self.run)['observed_first'], 4)

    def test_cannot_count_desktop_before_assembly(self):
        self.run['relay'][4][0] = 210000
        self.run['relay'][5][0] = 211000
        self.assertEqual(summarize(**self.run)['observed_first'], 4)

    def test_sparse_matches_do_not_support_age_percentiles(self):
        self.run['observations'][-1][2] = None
        result = summarize(**self.run)
        self.assertEqual(result['coverage_pct'], 50)
        self.assertIsNone(result['age_p95_ms'])
        self.assertEqual(result['reply_gap_ms'], 91)

    def test_rejected_and_missing_are_separate(self):
        self.run['relay'] = self.run['relay'][2:]
        result = summarize(**self.run)
        self.assertEqual(result['refreshes'], 0)
        self.assertEqual(result['unanswered'], 1)
        self.assertEqual(result['accepted_first'], 2)

    def test_unambiguous_matching_requires_unique_stamp_across_codecs(self):
        self.run['jpeg'][-1][0] = 120
        result = summarize(**self.run)
        self.assertIsNone(result['visible_gap_ms'])
        self.assertEqual(result['observed_first'], 4)

    def test_mismatch_fails_closed(self):
        for key, value in [('deferred', 0), ('clocks', []), ('epoch_change_ns', -2000000),
                           ('avc', [[1, 0, 201]]), ('observations', [])]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                summarize(**{**self.run, key: value})
