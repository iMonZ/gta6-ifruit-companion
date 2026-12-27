// SPDX-License-Identifier: GPL-3.0-or-later
//! The encoder sees exact frame repeats. Only the GPU hook schedules copies.
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};

#[derive(Default)]
pub(crate) struct Cadence {
    still_since: AtomicU64,
}

impl Cadence {
    pub(crate) const fn new() -> Self {
        Self {
            still_since: AtomicU64::new(0),
        }
    }

    pub(crate) fn reset(&self) {
        self.still_since.store(0, Relaxed);
    }

    pub(crate) fn repeated(
        &self,
        now: u64,
        native: bool,
        refresh: bool,
        previous: (&[u8], u8),
        next: (&[u8], u8),
    ) -> bool {
        let same = !refresh && previous == next;
        if native && same {
            let _ = self.still_since.compare_exchange(0, now, Relaxed, Relaxed);
        } else {
            self.reset();
        }
        same
    }

    pub(crate) fn fps(&self, now: u64, requested: u32, camera: bool) -> u32 {
        let since = self.still_since.load(Relaxed);
        if !camera && since != 0 && now.saturating_sub(since) >= 1200 {
            // Match PengVIn. Unsolicited updates still get sampled every
            // 50 ms unless the viewer has explicitly chosen a lower rate.
            requested.min(20)
        } else {
            requested
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const FRAME: (&[u8], u8) = (&[12, 54, 83, 255], 62);

    #[test]
    fn only_identical_pixels_and_quality_can_skip_jpeg() {
        let rate = Cadence::new();
        assert!(!rate.repeated(1, true, false, (&[], 0), FRAME));
        assert!(rate.repeated(2, true, false, FRAME, FRAME));
        assert!(!rate.repeated(3, true, false, FRAME, (FRAME.0, 63)));
        assert!(!rate.repeated(4, true, false, FRAME, (&[12, 54, 84, 255], 62)));
        assert!(!rate.repeated(5, true, true, FRAME, FRAME));
    }

    #[test]
    fn sustained_stillness_limits_readback_without_changing_user_cap() {
        let rate = Cadence::new();
        assert_eq!(rate.fps(8000, 60, false), 60);
        assert!(rate.repeated(8000, true, false, FRAME, FRAME));
        assert!(rate.repeated(8900, true, false, FRAME, FRAME));
        assert_eq!(rate.fps(9199, 60, false), 60);
        assert_eq!(rate.fps(9200, 60, false), 20);
        assert_eq!(rate.fps(9200, 10, false), 10);
        assert_eq!(rate.fps(9200, 60, true), 60);
        assert!(rate.repeated(9201, false, false, FRAME, FRAME));
        assert_eq!(rate.fps(9202, 60, false), 60);
    }

    #[test]
    fn activity_refresh_and_new_pixels_end_idle_immediately() {
        let rate = Cadence::new();
        for reason in 0..3 {
            rate.repeated(100, true, false, FRAME, FRAME);
            assert_eq!(rate.fps(1500, 30, false), 20);
            match reason {
                0 => rate.reset(),
                1 => assert!(!rate.repeated(1500, true, true, FRAME, FRAME)),
                _ => assert!(!rate.repeated(1500, true, false, FRAME, (&[1, 2, 3, 4], 62))),
            }
            assert_eq!(rate.fps(1500, 30, false), 30);
        }
    }
}
