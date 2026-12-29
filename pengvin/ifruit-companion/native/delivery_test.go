package main

import (
	"testing"
	"time"
)

func TestDeliveryIntervals(t *testing.T) {
	var d deliveryStats
	start := time.Now()
	add := func(stamp uint64, assembled, accepted time.Duration) {
		t.Helper()
		p := videoPicture{stamp: stamp, assembled: start.Add(assembled)}
		d.accept(p, start.Add(accepted))
	}
	ms := time.Millisecond
	add(100, 0, 5*ms)
	if d.intervals != 0 {
		t.Fatal("first acceptance is only an anchor")
	}
	add(140, 40*ms, 255*ms)
	if d.slow != 0 || d.peakUS != 250000 {
		t.Fatal("strict threshold")
	}
	add(455, 500*ms, 530*ms)
	add(496, 543*ms, 544*ms)
	if d.slow != 1 || d.intervals != 3 || d.peakUS != 275000 ||
		d.captureMS != 315 || d.inputUS != 460000 || d.localUS != 30000 {
		t.Fatalf("lost the intervals for the worst pair: %+v", d)
	}
	add(500, 600*ms, 794*ms+time.Nanosecond)
	if d.slow != 2 || d.peakUS != 275000 {
		t.Fatal("sub-microsecond boundary")
	}
}
