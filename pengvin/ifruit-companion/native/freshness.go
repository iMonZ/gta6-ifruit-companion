package main

import (
	"strconv"
	"sync"
	"time"
)

// The phone supplies elapsed milliseconds from the beginning of capture.
// Differences between monotonic clocks cancel their arbitrary time origins.
// Use the fastest observed transit as a floor, never the devices' wall clocks.
type freshness struct {
	mu            sync.Mutex
	id            string
	start         time.Time
	sender, floor int64
	waiting       bool
	since         time.Time
}

func (f *freshness) begin(id, stamp string, now time.Time) {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.id = ""
	if stamp == "" {
		return
	} // pre-deadline client
	ms, err := strconv.ParseInt(stamp, 10, 64)
	if err != nil || ms <= 0 {
		return
	}
	f.id, f.start, f.sender = id, now, ms
	f.floor, f.waiting = 0, false
}

// Only an instantaneous decoder refresh point can recover after a gap.
// MediaCodec includes the parameter sets on these Annex B pictures.
func hasIDR(data []byte) bool {
	for i := 3; i < len(data); i++ {
		if data[i-1] == 1 && data[i-2] == 0 && data[i-3] == 0 && data[i]&31 == 5 {
			return true
		}
	}
	return false
}

const maxTransitLagMS = 100

type decision int

const (
	forwardPicture decision = iota
	requestRefresh
	endStream
)

func (f *freshness) accept(id, stamp string, unit []byte, now time.Time) decision {
	f.mu.Lock()
	defer f.mu.Unlock()
	if f.id == "" || f.id != id {
		return forwardPicture
	}
	ms, err := strconv.ParseInt(stamp, 10, 64)
	if err != nil || ms < f.sender || ms-f.sender > (31*time.Minute).Milliseconds() {
		return endStream
	}
	offset := now.Sub(f.start).Milliseconds() - (ms - f.sender)
	if offset < f.floor {
		f.floor = offset
	}
	// Stop rather than acknowledging discarded pictures indefinitely when
	// the encoder can't supply a recovery point or the session was closed.
	if f.waiting && now.Sub(f.since) >= 1500*time.Millisecond {
		return endStream
	}
	if offset-f.floor > maxTransitLagMS || (f.waiting && !hasIDR(unit)) {
		if !f.waiting {
			f.since = now
			f.waiting = true
		}
		return requestRefresh
	}
	f.waiting = false
	return forwardPicture
}
