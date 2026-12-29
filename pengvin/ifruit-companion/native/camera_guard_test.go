// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"testing"
	"time"
)

func TestGuardScope(t *testing.T) {
	t.Setenv("IFRUIT_CAMERA_GUARD", "1")
	var empty *cameraFlow
	empty.attachGuard(true, "")
	for _, c := range []struct{ adaptive, secure bool }{{false, true}, {true, false}, {true, true}} {
		f := &cameraFlow{adaptive: c.adaptive}
		f.attachGuard(c.secure, "")
		if (f.guard != nil) != (c.adaptive && c.secure) {
			t.Fatal("incorrect guard scope")
		}
	}
	t.Setenv("IFRUIT_CAMERA_GUARD", "")
	f := &cameraFlow{adaptive: true}
	f.attachGuard(true, "")
	if f.guard != nil {
		t.Fatal("changed baseline")
	}
}

func TestGuard(t *testing.T) {
	origin := time.Now()
	f := &cameraFlow{adaptive: true, started: origin, guard: &cameraGuard{}}
	at := func(ms int) time.Time { return origin.Add(time.Duration(ms) * time.Millisecond) }
	for i := 0; i < 100; i++ {
		if !f.admit(at(i*40), 18000, "A", "A") {
			t.Fatal("thinned 450 kB/s")
		}
	}
	admitted := 0
	for i := 0; i < 440; i++ {
		if f.admit(origin.Add(5*time.Second+time.Duration(i)*time.Second/44), 25000, "B", "B") {
			admitted++
		}
	}
	if admitted < 200 || admitted > 202 || f.paced.Load() != int64(440-admitted) {
		t.Fatalf("got %d admissions", admitted)
	}
	if !f.admit(at(15000), 50000, "C", "B") || !f.admit(at(15001), 50000, "", "C") || !f.admit(at(15002), 50000, "D", "") {
		t.Fatal("missed a transition")
	}
	f.wrote(50000, at(15000), at(15100))
	if !f.admit(at(15101), 25000, "D", "D") || f.admit(at(15125), 25000, "D", "D") || !f.admit(at(15151), 25000, "D", "D") {
		t.Fatal("existing backoff changed")
	}
}

func TestGuardTrace(t *testing.T) {
	t.Setenv("IFRUIT_CAMERA_GUARD", "1")
	t.Setenv("IFRUIT_CAMERA_TRACE", "1")
	t.Setenv("IFRUIT_CAMERA_PACING", "")
	f := newCameraFlow()
	f.attachGuard(true, "")
	f.decisions = new(decisionLog)
	var reports cameraReports
	if !f.admit(f.started, 25000, "A", "") || f.admit(f.started.Add(time.Millisecond), 25000, "A", "A") {
		t.Fatal("expected initial burst control")
	}
	reports.finish(f)
	if !reports.recent[0].Guard || reports.recent[0].Guarded != 1 || f.paced.Load() != 1 {
		t.Fatal("missing early pacing report")
	}
	t.Setenv("IFRUIT_CAMERA_PACING", "0")
	off := newCameraFlow()
	off.attachGuard(true, "")
	off.decisions = new(decisionLog)
	reports.finish(off)
	if reports.recent[1].Guard || reports.recent[1].Guarded != 0 {
		t.Fatal("pacing override ignored")
	}
}
