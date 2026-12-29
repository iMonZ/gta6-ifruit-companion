// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"os"
	"time"
)

// Optional early pacing is private to one timed HTTPS subscription.
type cameraGuard struct {
	until time.Time
}

func (f *cameraFlow) attachGuard(secure bool) {
	if f == nil || !f.adaptive || !secure {
		return
	}
	if os.Getenv("IFRUIT_CAMERA_GUARD") == "1" {
		f.guard = new(cameraGuard)
	}
}

// Use the existing single-viewer target even before a write blocks, with
// 32 ms of credit for jitter. Do not impose a minimum spacing or queue work.
// During reactive backoff the relay's existing pacing takes over entirely.
func (g *cameraGuard) allow(now time.Time, size int, route, lastRoute string) bool {
	if route == "" {
		g.until = time.Time{}
		return true
	}
	if route != lastRoute || now.Sub(g.until) > cameraWindow {
		g.until = now.Add(-cameraWindow)
	}
	if g.until.After(now) {
		return false
	}
	g.until = g.until.Add(min(100*time.Millisecond, time.Duration(size)*time.Second/singleViewerRate))
	return true
}
