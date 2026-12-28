package com.gta6.ifruit;

import android.os.SystemClock;
import android.view.HapticFeedbackConstants;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import android.widget.TextView;
import java.util.concurrent.Executor;
import java.util.function.Consumer;

/** Foreground-only alerts and scoped prompts. No video session or gameplay keys. */
final class StandbyNotices implements WsClient.Listener {
    private final DriveDashboard dashboard;
    private final View card, date, brand, spacer, column;
    private final TextView name, body, clock;
    private final ImageView icon;
    private final PhoneAudio audio;
    private final PromptControls prompts;
    private final Runnable expire = this::clear;
    private WsClient socket;
    private boolean haptics, waking, preview, previewIsCall;
    private final NoticeState state;
    private final PhonePrompt.ReturnToVideo returnToVideo = new PhonePrompt.ReturnToVideo();
    private final PhoneSession.Follow follow = new PhoneSession.Follow();
    private boolean followEnabled;
    private PhoneSession.Origin returnOrigin;
    private final Consumer<PhoneSession.Origin> resumeVideo;

    StandbyNotices(View standby, PhoneAudio audio, Executor sender, NoticeState state,
                   Consumer<PhoneSession.Origin> resumeVideo) {
        this.resumeVideo = resumeVideo;
        this.state = state;
        this.audio = audio;
        prompts = new PromptControls(standby, this, sender, () -> {
            resize();
            showPreview();
        });
        dashboard = standby.findViewById(R.id.driveInfo);
        column = standby.findViewById(R.id.standbyColumn);
        spacer = standby.findViewById(R.id.standbySpacer);
        card = standby.findViewById(R.id.noticeCard);
        name = standby.findViewById(R.id.noticeName);
        body = standby.findViewById(R.id.noticeBody);
        icon = standby.findViewById(R.id.noticeIcon);
        date = standby.findViewById(R.id.standbyDate);
        clock = standby.findViewById(R.id.standbyClock);
        brand = standby.findViewById(R.id.standbyBrand);
        card.setOnClickListener(v -> {
            state.dismiss();
            clear();
        });
    }

    void dashboard(Handset.Drive reading) {
        if (dashboard.update(reading)) resize();
    }

    void resize() {
        android.content.res.Configuration config = card.getResources().getConfiguration();
        boolean driving = dashboard.present() && !prompts.visible();
        dashboard.setVisibility(driving ? View.VISIBLE : View.GONE);
        boolean compact = config.screenHeightDp < (driving ? 645 : 475) * Math.max(1, config.fontScale);
        boolean shortPrompt = compact && prompts.visible();
        date.setVisibility(compact ? View.GONE : View.VISIBLE);
        brand.setVisibility(compact ? View.GONE : View.VISIBLE);
        clock.setVisibility(shortPrompt || (driving && compact) ? View.GONE : View.VISIBLE);
        spacer.setVisibility(shortPrompt ? View.GONE : View.INVISIBLE);
        clock.setTextSize(compact ? 44 : 82);
        float density = card.getResources().getDisplayMetrics().density;
        int vertical = Math.round((shortPrompt ? 8 : 24) * density);
        int horizontal = Math.round((config.screenWidthDp < 350 ? 12 : 26) * density);
        column.setPadding(horizontal, vertical, horizontal, vertical);
        ViewGroup.LayoutParams params = card.getLayoutParams();
        params.width = config.screenWidthDp > 472 ? Math.round(420 * density)
                : ViewGroup.LayoutParams.MATCH_PARENT;
        card.setLayoutParams(params);
        prompts.resize(params.width);
    }

    void start(CompanionClient connection, boolean feedback, WsClient live, boolean followEnabled) {
        if (socket != null || connection.authHeader == null) return;
        this.followEnabled = followEnabled;
        follow.clear();
        haptics = feedback;
        waking = false;
        if (live != null && live.handoff(connection, this)) {
            socket = live;
            audio.listen(socket, true);
            return;
        }
        socket = new WsClient(connection.base, connection.token, connection.pin, this);
        audio.listen(socket, true);
        new Thread(socket, "ifruit-standby").start();
    }

    // Keep receiving alerts during the stow queue and initial status
    // request. The standby card must stay hidden during the transition.
    void waking(boolean alreadyOpen) {
        returnToVideo.clear();
        waking = true;
        // Unlike tapping the wallpaper, an automatic video return shouldn't
        // dismiss a text that arrived while the call was connected.
        if (alreadyOpen) state.handoff();
        else state.waking();
        clear();
        prompts.clear();
    }

    boolean owns(WsClient owner) { return socket == owner; }

    boolean hasCall() { return prompts.hasCall(); }

    void yieldedVideo(PhoneSession.Origin previous) {
        returnOrigin = previous == PhoneSession.Origin.GAME ? previous : PhoneSession.Origin.CALL_RETURN;
        returnToVideo.start(SystemClock.elapsedRealtime());
    }

    void interruptPromptTap() {
        returnToVideo.clear();
        prompts.interrupt();
    }

    WsClient take(CompanionClient connection, WsClient.Listener target) {
        WsClient live = socket;
        if (live == null) return null;
        if (!live.handoff(connection, target)) {
            stop();
            return null;
        }
        socket = null;
        return live;
    }

    void stop() { stop(false); }

    void stop(boolean toStandby) {
        returnToVideo.clear();
        prompts.clear();
        audio.stop(socket);
        if (socket != null) socket.stop();
        socket = null;
        if (toStandby) state.handoff();
        else state.dismiss();
        clear();
    }

    @Override public void onSound(WsClient owner, PhoneSound sound) {
        audio.receive(owner, sound);
    }

    private void clear() {
        preview = false;
        card.removeCallbacks(expire);
        card.setVisibility(View.GONE);
        name.setText("");
        body.setText("");
    }

    private void showPreview() {
        boolean current = preview && state.remaining(SystemClock.elapsedRealtime()) > 0;
        if (!current || (prompts.visible() && (!prompts.hasCall() || previewIsCall))) {
            card.setVisibility(View.GONE);
        } else if (prompts.hasCall()) {
            // Wait for StandbyCards to measure the space below the call.
            card.setVisibility(View.INVISIBLE);
            card.requestLayout();
        } else {
            card.setVisibility(View.VISIBLE);
        }
    }

    @Override public void onState(WsClient owner, boolean open) {
        if (!open) card.post(() -> {
            if (owner != socket) return;
            returnToVideo.clear();
            audio.silence();
            follow.clear();
            state.disconnected();
            clear();
            prompts.clear();
        });
    }

    @Override public void onStatus(WsClient owner, CompanionClient.Status status) {
        card.post(() -> status(owner, status));
    }

    // UI thread, including the closing snapshot and queued live pushes.
    void status(WsClient owner, CompanionClient.Status status) {
        if (owner != socket || waking || !owner.currentStatus(status)) return;
        long now = SystemClock.elapsedRealtime();
        NoticeState.Change change = state.update(status, now);
        if (change == NoticeState.Change.IGNORE) return;
        prompts.update(owner, status.phonePrompt, now);
        render(status, now, change, haptics);
        boolean afterCall = returnToVideo.update(status, now);
        boolean available = !prompts.visible() && card.hasWindowFocus();
        boolean opened = followEnabled && follow.update(status, now, available);
        if (afterCall && available) resumeVideo.accept(returnOrigin);
        else if (opened) resumeVideo.accept(PhoneSession.Origin.GAME);
    }

    // A mod can send a text before the game first draws the phone. Borrow
    // only the preview view. The opening session still owns the connection.
    void waiting(CompanionClient.Status status, boolean feedback) {
        if (socket != null) return;
        if (status == null || !status.waitingMessage()) {
            if (preview) clear();
            return;
        }
        long now = SystemClock.elapsedRealtime();
        NoticeState.Change change = state.update(status, now);
        if (!state.visible(status, now)) {
            if (preview) clear();
            return;
        }
        render(status, now, change, feedback);
    }

    private void render(CompanionClient.Status status, long now, NoticeState.Change change,
                        boolean feedback) {
        if (change == NoticeState.Change.HIDE) {
            if (preview) clear();
            return;
        }
        if (!preview || change != NoticeState.Change.KEEP) {
            CompanionClient.Notice notice = status.notice;
            name.setText(notice.name);
            body.setText(notice.body);
            icon.setImageResource(notice.call ? R.drawable.notice_call : R.drawable.notice_message);
            previewIsCall = notice.call;
            preview = true;
            showPreview();
            if (change == NoticeState.Change.SHOW && feedback && notice.vibrate && card.isShown())
                card.performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK);
        }
        card.removeCallbacks(expire);
        card.postDelayed(expire, state.remaining(now));
    }
}
