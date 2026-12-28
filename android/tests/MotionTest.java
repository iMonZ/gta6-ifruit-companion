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
        System.out.println("AVC motion, idle and failure fallback passed");
    }
}
