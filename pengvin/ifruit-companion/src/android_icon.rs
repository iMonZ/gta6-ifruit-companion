// The same mint handset and lens as the companion icon. Render once at
// registration; both hosts copy the icon into the player's phone layout.
pub(crate) const SIDE: u32 = 128;
pub(crate) fn icon() -> Vec<u8> {
    let mut rgba = Vec::with_capacity((SIDE * SIDE * 4) as usize);
    for j in 0..SIDE {
        for i in 0..SIDE {
            let x = (i as f32 - 63.5).abs();
            let y = j as f32 - 63.5;
            let rounded =
                |w: f32, h: f32, r: f32| (x - w + r).max(0.).hypot((y.abs() - h + r).max(0.)) <= r;
            let lens = x.hypot(y + 4.);
            let green = [109, 249, 150, 255];
            let pixel = if !rounded(64., 64., 29.) {
                [0; 4]
            } else if rounded(28., 47., 10.) {
                if lens <= 5.
                    || (11.0..=17.0).contains(&lens)
                    || (x - 7.).max(0.).hypot(y - 36.) <= 2.8
                {
                    green
                } else {
                    [9, 29, 31, 255]
                }
            } else if rounded(34., 53., 15.) {
                green
            } else {
                [12, (94 - j / 2) as u8, (81 - j / 3) as u8, 255]
            };
            rgba.extend(pixel);
        }
    }
    rgba
}
