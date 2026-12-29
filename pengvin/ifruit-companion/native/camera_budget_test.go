// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"bytes"
	"io"
	"sync"
	"testing"
	"time"
)

func TestViewerBudget(t *testing.T) {
	var p viewerPool
	start := time.Now()
	now := start.Add(time.Second)
	a := &cameraFlow{pool: &p, started: start, adaptive: true}
	b := &cameraFlow{pool: &p, started: start, adaptive: true}
	slow := int64(900 * time.Millisecond)
	if a.viewerRate(now, "A", slow) != 500000 || b.viewerRate(now, "A", 0) != 500000 ||
		b.viewerRate(now, "B", slow) != 500000 || a.viewerRate(now, "A", slow) != 500000 {
		t.Fatal("healthy viewer or different route reduced delivery")
	}
	if b.viewerRate(now, "A", slow) != 400000 || a.viewerRate(now, "A", slow) != 400000 {
		t.Fatal("two congested viewers should split the budget")
	}
	b.leavePool()
	if a.viewerRate(now, "A", slow) != 500000 {
		t.Fatal("stale share after disconnect")
	}
	b.viewerRate(now, "A", slow)
	b.viewerRate(now, "", slow)
	if a.viewerRate(now, "A", slow) != 500000 {
		t.Fatal("untimed picture retained share")
	}
	b.viewerRate(now, "A", slow)
	if a.viewerRate(now.Add(500*time.Millisecond), "A", slow) != 500000 {
		t.Fatal("idle viewer counted")
	}
	b.viewerRate(start.Add(3800*time.Millisecond), "A", slow)
	if a.viewerRate(start.Add(3900*time.Millisecond), "A", int64(3500*time.Millisecond)) != 500000 {
		t.Fatal("expired backoff counted")
	}
}

func TestSharedTransitions(t *testing.T) {
	var p viewerPool
	start := time.Now()
	a := &cameraFlow{pool: &p, started: start, adaptive: true}
	b := &cameraFlow{pool: &p, started: start, adaptive: true}
	a.wrote(1024, start, start.Add(80*time.Millisecond))
	b.wrote(1024, start, start.Add(80*time.Millisecond))
	now := start.Add(100 * time.Millisecond)
	if !a.admit(now, 20000, "A", "") || !b.admit(now, 20000, "A", "") ||
		b.admit(now.Add(41*time.Millisecond), 20000, "A", "A") ||
		!b.admit(now.Add(50*time.Millisecond), 20000, "A", "A") ||
		!b.admit(now.Add(51*time.Millisecond), 20000, "B", "A") ||
		!b.admit(now.Add(52*time.Millisecond), 20000, "", "B") {
		t.Fatal("unexpected frame admission")
	}
}
func TestConcurrentBudget(t *testing.T) {
	var p viewerPool
	var wg sync.WaitGroup
	start := time.Now()
	for i := 0; i < 8; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			f := &cameraFlow{pool: &p, started: start, adaptive: true}
			defer f.leavePool()
			for j := 0; j < 100; j++ {
				f.viewerRate(start.Add(time.Second), "A", 1)
			}
		}()
	}
	wg.Wait()
	if len(p.active) != 0 {
		t.Fatal("reader retained")
	}
}

func TestBudgetPreservesSourceCopyAndCleansUp(t *testing.T) {
	const route = "00000031"
	var p viewerPool
	rec := &sourceRecording{seconds: 30}
	capture := &captureStream{owner: &cameraCopies{}, route: route, recording: rec}
	origin := time.Now().Add(-time.Second)
	peer := &cameraFlow{started: origin, pool: &p}
	peer.viewerRate(time.Now(), route, int64(500*time.Millisecond))
	f := &cameraFlow{started: origin, pool: &p, adaptive: true, capture: capture}
	f.lastBlock.Store(int64(500 * time.Millisecond))
	var source bytes.Buffer
	// Burst of consecutive timed frames. Source copy sampling allows all
	// of them, even when the network sender needs to skip pictures.
	for i := 1; i <= 30; i++ {
		source.Write(timedPart(i*40000, route))
	}
	body := startStream(io.NopCloser(&source), true, f)
	defer body.Close()
	select {
	case <-body.done:
	case <-time.After(2 * time.Second):
		t.Fatal("reader stalled")
	}
	if f.shared.Load() == 0 || f.paced.Load() == 0 || len(rec.frames) != 30 {
		t.Fatal("missing pacing or lost copy frames", f.shared.Load(), f.paced.Load(), len(rec.frames))
	}
	if _, ok := p.active[f]; ok {
		t.Fatal("reader left a stale share")
	}
}

func TestBudgetRequiresSecureOptIn(t *testing.T) {
	var p viewerPool
	var absent *cameraFlow
	absent.attachBudget(&p, true)
	for _, tc := range []struct {
		setting                   string
		secure, adaptive, enabled bool
	}{
		{"", true, true, false}, {"0", true, true, false}, {"yes", true, true, false},
		{"1", false, true, false}, {"1", true, false, false}, {"1", true, true, true},
	} {
		t.Setenv("IFRUIT_CAMERA_SHARE", tc.setting)
		f := &cameraFlow{adaptive: tc.adaptive, trace: true}
		f.attachBudget(&p, tc.secure)
		if (f.pool == &p) != tc.enabled {
			t.Fatalf("incorrect budget for %+v", tc)
		}
	}
}
