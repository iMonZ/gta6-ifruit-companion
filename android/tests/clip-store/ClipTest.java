package com.gta6.ifruit.cliptest;

import android.app.Application;
import android.app.Instrumentation;
import android.content.*;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import android.provider.MediaStore;
import android.util.Log;
import java.io.FileNotFoundException;
import java.util.concurrent.CountDownLatch;

/** Disposable emulator only. Intercept the public visibility transition, never the codec. */
public final class ClipTest extends Instrumentation {
    private static String mode;
    private static Uri external;

    @Override public Application newApplication(ClassLoader loader, String name, Context context)
            throws InstantiationException, IllegalAccessException, ClassNotFoundException {
        return super.newApplication(ClipTest.class.getClassLoader(), TestApp.class.getName(), context);
    }

    @Override public void onCreate(Bundle args) {
        mode = args.getString("mode");
        if ("external".equals(mode))
            external = ContentUris.withAppendedId(MediaStore.Video.Media.EXTERNAL_CONTENT_URI,
                    Long.parseLong(args.getString("external")));
        start();
    }

    @Override public void onStart() {
        Intent launch = new Intent(Intent.ACTION_MAIN)
                .setClassName(getTargetContext(), "com.gta6.ifruit.MainActivity")
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        startActivitySync(launch);
    }

    public static final class TestApp extends Application {
        @Override public ContentResolver getContentResolver() {
            ContentResolver real = super.getContentResolver();
            if (!"iFruit Camera".equals(Thread.currentThread().getName())) return real;
            return ContentResolver.wrap(new Movies(real));
        }
    }

    private static final class Movies extends ContentProvider {
        private final ContentResolver real;
        Movies(ContentResolver real) { this.real = real; }
        @Override public boolean onCreate() { return true; }
        @Override public String getType(Uri uri) { return real.getType(uri); }
        @Override public Cursor query(Uri uri, String[] columns, String where, String[] args, String order) {
            return real.query(uri, columns, where, args, order);
        }
        @Override public Uri insert(Uri uri, ContentValues values) { return real.insert(uri, values); }
        @Override public int delete(Uri uri, String where, String[] args) { return real.delete(uri, where, args); }
        @Override public ParcelFileDescriptor openFile(Uri uri, String flags) throws FileNotFoundException {
            if (external != null && "rwt".equals(flags)) {
                Uri other = external;
                external = null;
                // Never hand an unrelated descriptor to the muxer, even if access is granted.
                try (ParcelFileDescriptor unused = real.openFileDescriptor(other, "rw")) {
                    throw new AssertionError("Granted access to the shell video");
                } catch (SecurityException denied) {
                    Log.i("ClipTest", "Android refused test video: " + denied.getClass().getName());
                    throw denied;
                } catch (java.io.IOException unexpected) {
                    throw new AssertionError(unexpected);
                }
            }
            return real.openFileDescriptor(uri, flags);
        }
        @Override public int update(Uri uri, ContentValues values, String where, String[] args) {
            if (!Integer.valueOf(0).equals(values.getAsInteger(MediaStore.MediaColumns.IS_PENDING)))
                throw new AssertionError("Unexpected media update");
            if ("denied".equals(mode)) throw new SecurityException("Test denied publication");
            if ("before".equals(mode)) hold("before");
            int count = real.update(uri, values, where, args);
            if (count == 1 && ("after".equals(mode) || "rename".equals(mode))) hold(mode);
            return count;
        }
        private void hold(String phase) {
            Log.i("ClipTest", "Holding " + phase + " publication");
            try {
                // The test controller force-stops the target process here.
                new CountDownLatch(1).await(45, java.util.concurrent.TimeUnit.SECONDS);
            } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
            throw new IllegalStateException("Test controller did not stop the app");
        }
    }
}
