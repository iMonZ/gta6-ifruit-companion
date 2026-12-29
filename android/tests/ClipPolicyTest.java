package com.gta6.ifruit;

public final class ClipPolicyTest {
    private static void check(boolean expected, boolean actual) {
        if (expected != actual) throw new AssertionError("Expected " + expected);
    }

    public static void main(String[] args) {
        for (boolean scoped : new boolean[]{true, false}) {
            PhoneSession client = new PhoneSession("", "", "");
            CompanionClient.Status s = new CompanionClient.Status();
            s.batchInput = s.camera = s.phoneVisible = true;
            s.frameRoutes = s.scopedInput = scoped;
            s.routeId = 0xffff_ffffL;
            client.updateStatus(s, 100);
            client.stageFrame(s.routeId, 110);
            if (scoped) check(false, ClipPolicy.matches(client, s.routeId, s.routeId, 512, 1024, 115));
            client.presented(s.routeId, 120);
            check(true, ClipPolicy.matches(client, s.routeId, s.routeId, 512, 1024, 125));
            check(false, ClipPolicy.matches(client, s.routeId, 0, 512, 1024, 126));
            check(false, ClipPolicy.matches(client, s.routeId, 1, 512, 1024, 126));
            check(false, ClipPolicy.matches(client, s.routeId, s.routeId, 512, 512, 126));
            check(false, ClipPolicy.matches(client, s.routeId, s.routeId, 512, 1024, 3000));
            // A finished capture can still download when a fresh gesture cannot be sent.
            check(true, ClipPolicy.sameCamera(s, s.routeId));
            s.viewOnly = true;
            check(false, ClipPolicy.matches(client, s.routeId, s.routeId, 512, 1024, 126));
            check(true, ClipPolicy.sameCamera(s, s.routeId));
            CompanionClient.Status readOnly = new CompanionClient.Status();
            readOnly.routeId = s.routeId;
            readOnly.camera = readOnly.phoneVisible = readOnly.viewOnly = true;
            readOnly.frameRoutes = readOnly.scopedInput = scoped;
            readOnly.normalizeControls();
            check(false, readOnly.camera);
            check(true, ClipPolicy.sameCamera(readOnly, s.routeId));
            check(false, ClipPolicy.sameCamera(readOnly, 1));
            s.viewOnly = false;
            s.stowing = true;
            check(false, ClipPolicy.sameCamera(s, s.routeId));
            s.stowing = false;
            s.phoneVisible = false;
            check(false, ClipPolicy.sameCamera(s, s.routeId));
            s.phoneVisible = true;
            check(false, ClipPolicy.sameCamera(s, 1));
            check(false, ClipPolicy.sameCamera(null, s.routeId));
            s.camera = false;
            check(false, ClipPolicy.sameCamera(s, s.routeId));
            check(false, ClipPolicy.matches(client, s.routeId, s.routeId, 512, 1024, 127));
            s.camera = true;
            s.routeId = 1;
            check(false, ClipPolicy.sameCamera(s, 0xffff_ffffL));
            check(false, ClipPolicy.matches(client, 0xffff_ffffL, 0xffff_ffffL, 512, 1024, 127));
            s.routeId = 0;
            check(false, ClipPolicy.sameCamera(s, 0));
            check(false, ClipPolicy.matches(client, 0, 0, 512, 1024, 127));
        }
        check(false, ClipPolicy.playable(100, 500_000, false));
        check(false, ClipPolicy.playable(1, 500_000, true));
        check(false, ClipPolicy.playable(2, 249_999, true));
        check(true, ClipPolicy.playable(2, 250_000, true));
        ClipPolicy.Timeline saved = new ClipPolicy.Timeline();
        check(false, saved.add(0, 0, true));
        check(false, saved.add(0, 32, false));
        check(false, saved.add(1, 32, true));
        check(true, saved.add(0, 32, true));
        check(true, saved.add(250_000, 7, false));
        check(false, saved.add(250_000, 32, true));
        check(false, saved.add(249_999, 32, false));
        check(false, saved.add(260_000, -1, false));
        check(false, saved.complete(3, 250_000));
        check(true, saved.complete(2, 250_000));
        check(true, saved.gapMs() == -1);
        check(true, saved.add(650_000, 8, false));
        check(false, saved.complete(2, 650_000));
        check(false, saved.complete(3, 670_000));
        check(true, saved.complete(3, 650_010));
        check(true, saved.details().contains("3 frames"));
        check(true, saved.details().contains("400 ms"));
        check(true, saved.details().contains("150 ms"));
        check(true, saved.gapMs() == 250);
        check(true, saved.add(1_050_000, 8, false));
        check(true, saved.gapMs() == 250); // First of two equal gaps.
        check(true, saved.add(1_500_900, 9, false));
        check(true, saved.add(2_040_000, 9, false));
        check(true, saved.gapMs() == 1500);
        ClipPolicy.Timeline opening = new ClipPolicy.Timeline();
        check(true, opening.add(0, 16, true));
        check(true, opening.add(250_001, 10, false));
        check(true, opening.gapMs() == 0);
        check(true, ClipPolicy.reviewStart(-1, 5000) == -1);
        check(true, ClipPolicy.reviewStart(0, 5000) == 0);
        check(true, ClipPolicy.reviewStart(800, 5000) == 0);
        check(true, ClipPolicy.reviewStart(2500, 5000) == 1500);
        check(true, ClipPolicy.reviewStart(5000, 5000) == -1);
        check(true, ClipPolicy.reviewStart(Long.MAX_VALUE, 5000) == -1);
        check(true, ClipPolicy.reviewStart(100, -1) == -1);
        check(false, ClipPolicy.enoughSpace(-1));
        check(false, ClipPolicy.enoughSpace(ClipPolicy.RESERVE));
        check(true, ClipPolicy.enoughSpace(ClipPolicy.RESERVE + 1));
        System.out.println("Camera clip policy tests passed");
    }
}
