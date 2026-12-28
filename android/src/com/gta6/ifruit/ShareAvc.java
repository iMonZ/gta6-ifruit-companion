package com.gta6.ifruit;

import android.graphics.Bitmap;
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
    private final ProjectionSurface projection;
    private AvcSurface input;
    private byte[] headers;
    private boolean first = true;
    private final ShareRate rate = new ShareRate();
    private boolean dynamic = true, slowWrite;
    private int applied = ShareRate.MAX;

    ShareAvc() throws IOException { this(null); }

    ShareAvc(ProjectionSurface projection) throws IOException {
        this.projection = projection;
        MediaFormat format = MediaFormat.createVideoFormat(MediaFormat.MIMETYPE_VIDEO_AVC, W, H);
        format.setInteger(MediaFormat.KEY_COLOR_FORMAT, MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface);
        format.setInteger(MediaFormat.KEY_BIT_RATE, ShareRate.MAX);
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
        codec = configure(name, format);
        try {
            if (projection != null) projection.attach(codec.createInputSurface());
            else input = new AvcSurface(codec.createInputSurface());
            codec.start();
        } catch (RuntimeException error) {
            close();
            throw error;
        }
    }

    private static MediaCodec configure(String name, MediaFormat format) throws IOException {
        // Limit the size of intra bursts on codecs with per-picture QP controls.
        // A device rejecting the hint gets a fresh codec with the original format.
        boolean hint = android.os.Build.VERSION.SDK_INT >= 31;
        if (hint) {
            format.setInteger(MediaFormat.KEY_VIDEO_QP_I_MIN, 35);
            format.setInteger(MediaFormat.KEY_BITRATE_MODE,
                    MediaCodecInfo.EncoderCapabilities.BITRATE_MODE_CBR);
        }
        for (;;) {
            MediaCodec candidate = MediaCodec.createByCodecName(name);
            try {
                candidate.configure(format, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE);
                return candidate;
            } catch (RuntimeException unsupported) {
                candidate.release();
                if (!hint) throw unsupported;
                format.removeKey(MediaFormat.KEY_VIDEO_QP_I_MIN);
                format.removeKey(MediaFormat.KEY_BITRATE_MODE);
                hint = false;
            }
        }
    }

    void noteWrite(long elapsed) { slowWrite = elapsed >= 75; }

    void adjust(boolean refresh, boolean behind) {
        rate.pressure(SystemClock.elapsedRealtime(), refresh, behind || slowWrite);
        if (dynamic && applied != rate.target()) {
            android.os.Bundle update = new android.os.Bundle();
            update.putInt(MediaCodec.PARAMETER_KEY_VIDEO_BITRATE, rate.target());
            try {
                codec.setParameters(update);
                applied = rate.target();
            } catch (IllegalStateException | IllegalArgumentException | UnsupportedOperationException e) {
                // Rate changes are optional. Still honor the decoder refresh.
                dynamic = false;
            }
        }
        if (!refresh) return;
        android.os.Bundle params = new android.os.Bundle();
        params.putInt(MediaCodec.PARAMETER_KEY_REQUEST_SYNC_FRAME, 0);
        codec.setParameters(params);
    }

    byte[] encode(Bitmap source) {
        long nanos = SystemClock.elapsedRealtimeNanos();
        if (projection != null) projection.submit(nanos);
        else input.submit(source, nanos);
        // Never enqueue a second picture just to retrieve the first. A slow
        // initial keyframe would otherwise leave every later upload one behind.
        long deadline = SystemClock.elapsedRealtime() + (first ? 250 : 120);
        for (int i = 0; i < 5; i++) {
            long remaining = deadline - SystemClock.elapsedRealtime();
            if (remaining <= 0) break;
            int out = codec.dequeueOutputBuffer(info, remaining * 1000);
            if (out == MediaCodec.INFO_TRY_AGAIN_LATER) break;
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
                rate.picture(SystemClock.elapsedRealtime(), key, data.length);
                if (first) android.util.Log.i("iFruitShare", "Hardware AVC " + codec.getName());
                first = false;
                return data;
            } finally {
                codec.releaseOutputBuffer(out, false);
            }
        }
        throw new IllegalStateException("No AVC output");
    }

    @Override public void close() {
        try {
            if (projection != null) projection.detach();
            if (input != null) input.close();
        } finally {
            try { codec.release(); } catch (RuntimeException ignored) {}
        }
    }
}
