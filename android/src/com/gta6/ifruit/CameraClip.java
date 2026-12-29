package com.gta6.ifruit;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.media.MediaCodec;
import android.media.MediaCodecInfo;
import android.media.MediaFormat;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;

import java.io.BufferedOutputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.util.concurrent.Executor;
import java.util.concurrent.Executors;
import java.util.function.Consumer;
import java.nio.ByteBuffer;

import static com.gta6.ifruit.ClipPolicy.SIDE;

/** Records the game's square viewfinder only. Compressed samples bypass the UI queue.
 * The encoder never holds a lease on a stream bitmap or blocks presentation on disk I/O. */
final class CameraClip {
    enum Outcome {
        SAVED("Saved in Movies/iFruit"),
        COPIED("Saved both videos · compare them in Last clip"),
        ORIGINAL("Original saved · PC copy unavailable"),
        LIMIT("Original saved · PC copy limit reached"),
        SKIPPED("Original saved · PC copy skipped"),
        PARTIAL("Low storage · clip saved in Movies/iFruit"),
        NO_SPACE("Storage low · no new clip was saved"),
        TOO_SHORT("Clip too short · record for at least a second"),
        DENIED("Android blocked access to Movies"),
        BLOCKED_DRAFT("Android blocked access to Movies · draft kept · tap Recover to retry"),
        CHANGED("Recording changed · draft kept · tap Recover to save a new copy"),
        RECOVERED("Recovered clip saved in Movies/iFruit"),
        DISCARDED("Interrupted recording discarded"),
        RETRY("Couldn’t save clip · check storage and try Recover again"),
        UNREADABLE("Too little video to save · choose Recover to discard"),
        FAILED("Couldn’t save clip · check available storage or video encoder");

        final String message;
        Outcome(String message) { this.message = message; }
    }

    interface Result { void finished(Outcome outcome, boolean pending); }
    // A recreated Activity must wait for the previous one's recording to close.
    private static final Executor worker = Executors.newSingleThreadExecutor(
            task -> new Thread(task, "iFruit Camera"));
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
    private SourceCopy copy;
    private volatile boolean requested;
    private Runnable copying;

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
        worker.execute(this::save);
    }

    void requestCopy(CompanionClient client, String viewer, boolean extended, Runnable copying) {
        this.copying = copying;
        copy = new SourceCopy(client, route, viewer, extended);
    }

    int copyWindow() { return copy == null ? 0 : copy.windowSeconds(); }

    SourceCopy.Progress copyProgress() { return copy == null ? null : copy.progress; }

    void manualStop(long elapsedMs) {
        if (copy != null) copy.stopped(elapsedMs);
        requested = true;
        source.requestStop(queue);
    }

    void cancelCopy() {
        if (copy != null) copy.cancel();
    }

    void stop() {
        source.detach(queue);
    }

    static void checkDraft(Context context, Consumer<Boolean> callback) {
        Context app = context.getApplicationContext();
        worker.execute(() -> {
            boolean pending = new ClipStore(app).draft.isFile();
            new Handler(Looper.getMainLooper()).post(() -> callback.accept(pending));
        });
    }

    enum Recovery { SAVE, NEW_COPY, DISCARD }

    static void recover(Context context, Recovery action, Result result) {
        Context app = context.getApplicationContext();
        worker.execute(() -> {
            ClipStore store = new ClipStore(app);
            Outcome outcome;
            try {
                if (action == Recovery.DISCARD) {
                    store.discard();
                    outcome = Outcome.DISCARDED;
                } else if (!store.recoverable()) {
                    outcome = Outcome.UNREADABLE;
                } else {
                    if (action == Recovery.NEW_COPY) store.saveNewCopy();
                    else store.publish(0);
                    outcome = Outcome.RECOVERED;
                }
            } catch (ClipStore.DestinationChanged changed) {
                outcome = Outcome.CHANGED;
            } catch (Exception failure) {
                android.util.Log.w("iFruit", "Clip recovery failed", failure);
                outcome = action != Recovery.DISCARD && failure instanceof SecurityException
                        ? Outcome.DENIED : Outcome.RETRY;
            }
            report(store, result, outcome);
        });
    }

    private static void report(ClipStore store, Result result, Outcome outcome) {
        boolean pending = store.draft.isFile();
        Outcome reported = pending && outcome == Outcome.DENIED ? Outcome.BLOCKED_DRAFT : outcome;
        new Handler(Looper.getMainLooper()).post(() -> result.finished(reported, pending));
    }

    private void save() {
        ClipStore store = new ClipStore(app, copy != null);
        Outcome outcome;
        boolean created = false;
        try {
            if (!store.space()) throw new LowStorage();
            store.create(false);
            created = true;
            boolean lowSpace;
            try (BufferedOutputStream file = new BufferedOutputStream(new FileOutputStream(store.draft), 65536)) {
                lowSpace = encode(store, new ClipDraft.Writer(file), null);
            }
            stop();
            store.publish(encoded);
            outcome = lowSpace ? Outcome.PARTIAL : Outcome.SAVED;
            if (copy != null && requested && !lowSpace) {
                // A normal long recording has no second transfer. Avoid
                // offering Skip or announcing a download that cannot start.
                if (copy.pastLimit()) {
                    outcome = Outcome.LIMIT;
                } else {
                    main.post(copying);
                    outcome = saveCopy(store);
                }
            }
        } catch (LowStorage | TooShort stopped) {
            if (created && !store.draft.delete()) android.util.Log.w("iFruit", "Short draft retained");
            outcome = stopped instanceof LowStorage ? Outcome.NO_SPACE : Outcome.TOO_SHORT;
        } catch (Exception failure) {
            android.util.Log.w("iFruit", "Recording failed", failure);
            if (created && store.draft.length() == 0) store.draft.delete();
            outcome = failure instanceof SecurityException ? Outcome.DENIED
                    : store.draft.isFile() ? Outcome.RETRY : Outcome.FAILED;
        } finally {
            stop();
            if (copy != null) copy.close();
            pixels.recycle();
        }
        report(store, result, outcome);
    }

    // Only start the second draft after the original has been published and verified.
    private Outcome saveCopy(ClipStore store) {
        boolean created = false;
        String stage = "request";
        try {
            if (!store.space()) return Outcome.ORIGINAL;
            SourceCopy.Frames frames = copy.open(queue.firstSource, queue.lastSource, queue.anchor());
            stage = "draft";
            store.create(true);
            created = true;
            try (BufferedOutputStream file = new BufferedOutputStream(new FileOutputStream(store.draft), 65536)) {
                stage = "transfer";
                if (encode(store, new ClipDraft.Writer(file), frames)) throw new LowStorage();
            }
            if (copy.cancelled()) throw new IOException("Cancelled");
            stage = "publish";
            store.publish(encoded);
            android.util.Log.i("iFruit", "Camera copy recoveredUs=" + frames.recoveredUs());
            return Outcome.COPIED;
        } catch (Exception unavailable) {
            if (created) {
                try { store.discard(); } catch (IOException | RuntimeException ignored) {}
            }
            if (copy.cancelled()) return Outcome.SKIPPED;
            // Avoid logging endpoints, private storage paths or credentials.
            android.util.Log.w("iFruit", "PC copy failed stage=" + stage
                    + " reason=" + unavailable.getClass().getSimpleName());
            return Outcome.ORIGINAL;
        }
    }

    private boolean encode(ClipStore store, ClipDraft.Writer writer, SourceCopy.Frames frames) throws Exception {
        MediaFormat format = MediaFormat.createVideoFormat("video/avc", SIDE, SIDE);
        format.setInteger(MediaFormat.KEY_COLOR_FORMAT, MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface);
        format.setInteger(MediaFormat.KEY_BIT_RATE, 3_000_000);
        format.setInteger(MediaFormat.KEY_FRAME_RATE, ClipPolicy.FPS);
        format.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL, 1);
        format.setInteger(MediaFormat.KEY_MAX_B_FRAMES, 0);
        MediaCodec codec = MediaCodec.createEncoderByType("video/avc");
        try {
            codec.configure(format, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE);
            try (AvcSurface surface = new AvcSurface(codec.createInputSurface(), SIDE, SIDE)) {
                codec.start();
                Output output = new Output(codec, writer);
                long checkAt = 1_000_000;
                boolean low = false;
                BitmapFactory.Options opts = new BitmapFactory.Options();
                opts.inPreferredConfig = Bitmap.Config.ARGB_8888;
                opts.inMutable = true;
                Bitmap decoded = null;
                try {
                    if (frames == null) {
                        surface.submit(pixels, 0);
                        store.submitted(0, -1);
                        output.drain(false);
                        main.post(started);
                    }
                    ClipQueue.Sample slot = new ClipQueue.Sample();
                    while ((slot = frames == null ? queue.take(slot) : frames.next()) != null) {
                        if (frames != null && copy.cancelled()) throw new IOException("Cancelled");
                        if (slot.ptsUs >= checkAt) {
                            if (!store.space()) { low = true; break; }
                            checkAt = slot.ptsUs + 1_000_000;
                        }
                        decoded = MjpegStream.decode(slot.bytes, slot.length, opts, decoded);
                        if (decoded == null || decoded.getWidth() != SIDE || decoded.getHeight() != SIDE * 2) {
                            if (frames != null) throw new IOException("Invalid PC picture");
                            break;
                        }
                        canvas.drawBitmap(decoded, CROP, CROP, null);
                        surface.submit(pixels, slot.ptsUs * 1000);
                        store.submitted(slot.ptsUs, slot.sourceUs);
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
                encoded = output.count;
                if (frames == null) android.util.Log.i("iFruit", "Camera clip received=" + queue.received
                        + " timed=" + queue.timed + " sampled=" + queue.sampled
                        + " overflow=" + queue.overflow + " encoded=" + output.count
                        + " maxReadUs=" + queue.maxReadUs + " readsOver100ms=" + queue.slowReads
                        + " maxHandoffUs=" + queue.maxHandoffUs
                        + " handoffsOver100ms=" + queue.slowHandoffs
                        + " wallUs=" + queue.wallUs + " spanUs=" + (output.last - output.first)
                        + " firstReadUs=" + queue.firstReadUs + " firstMappedUs=" + queue.firstMappedUs
                        + " stopSpanUs=" + queue.stopSpanUs + " tailFrames=" + queue.tailFrames
                        + " beforeStart=" + queue.beforeStart + " correctedUs=" + queue.correctedUs);
                return low;
            }
        } finally { codec.release(); }
    }

    private static final class LowStorage extends IOException {}
    private static final class TooShort extends IOException {}

    private static final class Output {
        final MediaCodec codec;
        final ClipDraft.Writer writer;
        final MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
        int count;
        long first, last = -1;
        boolean key;

        Output(MediaCodec codec, ClipDraft.Writer writer) { this.codec = codec; this.writer = writer; }

        void drain(boolean finish) throws IOException {
            long limit = SystemClock.elapsedRealtime() + 4000;
            while (SystemClock.elapsedRealtime() < limit) {
                int i = codec.dequeueOutputBuffer(info, finish ? 20_000 : 0);
                if (i == MediaCodec.INFO_TRY_AGAIN_LATER) {
                    if (!finish) return;
                } else if (i == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                    MediaFormat format = codec.getOutputFormat();
                    writer.format(format.getByteBuffer("csd-0"), format.getByteBuffer("csd-1"));
                } else if (i >= 0) {
                    try {
                        if (info.size > 0 && (info.flags & MediaCodec.BUFFER_FLAG_CODEC_CONFIG) == 0) {
                            ByteBuffer data = codec.getOutputBuffer(i);
                            if (data == null || info.presentationTimeUs <= last)
                                throw new IOException("Invalid AVC sample");
                            if (count++ == 0) {
                                first = info.presentationTimeUs;
                                key = (info.flags & MediaCodec.BUFFER_FLAG_KEY_FRAME) != 0;
                            }
                            last = info.presentationTimeUs;
                            info.presentationTimeUs -= first;
                            writer.sample(data, info.offset, info.size, info.presentationTimeUs,
                                    (info.flags & MediaCodec.BUFFER_FLAG_KEY_FRAME) != 0);
                        }
                        if ((info.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0) return;
                    } finally { codec.releaseOutputBuffer(i, false); }
                }
            }
            throw new IOException("Video encoder timeout");
        }
    }
}
