//! Optional system TurboJPEG. The compressor and its buffer live on the encoder thread.
use super::{HEIGHT, RGBA_BYTES, WIDTH};
use libloading::Library;
use std::ffi::{c_int, c_ulong, c_void};
use std::ptr::NonNull;

type Handle = *mut c_void;
type Destroy = unsafe extern "C" fn(Handle) -> c_int;
// tj3Set is optional on the same versioned library. Only request entropy
// optimization on camera pictures. Subsampling and quantization stay fixed.
type Set = unsafe extern "C" fn(Handle, c_int, c_int) -> c_int;
const TJPARAM_OPTIMIZE: c_int = 11;
type Compress = unsafe extern "C" fn(
    Handle,
    *const u8,
    c_int,
    c_int,
    c_int,
    c_int,
    *mut *mut u8,
    *mut c_ulong,
    c_int,
    c_int,
    c_int,
) -> c_int;
const RGBA: c_int = 7;
const SUBSAMP_444: c_int = 0;
const SUBSAMP_420: c_int = 2;
const NO_REALLOC: c_int = 1024;
const FASTDCT: c_int = 2048;

pub(super) struct Turbo {
    _library: Library,
    handle: NonNull<c_void>,
    compress: Compress,
    set: Option<Set>,
    optimized: bool,
    destroy: Destroy,
    buffer: Vec<u8>,
}

impl Turbo {
    pub fn new() -> Option<Self> {
        // SAFETY: use the versioned system ABI and keep the library alive until
        // after destroying the compressor. Function signatures follow turbojpeg.h.
        unsafe {
            let lib = Library::new("libturbojpeg.so.0").ok()?;
            let init = *lib
                .get::<unsafe extern "C" fn() -> Handle>(b"tjInitCompress")
                .ok()?;
            let size = *lib
                .get::<unsafe extern "C" fn(c_int, c_int, c_int) -> c_ulong>(b"tjBufSize")
                .ok()?;
            let destroy = *lib.get::<Destroy>(b"tjDestroy").ok()?;
            let compress = *lib.get::<Compress>(b"tjCompress2").ok()?;
            let bytes = size(WIDTH as _, HEIGHT as _, SUBSAMP_444) as usize;
            if bytes == 0 || bytes > RGBA_BYTES * 4 {
                return None;
            }
            Some(Self {
                handle: NonNull::new(init())?,
                compress,
                set: lib.get::<Set>(b"tj3Set").ok().map(|f| *f),
                optimized: false,
                _library: lib,
                destroy,
                buffer: vec![0; bytes],
            })
        }
    }

    pub fn encode(&mut self, rgba: &[u8], quality: u8, camera: bool) -> Option<&[u8]> {
        if rgba.len() != RGBA_BYTES {
            return None;
        }
        if camera != self.optimized
            && let Some(set) = self.set
        {
            // SAFETY: the same library owns this compressor for its lifetime.
            let rc = unsafe { set(self.handle.as_ptr(), TJPARAM_OPTIMIZE, camera.into()) };
            if rc == 0 {
                self.optimized = camera;
            } else if self.optimized {
                // Fall back to the portable encoder if the setting cannot be reset.
                return None;
            } else {
                self.set = None;
            }
        }
        let mut dest = self.buffer.as_mut_ptr();
        let mut bytes = self.buffer.len() as c_ulong;
        // SAFETY: tightly packed width*height*4 input, worst-case output storage
        // from tjBufSize, NO_REALLOC prevents the C library owning the Vec.
        let rc = unsafe {
            (self.compress)(
                self.handle.as_ptr(),
                rgba.as_ptr(),
                WIDTH as _,
                0,
                HEIGHT as _,
                RGBA,
                &mut dest,
                &mut bytes,
                SUBSAMP_420,
                quality.into(),
                NO_REALLOC | FASTDCT,
            )
        };
        if rc != 0 || dest != self.buffer.as_mut_ptr() {
            return None;
        }
        self.buffer.get(..bytes as usize)
    }
}

impl Drop for Turbo {
    fn drop(&mut self) {
        // SAFETY: this instance uniquely owns the initialized handle.
        unsafe {
            (self.destroy)(self.handle.as_ptr());
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn direct_rgba_keeps_dimensions_and_channels() {
        let Some(mut encoder) = Turbo::new() else {
            return;
        };
        let pixels = [220, 96, 16, 0].repeat(RGBA_BYTES / 4);
        assert!(encoder.encode(&pixels[1..], 80, true).is_none());
        let image = image::load_from_memory(encoder.encode(&pixels, 80, false).unwrap())
            .unwrap()
            .to_rgb8();
        assert_eq!(image.dimensions(), (WIDTH, HEIGHT));
        for (&value, want) in image.get_pixel(128, 512).0.iter().zip([220, 96, 16]) {
            assert!(value.abs_diff(want) <= 3);
        }
    }

    #[test]
    fn camera_preserves_pixels_and_restores_phone_tables() {
        let Some(mut encoder) = Turbo::new() else {
            return;
        };
        let mut pixels = [10, 10, 14, 255].repeat(RGBA_BYTES / 4);
        for (i, px) in pixels[..RGBA_BYTES / 2]
            .as_chunks_mut::<4>()
            .0
            .iter_mut()
            .enumerate()
        {
            px[0] = (i / 16) as u8;
            px[1] = (i / 512) as u8;
        }
        let plain = encoder.encode(&pixels, 62, false).unwrap().to_vec();
        let camera = encoder.encode(&pixels, 62, true).unwrap().to_vec();
        if encoder.optimized {
            assert!(camera.len() < plain.len());
        }
        let decode = |bytes: &[u8]| image::load_from_memory(bytes).unwrap().to_rgb8();
        assert_eq!(decode(&plain), decode(&camera));
        assert_eq!(encoder.encode(&pixels, 62, false).unwrap(), plain);
        encoder.set = None;
        assert_eq!(encoder.encode(&pixels, 62, true).unwrap(), plain);
    }

    #[test]
    #[ignore = "set IFRUIT_FRAME to a 512x1024 frame for local timing"]
    fn compare_encoders() {
        let rgba = image::open(std::env::var("IFRUIT_FRAME").unwrap())
            .unwrap()
            .to_rgba8();
        let mut encoder = super::super::FrameEncoder::new();
        assert!(encoder.turbo.is_some());
        for name in ["TurboJPEG", "image"] {
            let start = std::time::Instant::now();
            for _ in 0..100 {
                std::hint::black_box(encoder.compress(&rgba, 80, false).unwrap());
            }
            eprintln!("{name} per frame {:?}", start.elapsed() / 100);
            encoder.turbo = None;
        }
    }
}
