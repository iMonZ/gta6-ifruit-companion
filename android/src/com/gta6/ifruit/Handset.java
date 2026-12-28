package com.gta6.ifruit;

/** Pure handset policies. Gyro inputs are angular deltas in radians. */
final class Handset {
    private static final String[] ARROWS = {"↑", "↗", "→", "↘", "↓", "↙", "←", "↖"};
    static boolean showCall(String ticket, String current, long now, long expires, boolean acted) {
        return !acted && now < expires && !current.isEmpty() && current.equals(ticket);
    }

    static String direction(double degrees) {
        if (!Double.isFinite(degrees))
            return "";
        return ARROWS[(int) Math.round((degrees % 360) / 45) & 7];
    }

    // A waypoint points straight to a map pin. Never imply a road turn or ETA.
    static final class Drive {
        private static final String[] COMPASS = {"Ahead", "Ahead right", "Right", "Behind right",
                "Behind", "Behind left", "Left", "Ahead left"};
        final String speed, distance, direction, notice;
        final double bearing;
        final int lifetime;

        Drive(double metres, double angle, double mps, int remaining) {
            lifetime = Math.min(3500, Math.max(0, remaining));
            speed = mps >= 0 && mps <= 120 ? Long.toString(Math.round(mps * 3.6)) : "—";
            boolean pin = metres >= 0 && metres < 100000 && Double.isFinite(angle);
            boolean arrived = pin && metres < 35;
            bearing = pin && !arrived ? angle % 360 : Double.NaN;
            direction = !pin ? "Game map" : arrived ? "Within 35 m"
                    : COMPASS[(int) Math.round(bearing / 45) & 7];
            distance = !pin ? "Set a waypoint" : arrived ? "At waypoint" : metres < 1000
                    ? Math.round(metres) + " m"
                    : String.format(java.util.Locale.US, "%.1f km", metres / 1000);
            notice = !pin ? "Driving · Set a waypoint on the game map"
                    : arrived ? "Waypoint reached" : direction(bearing) + "  Waypoint · " + distance;
        }

        String description() {
            return (speed.equals("—") ? "Speed unavailable" : "Estimated " + speed + " kilometres per hour")
                    + ". " + (Double.isFinite(bearing) ? "Direct to waypoint, " + direction + ", " : "")
                    + distance;
        }
    }

    static boolean validIcon(String value) {
        return value != null && value.matches("[0-9a-f]{16}") && !value.equals("0000000000000000")
                && !value.equals("54632661c87478b8");
    }

    // atan2(y,x) becomes undefined when the lens points straight up or
    // down. Fade only yaw near that pole. Pitch and touch still work.
    static float yawWeight(float vertical) {
        float t = Math.max(0, Math.min(1, (.995f - Math.abs(vertical)) / .045f));
        return t * t * (3 - 2 * t);
    }

    static final class Gyro {
        private float pending;
        void reset() {
            pending = 0;
        }
        float step(float delta, float seconds) {
            if (!Float.isFinite(delta) || !(seconds > 0 && seconds < .2f)) {
                reset();
                return 0;
            }
            // Keep unspent rotation. Smooth hand tremor more heavily than a pan.
            float tau = Math.abs(delta / seconds) > .75f ? .021f : .073f;
            pending += delta;
            float out = pending * (float) -Math.expm1(-seconds / tau);
            pending -= out;
            return out;
        }
    }

    static final class Dedup {
        private final int[] ids = new int[32];
        private final long[] times = new long[32];
        private int index;
        boolean first(int id, long now) {
            if (id <= 0)
                return false;
            for (int i = 0; i < ids.length; i++)
                if (ids[i] == id) {
                    // Count silence since the last snapshot carrying this ID.
                    // A continuous stream must never bring back a dismissed text.
                    boolean quiet = now - times[i] > 10000;
                    times[i] = now;
                    return quiet;
                }
            times[index] = now;
            ids[index] = id;
            index = (index + 1) % ids.length;
            return true;
        }
    }
}
