// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"bytes"
	"encoding/json"
	"io"
	"net/http/httptest"
	"sync"
	"testing"
	"time"
)

func TestCameraTraceAccess(t *testing.T) {
	s := &relay{local: "127.0.0.1:18767", public: "camera.test"}
	f := &cameraFlow{adaptive: true, pool: &s.cameraPool, decisions: new(decisionLog)}
	f.shared.Add(3)
	f.trace = true
	f.started = time.Now()
	f.wrote(529, f.started, f.started.Add(80*time.Millisecond))
	f.decision(timedPart(81, "DEADBEEF"), "selected", time.Now())
	s.cameraReports.finish(f)
	local := "http://" + s.local
	for _, tc := range []struct {
		trace, method, host, origin, setup string
		status                             int
	}{
		{"", "POST", s.local, local, "1", 404},
		{"1", "GET", s.local, local, "1", 404},
		{"1", "POST", s.public, local, "1", 403},
		{"1", "POST", s.local, "", "1", 403},
		{"1", "POST", s.local, local, "", 403},
		{"1", "POST", s.local, local, "1", 200},
	} {
		t.Setenv("IFRUIT_CAMERA_TRACE", tc.trace)
		r := httptest.NewRequest(tc.method, "/camera-trace", nil)
		r.Host = tc.host
		r.Header.Set("Origin", tc.origin)
		r.Header.Set("X-iFruit-Setup", tc.setup)
		w := httptest.NewRecorder()
		s.admin(w, r)
		if w.Code != tc.status || w.Header().Get("Cache-Control") != "no-store" {
			t.Fatalf("%+v got %d", tc, w.Code)
		}
		if tc.status == 200 {
			var got []cameraSummary
			if err := json.Unmarshal(w.Body.Bytes(), &got); err != nil || len(got) != 1 {
				t.Fatal(err)
			}
			a := got[0]
			if !a.Adaptive || !a.Sharing || a.Shared != 3 || a.Blocked != 1 || a.Longest != 80000 || a.Bytes != 529 || a.Sequence != 1 ||
				len(a.Events) != 1 || a.Events[0].Published != 81 || a.Events[0].Action != "selected" || bytes.Contains(w.Body.Bytes(), []byte("DEADBEEF")) {
				t.Fatal("unexpected trace")
			}
		}
	}
	t.Setenv("IFRUIT_CAMERA_TRACE", "1")
	r := httptest.NewRequest("POST", "/camera-trace", nil)
	r.Host = s.public
	r.Header.Set("Origin", "http://"+s.public)
	r.Header.Set("X-iFruit-Setup", "1")
	w := httptest.NewRecorder()
	s.ServeHTTP(w, r)
	if w.Code != 404 {
		t.Fatal("public access", w.Code)
	}
}

func TestCameraTraceBounded(t *testing.T) {
	var h cameraReports
	h.finish(&cameraFlow{})
	if len(h.recent) != 0 {
		t.Fatal("untraced stream")
	}
	for i := 0; i < traceStreams+1; i++ {
		h.finish(&cameraFlow{decisions: new(decisionLog)})
	}
	f := &cameraFlow{decisions: new(decisionLog)}
	for i := 1; i <= tracePictures+3; i++ {
		f.decision(timedPart(i, "00000031"), "paced", time.Now())
	}
	f.decision(testPart(1), "selected", time.Now())
	h.finish(f)
	f.decision(timedPart(99999, "00000031"), "replaced", time.Now())
	last := h.recent[traceStreams-1]
	if len(h.recent) != traceStreams || h.recent[0].Sequence != 3 || last.Omitted != 3 ||
		len(last.Events) != tracePictures || last.Events[0].Published != 4 || last.Events[tracePictures-1].Published != tracePictures+3 {
		t.Fatal("incorrect ring snapshot")
	}
}

func TestCameraTraceMatchesStream(t *testing.T) {
	f := &cameraFlow{decisions: new(decisionLog)}
	data := append(timedPart(101, "00000031"), timedPart(102, "00000032")...)
	stream := startStream(io.NopCloser(bytes.NewReader(data)), true, f)
	defer stream.Close()
	<-stream.done
	if _, err := io.ReadAll(stream); err != nil {
		t.Fatal(err)
	}
	var h cameraReports
	h.finish(f)
	got := h.recent[0].Events
	if len(got) != 2 || got[0].Published != 101 || got[0].Action != "replaced" || got[1].Published != 102 || got[1].Action != "selected" {
		t.Fatal(got)
	}
}

func TestCameraTraceConcurrentEnd(t *testing.T) {
	t.Setenv("IFRUIT_CAMERA_TRACE", "1")
	var h cameraReports
	var wg sync.WaitGroup
	f := &cameraFlow{decisions: new(decisionLog)}
	part := timedPart(55, "00000031")
	wg.Add(2)
	go func() {
		defer wg.Done()
		for range 256 {
			f.decision(part, "selected", time.Now())
			f.wrote(100, time.Now().Add(-100*time.Millisecond), time.Now())
		}
	}()
	go func() {
		defer wg.Done()
		for range 16 {
			h.finish(f)
		}
	}()
	for range 5 {
		h.serve(httptest.NewRecorder(), nil)
	}
	wg.Wait()
}

func TestCameraTraceKeepsMinuteWithSetupAndExit(t *testing.T) {
	// Trace subscriptions start before Record. Keep 15 seconds of setup
	// and exit in addition to the minute of motion at 60 publications/s.
	const pictures = (60 + 15) * 60
	f := &cameraFlow{decisions: new(decisionLog)}
	for i := 1; i <= pictures; i++ {
		f.decision(timedPart(i, "00000031"), "selected", time.Now())
	}
	var h cameraReports
	h.finish(f)
	report := h.recent[0]
	if report.Omitted != 0 || len(report.Events) != pictures {
		t.Fatalf("lost decisions in a one-minute trial: kept %d, evicted %d", len(report.Events), report.Omitted)
	}
	for i, e := range report.Events {
		if e.Published != int64(i+1) || e.Action != "selected" {
			t.Fatalf("decision %d = %+v", i, e)
		}
	}
}

func TestCameraSlowWriteTimeline(t *testing.T) {
	start := time.Now()
	f := &cameraFlow{trace: true, started: start, decisions: new(decisionLog)}
	at := func(us int) time.Time { return start.Add(time.Duration(us) * time.Microsecond) }
	f.wrote(111, at(100), at(32099))
	f.wrote(222, at(32100), at(64100))
	f.wrote(333, at(65555), at(145555))
	f.decide(timedPart(141, "00000031"), "selected", at(64000), at(149000))
	var h cameraReports
	h.finish(f)
	got := h.recent[0]
	if got.Blocked != 1 || len(got.Writes) != 2 || got.Writes[0] != (slowWrite{32100, 32000, 222}) || got.Writes[1] != (slowWrite{65555, 80000, 333}) {
		t.Fatalf("wrong write intervals: %+v", got)
	}
	if e := got.Events[0]; e.At != 149000 || e.Queued != 85000 || e.Published != 141 {
		t.Fatalf("wrong decision time: %+v", e)
	}
	for i := 0; i < traceWrites; i++ {
		f.wrote(444, at(150000+i*40000), at(182000+i*40000))
	}
	h.finish(f)
	latest := h.recent[1]
	if latest.WritesOmitted != 2 || len(latest.Writes) != traceWrites || latest.Writes[0].Begin != 150000 || got.Writes[0].Bytes != 222 {
		t.Fatal("write eviction or snapshot aliasing")
	}
}
