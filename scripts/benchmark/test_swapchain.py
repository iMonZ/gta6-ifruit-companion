import unittest

import swapchain


def trial():
    return dict(
        profile=["a" * 64, 0, 3, 3840, 2160, 2],
        duration_us=200000,
        samples=3,
        clock_us=[2000] * 6,
        observed=[
            [0, 0, 70000, 13000, 20000],
            [1, 0, 90000, 15000, 40000],
            [2, 80, 60000, 14000, 90000],
        ],
        sent=[[5, 12, 2048, 80]],
        received=[[5, 12, 2048, 40000]],
        udp_pictures=1,
        tcp_pictures=0,
        tls_bytes=5000,
        udp_bytes=20000,
        refreshes=0,
        gpu=[[50000, 7, 11000, 20, 10, 5], [40000, 8, 70000, 10, 2000, 100]],
        pressure=[
            [0, 10240, 0, 0, 0, 0, 0, 0, 0, 0],
            [190, 9216, 10, 1, 120, 100, 100, 90, 9500, 0],
        ],
        ticks=[[1000, 200, 1, 200], [71000, 150, 1, 800], [80000, 80, 2, 100]],
        frames=[[72000, 70, 1, 10, 25] + [0] * 8, [88000, 16, 1, 12, 3] + [0] * 8],
    )


class PresentationTests(unittest.TestCase):
    def test_clock_domains_repeated_observations_and_calibration(self):
        row = swapchain.measure("vod-ref1-f-auto", trial())
        self.assertEqual(row["age_p50"], 70)
        self.assertEqual(row["distinct"], 2)
        self.assertEqual(row["cpu_some_pct"], 5)
        self.assertEqual(row["io_some_pct"], 0.05)
        self.assertEqual(row["mbps"], 1)
        self.assertEqual(row["calibrated"], 1)
        self.assertEqual(row["submit_to_copy_ms_p50"], 11)
        self.assertEqual(row["with_host_gap"], 1)
        self.assertEqual(row["with_arrival"], 1)

    def test_reject_mislabeled_and_invalid_trials(self):
        for change in (
            dict(tcp_pictures=1),
            dict(clock_us=[1000]),
            dict(samples=2),
            dict(profile=["a" * 64, 1, 3, 3840, 2160, 2]),
            dict(received=[]),
        ):
            with self.subTest(change), self.assertRaises(ValueError):
                swapchain.measure("vod-ref1-f-auto", dict(trial(), **change))
        for column in (0, 2, 5, 6, 8):
            data = trial()
            data["pressure"][1][column] = -1
            with self.assertRaises(ValueError):
                swapchain.measure("vod-ref1-f-auto", data)

    def test_host_only_timing_uses_first_observation_and_unique_identity(self):
        d = trial()
        row = swapchain.measure("vod-ref1-f-auto", d)
        self.assertEqual(row["relay_to_seen_ms_p50"], 50)
        self.assertEqual(row["first_seen"], 1)
        d["sent"].append([6, 50, 2000, 80])
        with self.assertRaises(ValueError):
            swapchain.measure("vod-ref1-f-auto", d)
        for column in (0, 1, 2):
            d = trial()
            d["received"][0][column] += 1
            with self.assertRaises(ValueError):
                swapchain.measure("vod-ref1-f-auto", d)
        d = trial()
        d["sent"][0][-1] = 0
        d["received"][0][-1] = 5000
        self.assertEqual(
            swapchain.measure("vod-ref1-f-auto", d)["relay_to_seen_ms_p50"], 15
        )

    def test_loading_gap_while_native_frames_continue(self):
        data = trial()
        data["frames"][0][0] = 30000
        data["frames"][0][1] = 16
        data["frames"][1][0] = 70000
        row = swapchain.loading("ref", data)
        self.assertEqual(row["longest_gap_ms"], 70)
        self.assertEqual(row["frames_in_gap"], 2)
        self.assertEqual(row["max_frame_in_gap_ms"], 16)
        self.assertEqual(row["prior_callback_us"], 200)
        self.assertEqual(row["slowest_frame_prep_ms"], 25)

    def test_factorial_effects_weight_runs_equally(self):
        rows = []
        for name, adjustment in dict(ref=0, host=-8, swap=3, both=-7).items():
            for repeat in (1, 2):
                rows.append(
                    dict(
                        profile=name,
                        phone="Fold7",
                        repeat=repeat,
                        age_p50=100 + repeat + adjustment,
                        matched=repeat * 100,
                    )
                )
        result = swapchain.contrasts(rows, "age_p50")
        self.assertEqual(result["runner_at_3"], -8)
        self.assertEqual(result["runner_at_2"], -10)
        self.assertEqual(result["proton_at_0"], 3)
        self.assertEqual(result["proton_at_1"], 1)
        self.assertEqual(result["both_vs_ref"], -7)
        for bad in (
            rows[:-1],
            rows + rows[:1],
            rows[:-1] + [dict(rows[-1], phone="REDMAGIC")],
        ):
            with self.assertRaises(ValueError):
                swapchain.contrasts(bad, "age_p50")


class ProtonTests(unittest.TestCase):
    @staticmethod
    def create(thread="029c", size="3840 x 2160"):
        return (
            f"1.33:0170:{thread}:info:vkd3d-proton:dxgi_vk_swap_chain_init: "
            f"Creating swapchain ({size}), BufferCount = 2."
        )

    @staticmethod
    def latency(thread="029c", frames=3):
        return (
            f"1.34:0170:{thread}:info:vkd3d-proton:dxgi_vk_swap_chain_init_sync_objects: "
            f"Ensure maximum latency of {frames} frames with KHR_present_wait."
        )

    def test_secondary_swapchains_and_interleaved_logs(self):
        lines = [
            self.create(),
            self.create("0338", "64 x 64"),
            "unrelated",
            self.latency(),
            self.latency("0338", 2),
            self.create("0338", "64 x 64"),
            self.latency("0338", 2),
        ]
        self.assertEqual(swapchain.display_profile(lines), (2, 3))

    def test_missing_or_inconsistent_host_profile(self):
        for lines in (
            [self.create(), self.latency("0338")],
            [self.create(), self.latency(), self.create(), self.latency(frames=2)],
            [self.create(), self.latency(), self.create()],
            [self.create("0338", "64 x 64"), self.latency("0338")],
        ):
            with self.subTest(lines), self.assertRaises(ValueError):
                swapchain.display_profile(lines)
