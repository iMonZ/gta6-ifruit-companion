package com.gta6.ifruit;

/** Only a fresh game-side rising edge on the same standby socket can resume video. */
public final class FollowGameTest {
    private static CompanionClient.Status page(boolean visible) {
        CompanionClient.Status s = new CompanionClient.Status();
        s.ws = s.batchInput = s.headerAuth = s.gameHooked = s.followCapable = true;
        s.viewer = false;
        s.phoneVisible = visible;
        s.receivedAt = 1000;
        return s;
    }

    public static void main(String[] args) {
        PhoneSession.Follow follow = new PhoneSession.Follow();
        if (follow.update(page(true), 1000, true)) throw new AssertionError("joined existing viewer");
        for (boolean pengvin : new boolean[]{true, false}) {
            CompanionClient.Status hidden = page(false), open = page(true);
            hidden.viewer = true; // The retiring live viewer has not drained yet.
            hidden.standbyNotices = open.standbyNotices = pengvin;
            if (follow.update(hidden, 1000, true) || !follow.update(open, 1020, true)
                    || follow.update(open, 1030, true))
                throw new AssertionError("expected exactly one passive return");
        }
        // No changes are pushed on a quiet phone while the system shade is up.
        // An opening under the shade must be discarded, but a hidden baseline
        // received there is still useful for the next focused opening.
        follow.update(page(false), 1000, true);
        if (follow.update(page(true), 1010, false) || follow.update(page(true), 1020, true))
            throw new AssertionError("replayed while returning focus");
        if (follow.update(page(false), 1030, false) || !follow.update(page(true), 1040, true))
            throw new AssertionError("missed first focused opening");
        for (int i = 0; i < 11; i++) {
            follow.update(page(false), 1000, true);
            CompanionClient.Status open = page(true);
            switch (i) {
                case 0: open.gameHooked = false; break;
                case 1: open.stowing = true; break;
                case 2: open.viewer = true; break;
                case 3: open.promptPresent = true; break;
                case 4: open.callHandoff = true; break;
                case 5: open.receivedAt = 1001; break;
                case 6: open.receivedAt = 499; break;
                case 7: open.deliveryDelay = 501; break;
                case 8: open.followCapable = false; break;
                case 9: follow.clear(); break; // disconnect
                case 10: open.viewOnly = true; break;
                default: throw new AssertionError();
            }
            if (follow.update(open, 1000, true) || follow.update(page(true), 1001, true))
                throw new AssertionError("unsafe follow or delayed replay " + i);
        }
        PhoneSession passive = new PhoneSession(new CompanionClient("", "", "", false),
                PhoneSession.Origin.GAME);
        if (!passive.phoneWasOpen() || passive.needsWake(page(false), 1000))
            throw new AssertionError("a rapid game close must not issue Up");
        System.out.println("Standby follow checks passed");
    }
}
