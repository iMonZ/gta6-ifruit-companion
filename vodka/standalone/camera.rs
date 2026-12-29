// SPDX-License-Identifier: GPL-3.0-or-later
//! Time-limited camera input merged into Vodka's normal gamepad reports.
#[path = "camera_motion.rs"]
mod camera_motion;

use camera_motion::Motion;
use std::sync::Mutex;
use std::time::{Duration, Instant};

use crate::server::{Bridge, Control, MAX_QUEUE_LEN, PendingControls};

pub const SHUTTER: u8 = 0xf0;

pub struct Controller {
    motion: Mutex<Motion>,
}

impl Controller {
    pub fn new() -> Self {
        Self { motion: Mutex::new(Motion::default()) }
    }

    pub fn look(&self, bridge: &Bridge, dx: f32, dy: f32) -> Result<(), &'static str> {
        bridge.camera_mouse_allowed()?;
        let mut motion = self.motion.lock().unwrap_or_else(|e| e.into_inner());
        motion.add(dx, -dy, Instant::now());
        Ok(())
    }

    pub(crate) fn sample(&self, now: Instant) -> [f32; 2] {
        self.motion.lock().unwrap_or_else(|e| e.into_inner()).sample(now)
    }

    pub(crate) fn clear(&self) {
        *self.motion.lock().unwrap_or_else(|e| e.into_inner()) = Motion::default();
    }

    pub fn click(&self, controls: &mut PendingControls) -> Result<(), &'static str> {
        self.button(controls, SHUTTER, 90)
    }

    pub fn wheel(&self, controls: &mut PendingControls, steps: i32) -> Result<(), &'static str> {
        self.button(controls, if steps > 0 { 0x26 } else { 0x28 }, 70)
    }

    fn button(&self, controls: &mut PendingControls, key: u8, ms: u64) -> Result<(), &'static str> {
        if controls.queue.len() >= MAX_QUEUE_LEN {
            return Err("busy");
        }
        controls.queue.push_back(Control::Button(key, Duration::from_millis(ms)));
        Ok(())
    }
}
