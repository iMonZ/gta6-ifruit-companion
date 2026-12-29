// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"os"
	"time"
)

const cameraPacingHeader = "X-iFruit-Camera-Pacing"

// Only the paired Android handler supplies this value. An empty choice
// inherits the PC setting, including on a pre-negotiation handset.
type cameraPacingKey struct{}

type cameraRequest struct {
	choice    string
	dedicated bool
	pack      bool
}

// Optional early pacing is private to one timed HTTPS subscription.
type cameraGuard struct {
	until time.Time
}

func (f *cameraFlow) attachGuard(secure bool, choice string) string {
	if f == nil || !f.adaptive || !secure {
		return "off"
	}
	early := os.Getenv("IFRUIT_CAMERA_GUARD") == "1"
	switch choice {
	case "early":
		early = true
	case "standard":
		early = false
	}
	if early {
		f.guard = new(cameraGuard)
		return "early"
	}
	return "standard"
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
