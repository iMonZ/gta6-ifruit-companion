package com.gta6.ifruit;

import android.app.Activity;
import android.app.AlertDialog;
import android.media.MediaPlayer;
import android.net.Uri;
import android.view.View;
import android.widget.Button;
import android.widget.SeekBar;
import android.widget.TextView;
import android.widget.Toast;
import android.widget.VideoView;

import java.util.Locale;

/** Playback for one saved version. Its presentation timestamps are local to this file. */
final class ClipPlayer implements SeekBar.OnSeekBarChangeListener {
    private final AlertDialog dialog;
    private final VideoView video;
    private final SeekBar seek;
    private final TextView clock;
    private final Button gap;
    private final long gapMs;
    private final String details;
    private Button play;
    private MediaPlayer media;
    private boolean dragging, resume, ended, opened;
    private AlertDialog info;

    ClipPlayer(Activity activity, String title, String details, long gapMs) {
        this.details = details;
        this.gapMs = gapMs;
        View body = activity.getLayoutInflater().inflate(R.layout.clip_player, null);
        video = body.findViewById(R.id.clipVideo);
        seek = body.findViewById(R.id.clipSeek);
        clock = body.findViewById(R.id.clipClock);
        gap = body.findViewById(R.id.clipGap);
        AlertDialog.Builder builder = new AlertDialog.Builder(activity).setTitle(title).setView(body);
        if (details != null) builder.setNeutralButton("Details", null);
        dialog = builder.setNegativeButton("Close", null).setPositiveButton("Pause", null).create();
        video.setOnErrorListener((v, what, extra) -> {
            dismiss();
            Toast.makeText(activity, title + " unavailable · check Movies/iFruit", Toast.LENGTH_LONG).show();
            return true;
        });
    }

    void dismiss() { dialog.dismiss(); }

    void show(String uri, long matchMs, Runnable closed) {
        dialog.setOnDismissListener(d -> {
            if (info != null) info.dismiss();
            video.removeCallbacks(tick);
            media = null;
            video.stopPlayback();
            closed.run();
        });
        dialog.show();
        play = dialog.getButton(AlertDialog.BUTTON_POSITIVE);
        play.setEnabled(false);
        play.setOnClickListener(v -> {
            if (ended) jump(0, true);
            else if (video.isPlaying()) pause();
            else start();
        });
        if (details != null) dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(v -> {
            if (video.isPlaying()) pause();
            info = new AlertDialog.Builder(dialog.getContext()).setTitle("Recording details")
                    .setMessage(details).setPositiveButton("Done", null).show();
        });
        video.getHolder().addCallback(new android.view.SurfaceHolder.Callback() {
            @Override public void surfaceCreated(android.view.SurfaceHolder holder) {}
            @Override public void surfaceChanged(android.view.SurfaceHolder holder, int format, int w, int h) {}
            @Override public void surfaceDestroyed(android.view.SurfaceHolder holder) {
                // VideoView releases its decoder here. A later seek must use the new one.
                video.removeCallbacks(tick);
                media = null;
                play.setEnabled(false);
                seek.setEnabled(false);
                gap.setEnabled(false);
                dragging = false;
            }
        });
        video.setOnPreparedListener(player -> {
            if (!dialog.isShowing()) return;
            media = player;
            play.setEnabled(true);
            int duration = player.getDuration();
            if (duration > 0) {
                seek.setMax(duration);
                seek.setKeyProgressIncrement(Math.min(5000, Math.max(100, duration / 20)));
                seek.setOnSeekBarChangeListener(this);
                seek.setEnabled(true);
                position(0);
                int from = ClipPolicy.reviewStart(gapMs, duration);
                if (from >= 0) {
                    String stamp = time((int) gapMs) + "." + (gapMs / 100 % 10);
                    gap.setText("Review gap at " + stamp);
                    gap.setContentDescription("Play from just before the longest frame gap at " + stamp);
                    gap.setVisibility(View.VISIBLE);
                    gap.setEnabled(true);
                    gap.setOnClickListener(v -> jump(from, true));
                }
            }
            int fromMatch = opened ? -1 : ClipPolicy.reviewStart(matchMs, duration);
            opened = true;
            if (fromMatch > 0) jump(fromMatch, true);
            else start();
        });
        video.setOnCompletionListener(v -> {
            ended = true;
            video.removeCallbacks(tick);
            video.seekTo(0);
            position(0);
            play.setText("Replay");
        });
        video.setVideoURI(Uri.parse(uri));
    }

    private static String time(int ms) {
        return String.format(Locale.US, "%d:%02d", ms / 60000, ms / 1000 % 60);
    }

    private void position(int ms) {
        seek.setProgress(ms);
        String value = time(ms) + " / " + time(seek.getMax());
        if (!value.contentEquals(clock.getText())) {
            clock.setText(value);
            if (android.os.Build.VERSION.SDK_INT >= 30) seek.setStateDescription(value);
        }
    }

    private final Runnable tick = new Runnable() {
        @Override public void run() {
            if (media == null || dragging || !dialog.isShowing()) return;
            position(video.getCurrentPosition());
            video.postDelayed(this, 250);
        }
    };

    private void start() {
        ended = false;
        video.start();
        play.setText("Pause");
        video.removeCallbacks(tick);
        video.postDelayed(tick, 250);
    }

    private void pause() {
        video.pause();
        video.removeCallbacks(tick);
        // The last tick can be 250 ms old. Refresh the clock and accessible
        // slider on Pause or Details, without overwriting a drag in progress.
        if (!dragging && media != null) position(video.getCurrentPosition());
        play.setText("Play");
    }

    private void jump(int ms, boolean run) {
        if (media == null) return;
        ended = false;
        // VideoView.seekTo can round to a sync frame on the far side of a gap.
        media.seekTo(ms, MediaPlayer.SEEK_CLOSEST);
        position(ms);
        if (run) start();
        else play.setText("Play");
    }

    @Override public void onStartTrackingTouch(SeekBar bar) {
        dragging = true;
        resume = video.isPlaying();
        if (resume) pause();
    }

    @Override public void onProgressChanged(SeekBar bar, int ms, boolean user) {
        if (!user) return;
        if (dragging) position(ms);
        else jump(ms, video.isPlaying()); // Keyboard or accessibility action.
    }

    @Override public void onStopTrackingTouch(SeekBar bar) {
        dragging = false;
        jump(bar.getProgress(), resume);
    }
}
