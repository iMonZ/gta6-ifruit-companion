// SPDX-License-Identifier: GPL-3.0-or-later
//! Convert relative camera travel into a right-stick deflection.
use std::time::{Duration, Instant};

pub(crate) const BURST: Duration = Duration::from_millis(6);
pub(crate) const EXPIRE: Duration = Duration::from_millis(45);

// A native game control and a physical stick reach different stages of
// the input pipeline. Both use the same velocity and direction history.
pub(crate) struct Response {
    pub(crate) compensation: f32,
    pub(crate) slow_extra: f32,
    pub(crate) slope: f32,
    pub(crate) fast_extra: f32,
}

impl Default for Response {
    fn default() -> Self {
        // Vodka merges this signal into the physical gamepad report.
        Self {
            compensation: 0.365,
            slow_extra: 0.,
            slope: 0.00046,
            fast_extra: 0.00021,
        }
    }
}

#[derive(Default)]
pub(crate) struct Motion {
    last: Option<Instant>,
    gain: f32,
    velocity: [f32; 2],
    travel: [f32; 2],
    distance: f32,
}

impl Motion {
    pub(crate) fn add(&mut self, x: f32, y: f32, now: Instant) {
        if !x.is_finite() || !y.is_finite() || (x == 0. && y == 0.) {
            *self = Self::default();
            return;
        }
        let dt = match self.last {
            Some(last) if now.saturating_duration_since(last) < EXPIRE => {
                now.saturating_duration_since(last).as_secs_f32()
            }
            _ => {
                *self = Self::default();
                0.020 // First sample at the nominal 50 Hz handset rate.
            }
        };

        // Integrate counts with a time-based decay. Packets arriving together
        // contribute their full distance, without dividing by a tiny interval.
        // Give each part of a burst the same weight as its first packet.
        let (decay, history) = if dt < BURST.as_secs_f32() {
            (1., 1.)
        } else {
            self.last = Some(now);
            let decay = (-dt / 0.035).exp();
            self.gain = (1. - decay) / dt;
            (decay, (-dt / 0.160).exp())
        };
        for (i, delta) in [x, y].into_iter().enumerate() {
            self.velocity[i] = (self.velocity[i] * decay + delta * self.gain).clamp(-1200., 1200.);
        }
        // Discard direction history on a clear reversal. Otherwise the old
        // pan can suppress the next one even after velocity changes sign.
        let [vx, vy] = self.velocity;
        let [tx, ty] = self.travel;
        let speed = vx.hypot(vy);
        let reversed = speed > 15. && vx * tx + vy * ty < -0.8 * speed * tx.hypot(ty);
        let keep = if reversed { 0. } else { history };
        self.travel = [tx * keep + x, ty * keep + y];
        self.distance = self.distance * keep + x.hypot(y);
    }

    pub(crate) fn sample(&self, now: Instant, curve: Response) -> [f32; 2] {
        if self
            .last
            .is_none_or(|t| now.saturating_duration_since(t) >= EXPIRE)
        {
            return [0.; 2];
        }
        let [x, y] = self.velocity;
        let speed = x.hypot(y);
        if speed < 1. {
            return [0.; 2];
        }
        // The game ignores small stick values and accelerates sharply above
        // half travel. Only compensate for the dead zone on a consistent
        // turn. Compare net travel to total distance over roughly 160 ms.
        let net = self.travel[0].hypot(self.travel[1]);
        let straight = ((net / self.distance.max(0.001) - 0.90) / 0.09).clamp(0., 1.);
        // A clear reversal should not have to undo the entire 160 ms history.
        let turning = ((speed - 75.) / 80.).clamp(0., 1.);
        let deliberate = straight.max(turning) * (net / 2.6).min(1.) * (speed / 24.).min(1.);
        let strength = (curve.compensation * deliberate
            + speed.min(150.) * curve.slow_extra
            + speed * curve.slope
            + (speed - 300.).max(0.) * curve.fast_extra)
            .min(1.);
        let scale = strength / speed;
        [x * scale, y * scale]
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn pan(hz: u32, rate: f32, split: bool) -> [f32; 2] {
        let mut motion = Motion::default();
        let start = Instant::now();
        for i in 0..hz {
            let t = start + Duration::from_secs_f64(f64::from(i) / f64::from(hz));
            let step = rate / hz as f32;
            if split {
                motion.add(step * 0.25, 0., t);
                motion.add(step * 0.75, 0., t + Duration::from_micros(300));
            } else {
                motion.add(step, 0., t);
            }
        }
        motion.sample(start + Duration::from_secs(1), Response::default())
    }

    #[test]
    fn packet_rate_and_splits_preserve_steady_deflection() {
        for speed in [25., 100., 150., 300., 600.] {
            let reference = pan(50, speed, false);
            for hz in [25, 30, 47, 52, 60, 90, 120] {
                for split in [false, true] {
                    let [x, y] = pan(hz, speed, split);
                    assert!(
                        (x - reference[0]).abs() < 0.001,
                        "{speed} {hz} {split}: {x}"
                    );
                    assert_eq!(y, 0.);
                }
            }
        }
    }

    #[test]
    fn avoids_the_dead_zone_without_saturating_moderate_pans() {
        let mut previous = 0.;
        for (rate, lo, hi) in [
            (25., 0.34, 0.38),
            (150., 0.39, 0.44),
            (300., 0.45, 0.51),
            (600., 0.63, 0.78),
            (1200., 0.98, 1.),
        ] {
            let x = pan(50, rate, false)[0];
            assert!(x >= lo && x <= hi && x > previous);
            assert_eq!(x, -pan(50, -rate, false)[0]);
            previous = x;
        }
    }

    #[test]
    fn no_stale_input_after_silence_stop_or_invalid_data() {
        let start = Instant::now();
        for pause in [45, 46, 250] {
            let mut motion = Motion::default();
            motion.add(8., 0., start);
            let later = start + Duration::from_millis(pause);
            assert_eq!(motion.sample(later, Response::default()), [0.; 2]);
            motion.add(0., -7., later);
            let [x, y] = motion.sample(later, Response::default());
            assert_eq!(x, 0.);
            assert!(y < 0.);
            for stop in [0., f32::NAN, f32::INFINITY] {
                motion.add(5., 1., later);
                motion.add(stop, 0., later);
                assert_eq!(motion.sample(later, Response::default()), [0.; 2]);
            }
        }
    }

    #[test]
    fn alternating_noise_does_not_engage_the_stick() {
        let start = Instant::now();
        let mut motion = Motion::default();
        for i in 0..100 {
            let t = start + Duration::from_millis(20 * i);
            motion.add(if i % 2 == 0 { 0.7 } else { -0.7 }, 0., t);
            assert!(motion.sample(t, Response::default())[0].abs() < 0.22);
        }
    }

    #[test]
    fn diagonals_are_bounded_and_reversals_settle() {
        let mut motion = Motion::default();
        let start = Instant::now();
        for i in 0..50 {
            let t = start + Duration::from_millis(20 * i);
            motion.add(6., -6., t);
            let [x, y] = motion.sample(t, Response::default());
            assert!((x + y).abs() < 0.0001 && x.hypot(y) <= 1.00001);
        }
        for i in 50..56 {
            let t = start + Duration::from_millis(20 * i);
            motion.add(-6., 6., t);
            let [x, y] = motion.sample(t, Response::default());
            if i >= 51 {
                assert!(x <= 0. && y >= 0.);
            }
            if i >= 52 {
                assert!(x < -0.25 && y > 0.25);
            }
        }
    }
}
