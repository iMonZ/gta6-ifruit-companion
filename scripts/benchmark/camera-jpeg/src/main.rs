// SPDX-License-Identifier: GPL-3.0-or-later
//! Run the actual host encoders on identical 512-square RGBA input frames.
use std::io::{self, Read, Write};
use std::time::Instant;

#[path = "../../../../pengvin/ifruit-companion/src/jpeg.rs"]
mod pengvin;
#[path = "../../../../vodka/asi/src/stream_jpeg.rs"]
mod vodka;

const WIDTH: u32 = 512;
const HEIGHT: u32 = 1024;
const RGBA_BYTES: usize = WIDTH as usize * HEIGHT as usize * 4;

fn main() -> io::Result<()> {
    let mut args = std::env::args().skip(1);
    let host = args.next().expect("pg or vod");
    let q: u8 = args.next().expect("JPEG quality").parse().unwrap();
    assert!((35..=90).contains(&q) && args.next().is_none());
    let mut pixels = vec![0; RGBA_BYTES];
    let mut turbo = match host.as_str() {
        "pg" => {
            for px in pixels[RGBA_BYTES / 2..].as_chunks_mut::<4>().0 {
                *px = [10, 10, 14, 255];
            }
            Some(pengvin::Turbo::new().expect("Missing system TurboJPEG"))
        }
        "vod" => None,
        _ => panic!("Expected pg or vod"),
    };
    let mut input = io::stdin().lock();
    let mut output = io::BufWriter::new(io::stdout().lock());
    let mut index = 0;
    while input.read(&mut pixels[..1])? != 0 {
        input.read_exact(&mut pixels[1..RGBA_BYTES / 2])?;
        // Alternate the first encode to balance input cache effects.
        for optimized in [index % 2 != 0, index % 2 == 0] {
            let mut dst = Vec::new();
            let begin = Instant::now();
            let jpeg = if let Some(encoder) = &mut turbo {
                encoder.encode(&pixels, q, optimized).unwrap()
            } else {
                dst.reserve(64000);
                dst.resize(18, 0);
                vodka::encode(&mut dst, &pixels, q, optimized).unwrap();
                assert_eq!(&dst[..18], &[0; 18]);
                &dst[18..]
            };
            let nanos = begin.elapsed().as_nanos() as u64;
            output.write_all(&[u8::from(optimized)])?;
            output.write_all(&nanos.to_le_bytes())?;
            output.write_all(&(jpeg.len() as u32).to_le_bytes())?;
            output.write_all(jpeg)?;
        }
        index += 1;
    }
    output.flush()
}
