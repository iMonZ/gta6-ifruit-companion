package com.gta6.ifruit.testgrid;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipDescription;
import android.content.ClipboardManager;
import android.os.Bundle;
import android.os.PersistableBundle;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

// Only compiled into the test-only grid for a disposable Android 16 AVD.
// ADB writes a single fixture value to app-private storage via run-as.
public final class PasteActivity extends Activity {
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        Path file = getFilesDir().toPath().resolve("paste");
        try {
            String value = new String(Files.readAllBytes(file), StandardCharsets.UTF_8);
            Files.delete(file);
            ClipData clip = ClipData.newPlainText("Pairing test", value);
            PersistableBundle flags = new PersistableBundle();
            flags.putBoolean(ClipDescription.EXTRA_IS_SENSITIVE, true);
            clip.getDescription().setExtras(flags);
            getSystemService(ClipboardManager.class).setPrimaryClip(clip);
        } catch (IOException e) {
            throw new IllegalStateException("No paste fixture", e);
        } finally {
            finish();
        }
    }
}
