package com.gta6.ifruit;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.TreeMap;
import java.util.zip.GZIPInputStream;

/** Replay the timed dashboard fields from the two isolated vehicle-change runs. */
public class DriveTraceTest {
    private static final Path DOCS = Path.of("../../docs");

    private static double number(String field) {
        return field.isEmpty() ? Double.NaN : Double.parseDouble(field);
    }

    private static TreeMap<Integer, String> readings(String game) throws IOException {
        TreeMap<Integer, String> result = new TreeMap<>();
        Path path = DOCS.resolve("drive-switch-" + game + ".csv.gz");
        try (BufferedReader in = new BufferedReader(new InputStreamReader(
                new GZIPInputStream(Files.newInputStream(path)), StandardCharsets.UTF_8))) {
            if (!("t_ms,rtt_ms,hooked,dashboard,remaining_ms,visible,vehicle,vehicle_mps,"
                    + "ground_mps,distance,bearing,road_m,turn,turn_m").equals(in.readLine()))
                throw new AssertionError(path);
            String line;
            while ((line = in.readLine()) != null) {
                // Fixed fixture schema, numeric fields and an optional maneuver token.
                String[] f = line.split(",", -1);
                if (!f[3].equals("1") || !f[5].equals("0")) continue;
                int t = Integer.parseInt(f[0]);
                if (f[6].equals("0")) {
                    result.put(t, "");
                    continue;
                }
                int ttl = Integer.parseInt(f[4]);
                if (ttl <= 0 || ttl > 3000) throw new AssertionError(line);
                Handset.Drive drive = new Handset.Drive(number(f[9]), number(f[10]), number(f[8]),
                        ttl, number(f[7]), number(f[11]), f[12], number(f[13]));
                result.put(t, new Handset.Drive.Display(drive, false).description);
            }
        }
        return result;
    }

    public static void main(String[] args) throws IOException {
        List<String> observations = Files.readAllLines(DOCS.resolve("drive-switch-screens.csv"));
        for (String game : List.of("pg", "vod")) {
            TreeMap<Integer, String> trace = readings(game);
            for (String device : List.of("Fold7", "REDMAGIC")) {
                int labels = 0, crops = 0;
                for (String row : observations) {
                    String[] f = row.split(",", -1);
                    if (!f[0].equals(game) || !f[2].equals(device)) continue;
                    int start = Integer.parseInt(f[4]), end = Integer.parseInt(f[5]);
                    // A screenshot can straddle two updates. Never borrow an earlier poll.
                    if (!trace.subMap(start, true, end, true).containsValue(f[6]))
                        throw new AssertionError("No matching dashboard during " + row);
                    if (f[3].equals("accessibility")) labels++;
                    else if (f[3].equals("crop")) crops++;
                    else throw new AssertionError(row);
                }
                boolean pg = game.equals("pg");
                if (labels != (pg ? 10 : 12) || crops != (pg ? 3 : 5))
                    throw new AssertionError("Incomplete observations for " + game + " " + device);
            }
        }
        System.out.println("Drive replay passed for 44 accessibility readings and 16 dashboard crops");
    }
}
