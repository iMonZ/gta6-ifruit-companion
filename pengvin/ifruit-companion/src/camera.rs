//! PengVIn viewfinder composition and title-local camera input.
//! Collect Android and browser deltas between game ticks. Only the game thread calls
//! PAD::SET_CONTROL_VALUE_NEXT_FRAME. No desktop device is opened or driven.

use crate::server::{Bridge, camera_motion};
use std::sync::Mutex;
use std::time::{Duration, Instant};

pub const SIDE: usize = 512;
const OUT_W: usize = 512;
const OUT_H: usize = 1024;
const LOOK_LR: u64 = 0xa987_235f; // INPUT_LOOK_LR
const LOOK_UD: u64 = 0xd204_7988; // INPUT_LOOK_UD
// The native control responds to smaller inputs than the gamepad path.
// Reduce gain above 150 counts/s where the game starts accelerating.
const NATIVE: camera_motion::Response = camera_motion::Response {
    compensation: 0.235,
    slow_extra: 0.00032,
    slope: 0.00047,
    fast_extra: 0.0002,
};
const MAX_AGE: Duration = Duration::from_millis(75);

#[derive(Default)]
struct Motion {
    // Preserve the one-shot path for individual swipes. Switch to a timed
    // stick only after a second input interval, never for a split packet.
    pan: camera_motion::Motion,
    first: Option<Instant>,
    continuous: bool,
    delta: [f32; 2],
    last_input: Option<Instant>,
    last_tick: Option<Instant>,
    viewer_required: bool,
}

impl Motion {
    fn add(&mut self, dx: f32, dy: f32, viewer: bool, now: Instant) {
        if !dx.is_finite() || !dy.is_finite() || (dx == 0. && dy == 0.) {
            *self = Self::default();
            return;
        }
        if self
            .last_input
            .is_some_and(|at| now.saturating_duration_since(at) >= camera_motion::EXPIRE)
        {
            *self = Self::default();
        }
        self.last_input = Some(now);
        self.viewer_required |= viewer;
        self.pan.add(dx, dy, now);
        let first = *self.first.get_or_insert(now);
        if now.saturating_duration_since(first) >= camera_motion::BURST {
            self.continuous = true;
            self.delta = [0.; 2];
            return;
        }
        for (v, d) in self.delta.iter_mut().zip([dx, dy]) {
            *v = (*v + d).clamp(-4000., 4000.);
        }
    }

    fn sample(&mut self, now: Instant, viewer: bool) -> [f32; 2] {
        if self.viewer_required && !viewer
            || self
                .last_input
                .is_none_or(|at| now.saturating_duration_since(at) >= MAX_AGE)
        {
            *self = Self::default();
            return [0.; 2];
        }
        if self.continuous {
            return self.pan.sample(now, NATIVE);
        }
        // Integrate counts over time rather than repeating the last packet.
        // Keep at most a few frames of travel, even after a large swipe.
        let dt = self.last_tick.replace(now).map_or(1. / 60., |t| {
            now.saturating_duration_since(t)
                .as_secs_f32()
                .clamp(0.004, 0.05)
        });
        let limit = dt * 1050.;
        let mut axes = [0.; 2];
        for (axis, delta) in axes.iter_mut().zip(&mut self.delta) {
            if delta.abs() < 0.25 {
                *delta = 0.;
                continue;
            }
            let step = delta.clamp(-limit, limit);
            *delta = (*delta - step).clamp(-32., 32.);
            // The title ignores small stick deflections. Keep a true neutral
            // position at rest and cross its dead zone only for actual motion.
            *axis = 0.22 * step.signum() + 0.78 * step / limit;
        }
        axes
    }
}

#[derive(Default)]
pub struct Controller {
    native: std::sync::OnceLock<u64>,
    motion: Mutex<Motion>,
}
impl Controller {
    pub fn new() -> Self {
        Self::default()
    }
    pub fn bind(&self, id: u64) {
        let _ = self.native.set(id);
    }
    pub fn clear_pending(&self) {
        *self.motion.lock().unwrap_or_else(|e| e.into_inner()) = Motion::default();
    }
    pub fn look(&self, bridge: &Bridge, dx: f32, dy: f32) -> Result<(), &'static str> {
        if self.native.get().is_none() {
            return Err("camera_input_unavailable");
        }
        self.motion.lock().unwrap_or_else(|e| e.into_inner()).add(
            dx,
            dy,
            bridge.has_viewer(),
            Instant::now(),
        );
        Ok(())
    }
    #[cfg(test)]
    pub(crate) fn has_motion(&self) -> bool {
        self.motion.lock().unwrap().last_input.is_some()
    }
    pub fn tick(&self, host: pengvin_mod::Host, bridge: &Bridge) {
        let Some(&native) = self.native.get() else {
            return;
        };
        if bridge.camera_mouse_allowed().is_err() {
            self.clear_pending();
            return;
        }
        let axes = self
            .motion
            .lock()
            .unwrap_or_else(|e| e.into_inner())
            .sample(Instant::now(), bridge.has_viewer());
        for (control, value) in [LOOK_LR, LOOK_UD].into_iter().zip(axes) {
            if value != 0. {
                // SAFETY: resolved PAD::SET_CONTROL_VALUE_NEXT_FRAME on the title
                // thread. Arguments are the player pad, action hash and f32 bits.
                let _ = unsafe {
                    host.natives()
                        .call::<1>(native, &[0, control, u64::from(value.to_bits())])
                };
            }
        }
    }
}

/// Packs a `side`×`side` RGBA frame (the centre square of the game frame) into the 512×1024
/// streamed phone frame: the viewfinder square on the top half, a dark panel below it for the
/// app's own camera buttons. Uses fixed-point bilinear interpolation with a precomputed X table
/// and fills only the bottom panel so the top half is written once.
pub fn compose_frame(src: &[u8], side: usize, out: &mut [u8]) {
    let total_bytes = OUT_W * OUT_H * 4;
    debug_assert!(out.len() >= total_bytes);
    let top_bytes = SIDE * OUT_W * 4;
    let has_source = side != 0 && src.len() >= side * side * 4;
    let panel_start = if has_source { top_bytes } else { 0 };
    out[panel_start..total_bytes]
        .as_chunks_mut::<4>()
        .0
        .fill([10, 10, 14, 255]);
    if !has_source {
        return;
    }
    let scale = side as f32 / SIDE as f32;
    let max_idx = side - 1;
    let mut x_lut = [(0usize, 0usize, 0u32); SIDE];
    for (x, entry) in x_lut.iter_mut().enumerate() {
        let fx = ((x as f32 + 0.5) * scale - 0.5).clamp(0.0, max_idx as f32);
        let x0 = fx.floor() as usize;
        let x1 = (x0 + 1).min(max_idx);
        let wx = ((fx - x0 as f32) * 256.0 + 0.5) as u32;
        *entry = (x0 * 4, x1 * 4, wx);
    }
    let row_stride = side * 4;
    for y in 0..SIDE {
        let fy = ((y as f32 + 0.5) * scale - 0.5).clamp(0.0, max_idx as f32);
        let y0 = fy.floor() as usize;
        let y1 = (y0 + 1).min(max_idx);
        let wy = ((fy - y0 as f32) * 256.0 + 0.5) as u32;
        let inv_wy = 256 - wy;
        let row0 = y0 * row_stride;
        let row1 = y1 * row_stride;
        let dst_row = y * OUT_W * 4;
        for (x, &(ox0, ox1, wx)) in x_lut.iter().enumerate() {
            let inv_wx = 256 - wx;
            let i00 = row0 + ox0;
            let i10 = row0 + ox1;
            let i01 = row1 + ox0;
            let i11 = row1 + ox1;
            let o = dst_row + x * 4;
            for c in 0..3 {
                let top = src[i00 + c] as u32 * inv_wx + src[i10 + c] as u32 * wx;
                let bot = src[i01 + c] as u32 * inv_wx + src[i11 + c] as u32 * wx;
                out[o + c] = ((top * inv_wy + bot * wy + 32_768) >> 16) as u8;
            }
            out[o + 3] = 255;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn steady_turn_does_not_depend_on_game_tick_rate() {
        for rate in [25., 150., 300.] {
            let mut reference = None;
            for input_ms in [10, 20, 40] {
                for tick_ms in [8, 16, 32, 40] {
                    let mut motion = Motion::default();
                    let base = Instant::now();
                    for ms in 0..1000 {
                        let now = base + Duration::from_millis(ms);
                        if ms % input_ms == 0 {
                            motion.add(rate * input_ms as f32 / 1000., 0., true, now);
                        }
                        if ms % tick_ms == 0 {
                            let [x, y] = motion.sample(now, true);
                            if ms > 800 {
                                assert_eq!(y, 0.);
                                assert!(x > 0.22 && x < 0.5);
                                assert!((x - *reference.get_or_insert(x)).abs() < 0.001);
                            }
                        }
                    }
                }
            }
        }
    }

    #[test]
    fn continuous_turn_releases_on_stop_expiry_or_lost_viewer() {
        let base = Instant::now();
        let last = base + Duration::from_millis(20);
        for stop in [0, 1, 2] {
            let mut motion = Motion::default();
            motion.add(6., 0., true, base);
            motion.add(6., 0., true, last);
            assert!(motion.sample(last, true)[0] > 0.3);
            let end = match stop {
                0 => {
                    motion.add(0., 0., true, last);
                    last
                }
                1 => last + Duration::from_millis(45),
                _ => {
                    assert_eq!(motion.sample(last, false), [0.; 2]);
                    last
                }
            };
            assert_eq!(motion.sample(end, true), [0.; 2]);
            motion.add(0., 5., true, end);
            let [x, y] = motion.sample(end, true);
            assert_eq!(x, 0.);
            assert!(y > 0.);
        }
    }

    #[test]
    fn motion_is_finite_bounded_and_expires_without_repeating() {
        let mut m = Motion::default();
        let now = Instant::now();
        m.add(f32::NAN, 1., true, now);
        m.add(0.06, -0.11, true, now);
        assert_eq!(m.sample(now, true), [0.; 2]);
        m.add(1., -3., true, now);
        m.add(1., -1., true, now);
        let [x, y] = m.sample(now + Duration::from_millis(16), true);
        assert!(x > 0. && x < 1. && y < -x && y >= -1.);
        assert_eq!(m.sample(now + Duration::from_millis(32), true), [0.; 2]);
        m.add(4000., -4000., true, now);
        assert_eq!(m.sample(now + Duration::from_millis(48), true), [1., -1.]);
        assert_eq!(m.sample(now + MAX_AGE, true), [0.; 2]);
    }

    #[test]
    fn disconnect_and_camera_change_discard_pending_look() {
        let bridge = Bridge::new(crate::server::Config::test_config());
        let latest = crate::LatestRgba::with_route(bridge.capture_route());
        let c = &bridge.camera;
        assert_eq!(c.look(&bridge, 1., 1.), Err("camera_input_unavailable"));
        c.bind(1);
        bridge.set_camera_mode(true, &latest);
        let viewer = bridge.latest.subscribe();
        c.look(&bridge, 10., 0.).unwrap();
        drop(viewer);
        let sample = || {
            c.motion
                .lock()
                .unwrap()
                .sample(Instant::now(), bridge.has_viewer())
        };
        assert_eq!(sample(), [0.; 2]);
        let _viewer = bridge.latest.subscribe();
        c.look(&bridge, 10., 0.).unwrap();
        bridge.set_camera_mode(false, &latest);
        bridge.set_camera_mode(true, &latest);
        assert_eq!(sample(), [0.; 2]);
        c.look(&bridge, 10., 0.).unwrap();
        assert!(sample()[0] > 0.);
    }
    #[test]
    fn compose_frame_scales_top_half_and_fills_dark_panel() {
        let mut out = vec![0xAAu8; OUT_W * OUT_H * 4];
        // Empty input fills the entire frame with the dark panel color.
        compose_frame(&[], 0, &mut out);
        assert_eq!(&out[0..4], &[10, 10, 14, 255]);
        assert_eq!(&out[OUT_W * OUT_H * 4 - 4..], &[10, 10, 14, 255]);

        // Solid color preserves exact RGB with opaque alpha.
        let solid = [200u8, 120, 40, 128].repeat(128 * 128);
        compose_frame(&solid, 128, &mut out);
        assert_eq!(&out[0..4], &[200, 120, 40, 255]);
        assert_eq!(&out[(SIDE - 1) * OUT_W * 4..][..4], &[200, 120, 40, 255]);
        assert_eq!(&out[SIDE * OUT_W * 4..][..4], &[10, 10, 14, 255]);
        assert_eq!(&out[OUT_W * OUT_H * 4 - 4..], &[10, 10, 14, 255]);

        // 2x2 horizontal/vertical gradient interpolates smoothly to midpoint near center.
        let grad = [
            0u8, 0, 0, 255, 255, 0, 0, 255, 0, 255, 0, 255, 255, 255, 0, 255,
        ];
        compose_frame(&grad, 2, &mut out);
        let mid = &out[(256 * OUT_W + 256) * 4..][..4];
        assert!(mid[0].abs_diff(128) <= 2, "mid r={}", mid[0]);
        assert!(mid[1].abs_diff(128) <= 2, "mid g={}", mid[1]);
        assert_eq!(mid[2], 0);
        assert_eq!(mid[3], 255);
    }
}
