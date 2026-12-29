// SPDX-License-Identifier: GPL-3.0-or-later
//! Viewfinder JPEGs have a flat lower panel. Generate entropy tables from
//! this frame without lowering its quality or altering the APP15 prefix.
pub(crate) fn encode(
    bytes: &mut Vec<u8>,
    rgba: &[u8],
    quality: u8,
    camera: bool,
) -> Result<(), jpeg_encoder::EncodingError> {
    let mut encoder = jpeg_encoder::Encoder::new(bytes, quality);
    encoder.set_sampling_factor(jpeg_encoder::SamplingFactor::F_2_2);
    encoder.set_optimized_huffman_tables(camera);
    encoder.encode(rgba, 512, 1024, jpeg_encoder::ColorType::Rgba)
}
