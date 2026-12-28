package com.gta6.ifruit;

/** A video belongs to one displayed camera, including on unscoped Vodka input. */
final class ClipPolicy {
    static final int SIDE = 512;
    static final long RESERVE = 64L * 1024 * 1024;

    static boolean matches(PhoneSession client, long route, long stamp, int width, int height, long now) {
        CompanionClient.Status s = client == null ? null : client.status;
        return s != null && route > 0 && route <= 0xffff_ffffL && stamp == route && s.routeId == route
                && width == SIDE && height == SIDE * 2 && client.routePresented()
                && client.allowsCamera(s.inputRoute(), now, now, 0);
    }

    static boolean enoughSpace(long available) { return available > RESERVE; }

    static boolean playable(int frames, long lengthUs, boolean hasKey) {
        return hasKey && frames >= 2 && lengthUs >= 250_000;
    }
}
