package com.gta6.ifruit;
public class MotionTest {
    public static void main(String[] args) {
        ShareFrames.Motion m = new ShareFrames.Motion();
        for (int i=0;i<5;i++) if (m.change(i*40)) throw new AssertionError("menu");
        if (!m.change(200) || !m.change(250)) throw new AssertionError("sustained changes");
        if (m.idle(440) || !m.idle(800) || m.change(825)) throw new AssertionError("idle");
        if (m.change(1300)) throw new AssertionError("sparse updates");
        m.failed();
        for (int i=0;i<30;i++) if (m.change(1800+i*30)) throw new AssertionError("retry loop");
        m = new ShareFrames.Motion();
        for (int i = 0; i < 6; i++) m.change(i * 40);
        if (m.deferFirst(265) || m.idle(599)) throw new AssertionError("fast startup");
        if (!m.deferFirst(266) || m.idle(331) || !m.idle(332))
            throw new AssertionError("final still after delayed startup");
        m.change(355);
        if (m.idle(356) || m.idle(754) || !m.idle(755))
            throw new AssertionError("fresh picture did not restore idle timeout");
        m.change(1000);
        if (!m.deferFirst(1490) || m.idle(1491)) throw new AssertionError("expired during startup");
        m.change(1495);
        if (m.idle(1556)) throw new AssertionError("obsolete deadline");
        System.out.println("AVC motion, idle and failure fallback passed");
    }
}
