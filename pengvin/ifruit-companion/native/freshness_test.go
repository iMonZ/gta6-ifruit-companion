package main

import (
	"testing"
	"time"
)

func TestDeadlineDiscardsDependentFramesUntilIDR(t *testing.T) {
	var f freshness
	start := time.Now()
	f.begin("session", "740000", start)
	delta := []byte{0, 0, 1, 0x41, 5}
	key := []byte{0, 0, 0, 1, 0x67, 1, 0, 0, 0, 1, 0x65}
	cases := []struct {
		stamp   string
		elapsed int
		unit    []byte
		want    decision
	}{
		{"740020", 54, key, forwardPicture},
		{"740060", 160, delta, forwardPicture},
		{"740100", 500, delta, requestRefresh},
		{"740140", 510, key, requestRefresh},
		{"740510", 535, delta, requestRefresh},
		{"740550", 580, key, forwardPicture},
		{"740590", 615, delta, forwardPicture},
		{"740620", 920, delta, requestRefresh},
		{"742420", 2450, key, endStream},
	}
	for _, tc := range cases {
		if got := f.accept("session", tc.stamp, tc.unit, start.Add(time.Duration(tc.elapsed)*time.Millisecond)); got != tc.want {
			t.Fatalf("at %d got %d, want %d", tc.elapsed, got, tc.want)
		}
	}
	f.begin("new", "300", start)
	if f.accept("new", "305", key, start) != forwardPicture || f.accept("new", "bad", delta, start) != endStream {
		t.Fatal("reopening did not reset the frame clock")
	}
	f.begin("legacy", "", start)
	if f.accept("legacy", "", delta, start) != forwardPicture {
		t.Fatal("legacy client lost")
	}
}
