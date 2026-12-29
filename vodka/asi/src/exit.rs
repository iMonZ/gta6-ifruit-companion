// SPDX-License-Identifier: GPL-3.0-or-later
//! A Back press is intent, never proof that the viewfinder has closed.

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
