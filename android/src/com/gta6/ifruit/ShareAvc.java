package com.gta6.ifruit;

import android.graphics.Bitmap;
import android.media.Image;
import android.media.MediaCodec;
import android.media.MediaCodecInfo;
import android.media.MediaCodecList;
import android.media.MediaFormat;
import android.os.SystemClock;
import java.io.IOException;
import java.nio.ByteBuffer;

/** Hardware only. One ordered Annex B access unit per acknowledged upload. */
final class ShareAvc implements AutoCloseable {
    private static final int W = ShareFrames.WIDTH, H = ShareFrames.HEIGHT;
    private final MediaCodec codec;
    private final MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
    private final int[] pixels = new int[W * H];
    private final byte[] row = new byte[W];
    private byte[] headers;
    private int pending;
    private boolean first = true;

    ShareAvc() throws IOException {
        MediaFormat format = MediaFormat.createVideoFormat(MediaFormat.MIMETYPE_VIDEO_AVC, W, H);
        format.setInteger(MediaFormat.KEY_COLOR_FORMAT, MediaCodecInfo.CodecCapabilities.COLOR_FormatYUV420Flexible);
        format.setInteger(MediaFormat.KEY_BIT_RATE, 1_800_000);
        format.setInteger(MediaFormat.KEY_FRAME_RATE, 30);
        format.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL, 1);
        format.setInteger(MediaFormat.KEY_MAX_B_FRAMES, 0);
        format.setInteger(MediaFormat.KEY_PROFILE, MediaCodecInfo.CodecProfileLevel.AVCProfileBaseline);
        format.setInteger(MediaFormat.KEY_PRIORITY, 0);
        format.setInteger(MediaFormat.KEY_LATENCY, 0);
        String name = null;
        for (MediaCodecInfo candidate : new MediaCodecList(MediaCodecList.REGULAR_CODECS).getCodecInfos()) {
            if (!candidate.isEncoder() || !candidate.isHardwareAccelerated()) continue;
            try {
                if (candidate.getCapabilitiesForType(MediaFormat.MIMETYPE_VIDEO_AVC).isFormatSupported(format)) {
                    name = candidate.getName();
                    break;
                }
            } catch (IllegalArgumentException otherType) { /* Different MIME type. */ }
        }
        if (name == null) throw new IOException("Hardware AVC unavailable");
        codec = MediaCodec.createByCodecName(name);
        try {
            codec.configure(format, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE);
            codec.start();
        } catch (RuntimeException error) {
            close();
            throw error;
        }
    }

    byte[] encode(Bitmap source) {
        int index = codec.dequeueInputBuffer(10000);
        if (index < 0 || pending >= 3) throw new IllegalStateException("Encoder stalled");
        Image image = codec.getInputImage(index);
        if (image == null) throw new IllegalStateException("No encoder input");
        fill(image, source);
        codec.queueInputBuffer(index, 0, W * H * 3 / 2, SystemClock.elapsedRealtimeNanos() / 1000, 0);
        pending++;
        for (int i = 0; i < 5; i++) {
            int out = codec.dequeueOutputBuffer(info, 35000);
            if (out == MediaCodec.INFO_TRY_AGAIN_LATER) return null;
            if (out < 0) continue;
            try {
                ByteBuffer bytes = codec.getOutputBuffer(out);
                if (bytes == null || info.size <= 0 || info.size > 512 * 1024
                        || (info.flags & MediaCodec.BUFFER_FLAG_PARTIAL_FRAME) != 0)
                    throw new IllegalStateException("Incomplete AVC frame");
                bytes.position(info.offset).limit(info.offset + info.size);
                if ((info.flags & MediaCodec.BUFFER_FLAG_CODEC_CONFIG) != 0) {
                    headers = new byte[info.size];
                    bytes.get(headers);
                    continue;
                }
                boolean key = (info.flags & MediaCodec.BUFFER_FLAG_KEY_FRAME) != 0;
                if (first && (!key || headers == null)) throw new IllegalStateException("Missing AVC keyframe");
                int prefix = key && headers != null ? headers.length : 0;
                if (prefix + info.size > 512 * 1024) throw new IllegalStateException("Oversized AVC frame");
                byte[] data = new byte[prefix + info.size];
                if (prefix > 0) System.arraycopy(headers, 0, data, 0, prefix);
                bytes.get(data, prefix, info.size);
                if (first) android.util.Log.i("iFruitShare", "Hardware AVC " + codec.getName());
                first = false;
                pending--;
                return data;
            } finally {
                codec.releaseOutputBuffer(out, false);
            }
        }
        throw new IllegalStateException("No AVC output");
    }

    @Override public void close() {
        try { codec.release(); } catch (RuntimeException ignored) {}
    }

    private void fill(Image image, Bitmap source) {
        source.getPixels(pixels, 0, W, 0, 0, W, H);
        Image.Plane[] planes = image.getPlanes();
        ByteBuffer y = planes[0].getBuffer(), u = planes[1].getBuffer(), v = planes[2].getBuffer();
        if (planes[0].getPixelStride() != 1) throw new IllegalStateException("Luma layout");
        int yStride = planes[0].getRowStride(), uStride = planes[1].getRowStride();
        int vStride = planes[2].getRowStride();
        int uStep = planes[1].getPixelStride(), vStep = planes[2].getPixelStride();
        for (int j = 0; j < H; ++j) {
            for (int i = 0; i < W; ++i) {
                int rgb = pixels[j * W + i];
                int red = rgb >> 16 & 255, green = rgb >> 8 & 255, blue = rgb & 255;
                row[i] = (byte)(16 + ((66 * red + 129 * green + 25 * blue + 128) >> 8));
                if (((j | i) & 1) != 0) continue;
                u.put(j / 2 * uStride + i / 2 * uStep,
                        (byte)(128 + ((-38 * red - 74 * green + 112 * blue + 128) >> 8)));
                v.put(j / 2 * vStride + i / 2 * vStep,
                        (byte)(128 + ((112 * red - 94 * green - 18 * blue + 128) >> 8)));
            }
            y.position(j * yStride).put(row);
        }
    }
}
