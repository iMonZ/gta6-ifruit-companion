// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"net/http"
	"strconv"
	"time"
)

const resumeHeader = "X-iFruit-Clip-Resume"

// Retain only the already trimmed snapshot. A retry can replace a blocked
// writer, but never extend the original deadline or reserve another slot.
// All mutable fields are protected by cameraCopies.mu.
type copyTransfer struct {
	stream   *captureStream
	id       string
	frames   [][]byte
	deadline time.Time
	timer    *time.Timer
	stop     chan struct{}
	writers  int
	retried  bool
}

type copySend struct {
	frames   [][]byte
	deadline time.Time
	transfer *copyTransfer
	stop     <-chan struct{}
}

func (s *captureStream) releaseTransfer() {
	if t := s.transfer; t != nil {
		s.transfer = nil
		t.timer.Stop()
		close(t.stop)
		if t.writers == 0 {
			s.owner.slots--
		}
	}
}

func (c *cameraCopies) beginCopy(r *http.Request) (copySend, int) {
	c.mu.Lock()
	defer c.mu.Unlock()
	var send copySend
	id := r.Header.Get(clipHeader)
	s := c.streams[r.Header.Get(streamHeader)]
	if r.ContentLength != 0 || r.URL.RawQuery != "" || len(r.Header.Values(resumeHeader)) > 1 {
		return send, 400
	}
	if r.URL.Path == "/api/clip/cancel" && s != nil && s.transfer != nil && s.transfer.id == id {
		s.releaseTransfer()
		return send, 204
	}
	mode := r.Header.Get(resumeHeader)
	if mode == "" {
		frames, code := c.commandLocked(r)
		if code == 200 {
			send.frames = frames
			send.deadline = time.Now().Add(time.Minute)
		}
		return send, code
	}
	if s == nil || r.URL.Path != "/api/clip/finish" || s.route != r.Header.Get("X-iFruit-Route") {
		return send, 409
	}
	t := s.transfer
	skip := 0
	if mode == "ready" {
		frames, code := c.commandLocked(r)
		if code != 200 {
			return send, code
		}
		t = &copyTransfer{stream: s, id: id, frames: frames, deadline: time.Now().Add(time.Minute)}
		s.transfer = t
		t.timer = time.AfterFunc(time.Until(t.deadline), func() {
			c.mu.Lock()
			defer c.mu.Unlock()
			if s.transfer == t {
				s.releaseTransfer()
			}
		})
	} else {
		n, err := strconv.Atoi(mode)
		if t == nil || t.id != id || t.retried || err != nil || n < 0 || n >= len(t.frames) ||
			strconv.Itoa(n) != mode || !time.Now().Before(t.deadline) {
			return send, 409
		}
		skip = n
		close(t.stop)
		t.retried = true
	}
	t.writers++
	t.stop = make(chan struct{})
	return copySend{t.frames[skip:], t.deadline, t, t.stop}, 200
}

func (c *cameraCopies) sentCopy(send copySend) {
	c.mu.Lock()
	defer c.mu.Unlock()
	t := send.transfer
	if t == nil {
		c.slots--
		return
	}
	t.writers--
	if t.stream.transfer != t {
		if t.writers == 0 {
			c.slots--
		}
	} else if t.retried && t.stop == send.stop {
		t.stream.releaseTransfer()
	}
}
