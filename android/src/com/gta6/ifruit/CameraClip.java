package com.gta6.ifruit;

import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.media.MediaCodec;
import android.media.MediaCodecInfo;
import android.media.MediaExtractor;
import android.media.MediaFormat;
import android.media.MediaMuxer;
import android.net.Uri;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.os.ParcelFileDescriptor;
import android.os.SystemClock;
import android.provider.MediaStore;

import java.io.IOException;
import java.nio.ByteBuffer;

import static com.gta6.ifruit.ClipPolicy.SIDE;

/** Records the game's square viewfinder only. Two reusable buffers bound producer memory.
 * The encoder never holds a lease on a stream bitmap or blocks presentation on disk I/O. */
final class CameraClip {
    interface Result { void finished(Uri clip, String message); }
    final long route;
    private final Context app;
    private final Result result;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final Bitmap[] pixels = new Bitmap[2];
    private final Canvas[] canvas = new Canvas[2];
    private int write;
    private long nextUs = -1, offered = -1;
    private boolean stopping;
    private final long start = SystemClock.elapsedRealtimeNanos();

    CameraClip(Context context, long route, Result result) {
        this.route = route;
        this.app = context.getApplicationContext();
        this.result = result;
        for (int i = 0; i < 2; i++) {
            pixels[i] = Bitmap.createBitmap(SIDE, SIDE, Bitmap.Config.ARGB_8888);
            canvas[i] = new Canvas(pixels[i]);
        }
    }

    void begin(Bitmap initial) {
        offer(initial);
        new Thread(this::save, "iFruit Camera").start();
    }

    synchronized void offer(Bitmap frame) {
        long us = (SystemClock.elapsedRealtimeNanos() - start) / 1000;
        if (stopping || (offered >= 0 && us - offered < 32_000)) return;
        // An explicit rectangle bypasses bitmap density scaling. No app controls or lower panel.
        canvas[write].drawBitmap(frame, CROP, CROP, null);
        nextUs = offered = us;
        notifyAll();
    }

    private static final android.graphics.Rect CROP = new android.graphics.Rect(0, 0, SIDE, SIDE);

    synchronized void stop() {
        stopping = true;
        notifyAll();
    }

    private static boolean space() {
        return ClipPolicy.enoughSpace(Environment.getExternalStorageDirectory().getUsableSpace());
    }

    private void save() {
        ContentResolver store = app.getContentResolver();
        Uri row = null, saved = null;
        String message;
        try {
            if (!space()) throw new IOException("Low storage");
            ContentValues values = new ContentValues();
            values.put(MediaStore.Video.Media.DISPLAY_NAME, "iFruit-" + System.currentTimeMillis() + ".mp4");
            values.put(MediaStore.Video.Media.MIME_TYPE, "video/mp4");
            values.put(MediaStore.Video.Media.RELATIVE_PATH, Environment.DIRECTORY_MOVIES + "/iFruit");
            values.put(MediaStore.Video.Media.IS_PENDING, 1);
            row = store.insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, values);
            if (row == null) throw new IOException("No media entry");
            boolean lowSpace;
            try (ParcelFileDescriptor file = store.openFileDescriptor(row, "rw")) {
                if (file == null) throw new IOException("No output file");
                lowSpace = encode(file);
            }
            verify(row);
            values.clear();
            values.put(MediaStore.Video.Media.IS_PENDING, 0);
            if (store.update(row, values, null, null) != 1) throw new IOException("Could not finish");
            saved = row;
            message = lowSpace ? "Low storage · clip saved in Movies/iFruit" : "Saved in Movies/iFruit";
        } catch (TooShort shortClip) {
            message = "Clip too short · record for at least a second";
        } catch (SecurityException denied) {
            message = "Android blocked saving to Movies";
        } catch (Exception failure) {
            android.util.Log.w("iFruit", "Recording failed", failure);
            message = "Couldn’t save clip · check available storage or video encoder";
        } finally {
            stop();
            if (row != null && saved == null) {
                try { store.delete(row, null, null); }
                catch (RuntimeException ignored) { /* remains pending for MediaStore expiry */ }
            }
            for (Bitmap b : pixels) b.recycle();
        }
        Uri uri = saved;
        String notice = message;
        main.post(() -> result.finished(uri, notice));
    }

    private boolean encode(ParcelFileDescriptor file) throws Exception {
        MediaFormat format = MediaFormat.createVideoFormat("video/avc", SIDE, SIDE);
        format.setInteger(MediaFormat.KEY_COLOR_FORMAT, MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface);
        format.setInteger(MediaFormat.KEY_BIT_RATE, 3_000_000);
        format.setInteger(MediaFormat.KEY_FRAME_RATE, 30);
        format.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL, 1);
        format.setInteger(MediaFormat.KEY_MAX_B_FRAMES, 0);
        MediaCodec codec = MediaCodec.createEncoderByType("video/avc");
        try {
            codec.configure(format, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE);
            try (AvcSurface surface = new AvcSurface(codec.createInputSurface(), SIDE, SIDE)) {
                codec.start();
                MediaMuxer mux = new MediaMuxer(file.getFileDescriptor(), MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
                try {
                    Output output = new Output(codec, mux);
                    long checkAt = 0;
                    boolean low = false;
                    while (true) {
                        int slot;
                        long pts;
                        synchronized (this) {
                            while (nextUs < 0 && !stopping) wait();
                            if (nextUs < 0) break;
                            slot = write;
                            write ^= 1;
                            pts = nextUs;
                            nextUs = -1;
                        }
                        if (pts >= checkAt) {
                            if (!space()) { low = true; break; }
                            checkAt = pts + 1_000_000;
                        }
                        surface.submit(pixels[slot], pts * 1000);
                        output.drain(false);
                    }
                    codec.signalEndOfInputStream();
                    output.drain(true);
                    if (!ClipPolicy.playable(output.count, output.last - output.first, output.key))
                        throw new TooShort();
                    mux.stop();
                    return low;
                } finally { mux.release(); }
            }
        } finally { codec.release(); }
    }

    private static final class TooShort extends IOException {}

    private static final class Output {
        final MediaCodec codec;
        final MediaMuxer mux;
        final MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
        int track = -1, count;
        long first, last = -1;
        boolean key;

        Output(MediaCodec codec, MediaMuxer mux) { this.codec = codec; this.mux = mux; }

        void drain(boolean finish) throws IOException {
            long limit = SystemClock.elapsedRealtime() + 4000;
            while (SystemClock.elapsedRealtime() < limit) {
                int i = codec.dequeueOutputBuffer(info, finish ? 20_000 : 0);
                if (i == MediaCodec.INFO_TRY_AGAIN_LATER) {
                    if (!finish) return;
                } else if (i == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                    track = mux.addTrack(codec.getOutputFormat());
                    mux.start();
                } else if (i >= 0) {
                    try {
                        if (info.size > 0 && (info.flags & MediaCodec.BUFFER_FLAG_CODEC_CONFIG) == 0) {
                            ByteBuffer data = codec.getOutputBuffer(i);
                            if (track < 0 || data == null || info.presentationTimeUs <= last)
                                throw new IOException("Invalid AVC sample");
                            if (count++ == 0) {
                                first = info.presentationTimeUs;
                                key = (info.flags & MediaCodec.BUFFER_FLAG_KEY_FRAME) != 0;
                            }
                            last = info.presentationTimeUs;
                            info.presentationTimeUs -= first;
                            mux.writeSampleData(track, data, info);
                        }
                        if ((info.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0) return;
                    } finally { codec.releaseOutputBuffer(i, false); }
                }
            }
            throw new IOException("Video encoder timeout");
        }
    }

    private void verify(Uri uri) throws IOException {
        MediaExtractor reader = new MediaExtractor();
        try {
            reader.setDataSource(app, uri, null);
            if (reader.getTrackCount() != 1 ||
                    !"video/avc".equals(reader.getTrackFormat(0).getString(MediaFormat.KEY_MIME)))
                throw new IOException("Missing video track");
            reader.selectTrack(0);
            if (reader.getSampleSize() <= 0 || (reader.getSampleFlags() & MediaExtractor.SAMPLE_FLAG_SYNC) == 0
                    || !reader.advance()) throw new IOException("Missing video samples");
        } finally { reader.release(); }
    }
}
