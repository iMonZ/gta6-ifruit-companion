package com.gta6.ifruit;

import java.io.BufferedReader;
import java.io.InputStreamReader;

/** Feed a recorded camera route through the real clip queue with an ideal encoder.
 * Each input line carries publication and arrival times in microseconds.
 * The output is the sequence of accepted timestamps, including the opening still.
 */
public final class CameraTimeline {
    public static void main(String[] args) throws Exception {
        ClipQueue queue = new ClipQueue(49);
        ClipQueue.Sample sample = new ClipQueue.Sample();
        BufferedReader input = new BufferedReader(new InputStreamReader(System.in));
        ClipQueue.Clock clock = new ClipQueue.Clock();
        long previous = Long.MIN_VALUE;
        boolean attached = false;
        System.out.println(0);
        for (String line; (line = input.readLine()) != null;) {
            String[] fields = line.split(" ");
            long source = Long.parseLong(fields[0]);
            long arrival = Long.parseLong(fields[1]);
            if (source < 0 || source >= 1L << 48 || arrival < previous)
                throw new IllegalArgumentException("Invalid camera timestamps");
            previous = arrival;
            // Negative arrival times are the optional live preview before Record.
            if (arrival < 0) {
                clock.observe(TransportTest.cameraFrame(source), arrival);
                continue;
            }
            if (!attached) {
                clock.attach(queue, 0);
                attached = true;
            }
            int count = queue.sampled;
            queue.offer(TransportTest.cameraFrame(source), arrival);
            if (queue.sampled != count) {
                sample = queue.take(sample);
                System.out.println(sample.ptsUs);
            }
        }
        if (queue.overflow != 0 || queue.received == 0) throw new AssertionError();
    }
}
