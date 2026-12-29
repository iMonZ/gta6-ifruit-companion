// SPDX-License-Identifier: GPL-3.0-or-later
//! A Back press is intent, never proof that the viewfinder has closed.

pub(crate) const PORTRAIT_TIMEOUT_MS: u64 = 350;

// A pipeline stall can stop the phone render target before the game
// tick resumes. Keep only the existing screen identity for up to 250 ms
// more, measured from the last real draw, never from a previous hold.
pub(crate) fn hold_camera(age_ms: u64, continuing: bool, hud: bool, eligible: bool) -> bool {
    continuing && hud && eligible && (PORTRAIT_TIMEOUT_MS..600).contains(&age_ms)
}

#[derive(Default)]
pub(crate) struct Exit {
    request: Option<(u32, u64)>,
}

impl Exit {
    pub(crate) const fn new() -> Self {
        Self { request: None }
    }

    pub(crate) fn pressed(&mut self, route: u32, now_ms: u64) {
        self.request = (route != 0).then_some((route, now_ms));
    }

    pub(crate) fn confirmed(&mut self, route: u32, now_ms: u64, hud: Option<bool>) -> bool {
        let Some((expected, start)) = self.request else {
            return false;
        };
        // Bound the exception to this input and this activation. An absent
        // component or unreadable HUD must still take the passive path.
        if route != expected || !(start..=start.saturating_add(350)).contains(&now_ms) {
            self.request = None;
            return false;
        }
        if hud != Some(false) {
            return false;
        }
        self.request = None;
        true
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_stalled_render_can_preserve_an_existing_viewfinder_only() {
        // A 470 ms tick interval left the phone target 458 ms old, then
        // it was fresh again 27 ms later. No HUD transition occurred.
        for age in [350, 458, 599] {
            assert!(hold_camera(age, true, true, true));
            assert!(!hold_camera(age, false, true, true));
            assert!(!hold_camera(age, true, false, true));
            assert!(!hold_camera(age, true, true, false));
        }
        for age in [0, 8, 349, 600, u64::MAX] {
            assert!(!hold_camera(age, true, true, true));
        }
    }

    #[test]
    fn only_confirmed_absence_after_back_consumes_the_request() {
        let mut exit = Exit::new();
        assert!(!exit.confirmed(1, 10, Some(false)));
        exit.pressed(1, 20);
        assert!(!exit.confirmed(1, 40, Some(true)));
        assert!(!exit.confirmed(1, 100, None));
        assert!(exit.confirmed(1, 180, Some(false)));
        assert!(!exit.confirmed(1, 190, Some(false)));
    }

    #[test]
    fn stale_hidden_or_reopened_cameras_keep_passive_debounce() {
        for (route, time) in [(0, 100), (2, 100), (1, 421), (1, 1)] {
            let mut exit = Exit::new();
            exit.pressed(1, 70);
            assert!(!exit.confirmed(route, time, Some(false)));
            assert!(!exit.confirmed(1, 200, Some(false)));
        }
        let mut exit = Exit::new();
        exit.pressed(0, 20);
        assert!(!exit.confirmed(0, 30, Some(false)));
    }
}
