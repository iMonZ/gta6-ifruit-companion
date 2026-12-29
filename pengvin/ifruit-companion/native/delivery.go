package main

import (
	"encoding/binary"
	"time"
)

// One publisher per negotiated UDP burst. The latest authenticated acceptance
// carries cumulative counts, so losing an intermediate reply loses no intervals.
// Only differences on the same clock are meaningful.
type deliveryStats struct {
	accepted, assembled                                  time.Time
	stamp                                                uint64
	intervals, slow, peakUS, captureMS, inputUS, localUS uint32
}

func (d *deliveryStats) accept(p videoPicture, now time.Time) {
	if !d.accepted.IsZero() {
		gap := now.Sub(d.accepted)
		d.intervals++
		if gap > 250*time.Millisecond {
			d.slow++
		}
		// Round up so a gap just past the threshold remains distinguishable.
		us := uint32((gap + time.Microsecond - 1) / time.Microsecond)
		if d.intervals == 1 || us > d.peakUS {
			d.peakUS = us
			d.captureMS = uint32(p.stamp - d.stamp)
			d.inputUS = uint32(p.assembled.Sub(d.assembled).Microseconds())
			d.localUS = uint32(now.Sub(p.assembled).Microseconds())
		}
	}
	d.accepted, d.assembled, d.stamp = now, p.assembled, p.stamp
}

func (d *deliveryStats) put(dst []byte) {
	for i, n := range [...]uint32{d.intervals, d.slow, d.peakUS, d.captureMS, d.inputUS, d.localUS} {
		binary.BigEndian.PutUint32(dst[4*i:], n)
	}
}
