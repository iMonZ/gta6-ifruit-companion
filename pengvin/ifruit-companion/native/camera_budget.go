// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"sync"
	"time"
)

const singleViewerRate = 500000

// The reader owns a membership. Hold no locks across I/O or picture processing.
type viewerPool struct {
	mu     sync.Mutex
	active map[*cameraFlow]viewerLease
}
type viewerLease struct {
	route string
	until time.Time
}

func (f *cameraFlow) leavePool() {
	if p := f.pool; p != nil {
		p.mu.Lock()
		delete(p.active, f)
		p.mu.Unlock()
	}
}

// Count only secure timed readers with a recent slow socket write on the
// same camera route. A stalled source must not retain a share indefinitely.
func (f *cameraFlow) viewerRate(now time.Time, route string, block int64) time.Duration {
	p := f.pool
	if p == nil {
		return singleViewerRate
	}
	expiry := f.started.Add(time.Duration(block) + 3*time.Second)
	if block == 0 || route == "" || !now.Before(expiry) {
		f.leavePool()
		return singleViewerRate
	}
	if idle := now.Add(500 * time.Millisecond); idle.Before(expiry) {
		expiry = idle
	}
	p.mu.Lock()
	if p.active == nil {
		p.active = make(map[*cameraFlow]viewerLease)
	}
	p.active[f] = viewerLease{route, expiry}
	count := 0
	for peer, v := range p.active {
		if !now.Before(v.until) {
			delete(p.active, peer)
		} else if v.route == route {
			count++
		}
	}
	p.mu.Unlock()
	if count < 2 {
		return singleViewerRate
	}
	f.shared.Add(1)
	return 800000 / time.Duration(count)
}
