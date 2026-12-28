// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"crypto/tls"
	"net"
	"testing"
	"time"
)

func TestStreamClientIncludesTLS(t *testing.T) {
	raw, peer := net.Pipe()
	defer raw.Close()
	defer peer.Close()
	c := &client{Conn: raw}
	if streamClient(c) != c || streamClient(tls.Server(c, &tls.Config{})) != c || streamClient(raw) != nil {
		t.Fatal("listener socket lost or misidentified")
	}
}

func TestCameraFlow(t *testing.T) {
	t.Setenv("IFRUIT_CAMERA_PACING", "1")
	t.Setenv("IFRUIT_CAMERA_TRACE", "1")
	f, other := newCameraFlow(), newCameraFlow()
	at := func(ms int) time.Time { return f.started.Add(time.Duration(ms) * time.Millisecond) }
	first, second := "00000031", "00000032"
	f.wrote(500, at(0), at(79))
	for i := 80; i < 86; i++ {
		if !f.admit(at(i), 25000, first, first) {
			t.Fatal("healthy burst thinned")
		}
	}
	f.wrote(1500, at(100), at(220))
	if !f.admit(at(221), 25000, first, first) || f.admit(at(245), 25000, first, first) || !f.admit(at(271), 25000, first, first) {
		t.Fatal("wrong congestion interval")
	}
	if !other.admit(at(271), 25000, first, first) || !other.admit(at(272), 25000, first, first) {
		t.Fatal("shared viewer state")
	}
	if !f.admit(at(272), 25000, second, first) || !f.admit(at(273), 25000, "", second) {
		t.Fatal("missed transition")
	}
	if !f.admit(at(3219), 25000, first, "") || !f.admit(at(3220), 25000, first, first) {
		t.Fatal("backoff did not expire")
	}
	if f.paced.Load() != 1 || f.maxWriteUs.Load() != 120000 || f.blocked.Load() != 1 || f.bytes.Load() != 2000 {
		t.Fatal("wrong counters")
	}
}

func TestCameraPolicyDefaultsAndOptOut(t *testing.T) {
	t.Setenv("IFRUIT_CAMERA_PACING", "")
	t.Setenv("IFRUIT_CAMERA_TRACE", "")
	var browser *cameraFlow
	if !browser.limitBuffer(false) || browser.limitBuffer(true) {
		t.Fatal("changed browser policy")
	}
	f := newCameraFlow()
	if f == nil || !f.limitBuffer(true) || f.trace {
		t.Fatal("expected timed pacing without logs")
	}
	t.Setenv("IFRUIT_CAMERA_PACING", "0")
	if newCameraFlow() != nil {
		t.Fatal("opt-out ignored")
	}
	t.Setenv("IFRUIT_CAMERA_TRACE", "1")
	f = newCameraFlow()
	if !f.trace || f.limitBuffer(true) {
		t.Fatal("tracing altered socket behavior")
	}
	f.wrote(512, f.started, f.started.Add(time.Second))
	for i := 0; i < 5; i++ {
		if !f.admit(f.started.Add(2*time.Second), 40000, "camera", "camera") {
			t.Fatal("tracing altered delivery")
		}
	}
}
