package com.gta6.ifruit;

import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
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

/** Records the game's square viewfinder only. Compressed samples bypass the UI queue.
 * The encoder never holds a lease on a stream bitmap or blocks presentation on disk I/O. */
final class CameraClip {
    enum Outcome {
        SAVED("Saved in Movies/iFruit"),
        PARTIAL("Low storage · clip saved in Movies/iFruit"),
        NO_SPACE("Storage low · no new clip was saved"),
        TOO_SHORT("Clip too short · record for at least a second"),
        DENIED("Android blocked saving to Movies"),
        FAILED("Couldn’t save clip · check available storage or video encoder");

        final String message;
        Outcome(String message) { this.message = message; }
    }

    interface Result { void finished(Uri clip, Outcome outcome, String details); }
    private final Runnable started;
    final long route;
    private final Context app;
    private final Result result;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ClipQueue queue;
    private final Bitmap pixels = Bitmap.createBitmap(SIDE, SIDE, Bitmap.Config.ARGB_8888);
    private final Canvas canvas = new Canvas(pixels);
    private static final android.graphics.Rect CROP = new android.graphics.Rect(0, 0, SIDE, SIDE);
    private MjpegStream.Reader source;
    private int encoded;
    private long spanUs;

    CameraClip(Context context, long route, Runnable started, Result result) {
        this.route = route;
        this.app = context.getApplicationContext();
        this.result = result;
        this.started = started;
        queue = new ClipQueue(route);
    }

    void begin(Bitmap initial, MjpegStream.Reader reader) {
        // The first frame is the picture the user saw when pressing Record.
        canvas.drawBitmap(initial, CROP, CROP, null);
        source = reader;
        reader.attach(queue);
        new Thread(this::save, "iFruit Camera").start();
    }

    void stop() {
        source.detach(queue);
    }

    private static boolean space() {
        return ClipPolicy.enoughSpace(Environment.getExternalStorageDirectory().getUsableSpace());
    }

    private void save() {
        ContentResolver store = app.getContentResolver();
        Uri row = null, saved = null;
        Outcome outcome;
        String details = null;
        try {
            if (!space()) throw new LowStorage();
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
            details = verify(row);
            values.clear();
            values.put(MediaStore.Video.Media.IS_PENDING, 0);
            if (store.update(row, values, null, null) != 1) throw new IOException("Could not finish");
            saved = row;
            outcome = lowSpace ? Outcome.PARTIAL : Outcome.SAVED;
        } catch (LowStorage full) {
            outcome = Outcome.NO_SPACE;
        } catch (TooShort shortClip) {
            outcome = Outcome.TOO_SHORT;
        } catch (SecurityException denied) {
            outcome = Outcome.DENIED;
        } catch (Exception failure) {
            android.util.Log.w("iFruit", "Recording failed", failure);
            // A concurrent writer may have consumed the reserve between checks.
            try {
                outcome = space() ? Outcome.FAILED : Outcome.NO_SPACE;
            } catch (SecurityException denied) {
                outcome = Outcome.DENIED;
            }
        } finally {
            stop();
            if (row != null && saved == null) {
                try { store.delete(row, null, null); }
                catch (RuntimeException ignored) { /* remains pending for MediaStore expiry */ }
            }
            pixels.recycle();
        }
        Uri uri = saved;
        Outcome notice = outcome;
        String summary = details;
        main.post(() -> result.finished(uri, notice, summary));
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
                    long checkAt = 1_000_000;
                    boolean low = false;
                    BitmapFactory.Options opts = new BitmapFactory.Options();
                    opts.inPreferredConfig = Bitmap.Config.ARGB_8888;
                    opts.inMutable = true;
                    Bitmap decoded = null;
                    try {
                        surface.submit(pixels, 0);
                        output.drain(false);
                        main.post(started);
                        ClipQueue.Sample slot = new ClipQueue.Sample();
                        while ((slot = queue.take(slot)) != null) {
                            if (slot.ptsUs >= checkAt) {
                                if (!space()) { low = true; break; }
                                checkAt = slot.ptsUs + 1_000_000;
                            }
                            decoded = MjpegStream.decode(slot.bytes, slot.length, opts, decoded);
                            if (decoded == null || decoded.getWidth() != SIDE || decoded.getHeight() != SIDE * 2)
                                break;
                            canvas.drawBitmap(decoded, CROP, CROP, null);
                            surface.submit(pixels, slot.ptsUs * 1000);
                            output.drain(false);
                        }
                    } finally {
                        if (decoded != null) decoded.recycle();
                    }
                    codec.signalEndOfInputStream();
                    output.drain(true);
                    if (!ClipPolicy.playable(output.count, output.last - output.first, output.key)) {
                        if (low) throw new LowStorage();
                        throw new TooShort();
                    }
                    mux.stop();
                    encoded = output.count;
                    spanUs = output.last - output.first;
                    android.util.Log.i("iFruit", "Camera clip received=" + queue.received
                            + " timed=" + queue.timed + " sampled=" + queue.sampled
                            + " overflow=" + queue.overflow + " encoded=" + output.count
                            + " maxReadUs=" + queue.maxReadUs + " readsOver100ms=" + queue.slowReads
                            + " maxHandoffUs=" + queue.maxHandoffUs
                            + " handoffsOver100ms=" + queue.slowHandoffs);
                    return low;
                } finally { mux.release(); }
            }
        } finally { codec.release(); }
    }

    private static final class LowStorage extends IOException {}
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

    private String verify(Uri uri) throws IOException {
        MediaExtractor reader = new MediaExtractor();
        try {
            reader.setDataSource(app, uri, null);
            if (reader.getTrackCount() != 1) throw new IOException("Unexpected track count");
            MediaFormat format = reader.getTrackFormat(0);
            if (!"video/avc".equals(format.getString(MediaFormat.KEY_MIME))
                    || format.getInteger(MediaFormat.KEY_WIDTH) != SIDE
                    || format.getInteger(MediaFormat.KEY_HEIGHT) != SIDE)
                throw new IOException("Invalid viewfinder track");
            reader.selectTrack(0);
            ClipPolicy.Timeline saved = new ClipPolicy.Timeline();
            do {
                if (!saved.add(reader.getSampleTime(), reader.getSampleSize(),
                        (reader.getSampleFlags() & MediaExtractor.SAMPLE_FLAG_SYNC) != 0))
                    throw new IOException("Invalid video sample");
            } while (reader.advance());
            if (!saved.complete(encoded, spanUs)) throw new IOException("Incomplete recording");
            return saved.details();
        } finally { reader.release(); }
    }
}
