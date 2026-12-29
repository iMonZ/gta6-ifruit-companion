// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"bytes"
	"context"
	"encoding/binary"
	"encoding/hex"
	"net/http"
	"slices"
	"strconv"
	"sync"
	"time"
)

// The authenticated Android viewer can ask for a second copy of a short
// recording. Only retain immutable JPEGs from its existing native stream.
// No second game viewer, files, or network writes on the publication path.
const (
	copyLimit      = 24 << 20
	copyFrames     = 910
	extendedFrames = 1810
	windowHeader   = "X-iFruit-Clip-Seconds"
)

type captureKey struct{}
type cameraCopies struct {
	mu      sync.Mutex
	streams map[string]*captureStream
	slots   int // includes downloads until the last write
}
type captureStream struct {
	owner     *cameraCopies
	route     string
	recording *sourceRecording
	transfer  *copyTransfer
}
type sourceRecording struct {
	id        string
	timer     *time.Timer
	frames    []sourcePicture
	seconds   int
	size      int
	last, due int64
}

type sourcePicture struct {
	seen  time.Time
	jpg   []byte
	stamp int64
	bytes int
}

// Keep the first and incoming pictures. Under pressure, remove the interior
// picture whose absence makes the smallest gap. An existing stall is expensive
// to extend, so dense motion elsewhere gives up a sample first. No JPEG work.
func (rec *sourceRecording) makeRoom(stamp int64, incoming int) bool {
	limit := copyFrames
	if rec.seconds == 60 {
		limit = extendedFrames
	}
	for rec.size+incoming > copyLimit || len(rec.frames) >= limit {
		frames := rec.frames
		if len(frames) < 2 {
			return false
		}
		pick := len(frames) - 1
		gap := stamp - frames[pick-1].stamp
		for i := 1; i < len(frames)-1; i++ {
			if d := frames[i+1].stamp - frames[i-1].stamp; d <= gap {
				pick, gap = i, d
			}
		}
		rec.size -= frames[pick].bytes
		// Delete clears the old last reference even if this picture requires
		// several smaller ones to yield their space.
		rec.frames = slices.Delete(frames, pick, pick+1)
	}
	return true
}

func copyID(value string) bool {
	if len(value) != 32 {
		return false
	}
	_, err := hex.DecodeString(value)
	return err == nil
}

const streamHeader = "X-iFruit-Viewer"
const clipHeader = "X-iFruit-Clip"

func (c *cameraCopies) subscribe(r *http.Request) (*http.Request, func()) {
	id := r.Header.Get(streamHeader)
	r.Header.Del(streamHeader)
	if !copyID(id) {
		return r, func() {}
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.streams == nil {
		c.streams = make(map[string]*captureStream)
	}
	if c.streams[id] != nil {
		return r, func() {}
	}
	s := &captureStream{owner: c}
	c.streams[id] = s
	return r.WithContext(context.WithValue(r.Context(), captureKey{}, s)), func() {
		c.mu.Lock()
		defer c.mu.Unlock()
		s.clear()
		delete(c.streams, id)
	}
}

func (s *captureStream) clear() {
	s.releaseTransfer()
	if rec := s.recording; rec != nil {
		rec.timer.Stop()
		s.recording = nil
		s.owner.slots--
	}
}

func (s *captureStream) observe(part []byte, route string) {
	c := s.owner
	c.mu.Lock()
	defer c.mu.Unlock()
	if s.route != route || route == "" {
		s.clear()
		s.route = route
		return
	}
	rec := s.recording
	if rec == nil {
		return
	}
	// cameraRoute already validated the sizes and both APP15 markers.
	_, body, _ := bytes.Cut(part, []byte("\r\n\r\n"))
	jpg := body[:len(body)-2]
	stamp, err := strconv.ParseInt(string(jpg[30:42]), 16, 64)
	if err != nil || stamp < 0 || stamp < rec.last || !bytes.HasSuffix(jpg, []byte{0xff, 0xd9}) {
		s.clear()
		return
	}
	// Keep the original timebase, including stalls. No duplicate keepalives.
	if len(rec.frames) > 0 && (stamp-rec.last < 16666 || stamp < rec.due-5000) {
		return
	}
	if !rec.makeRoom(stamp, len(part)) {
		s.clear()
		return
	}
	rec.frames = append(rec.frames, sourcePicture{time.Now(), jpg, stamp, len(part)})
	rec.size += len(part)
	rec.last = stamp
	rec.due = max(rec.due+33333, stamp+33333-5000)
}

// An anchor reached this relay before it reached the handset. Adding the
// handset's remaining recording time to our monotonic observation gives a
// conservative Stop boundary, independent of request latency and clock epochs.
// If sampling removed the anchor, use the preceding picture, never a later one.
func (rec *sourceRecording) tail(r *http.Request, start, stop int64) (int64, time.Time) {
	var none time.Time
	anchor, e1 := strconv.ParseInt(r.Header.Get("X-iFruit-Anchor"), 10, 64)
	elapsed, e2 := strconv.ParseInt(r.Header.Get("X-iFruit-Elapsed-Us"), 10, 64)
	if e1 != nil || e2 != nil || anchor < start || anchor > stop ||
		anchor >= 1<<48 || elapsed <= 0 || elapsed > 3500000 {
		return stop, none
	}
	limit := min(anchor+elapsed, start+int64(rec.seconds)*1000000)
	if limit > stop {
		for i := len(rec.frames) - 1; i >= 0; i-- {
			frame := rec.frames[i]
			if frame.stamp <= anchor {
				return limit, frame.seen.Add(time.Duration(elapsed) * time.Microsecond)
			}
		}
	}
	return stop, none
}

func (c *cameraCopies) commandLocked(r *http.Request) ([][]byte, int) {
	id := r.Header.Get(clipHeader)
	if !copyID(id) || r.ContentLength != 0 || r.URL.RawQuery != "" {
		return nil, 400
	}
	s := c.streams[r.Header.Get(streamHeader)]
	if s == nil {
		return nil, 409
	}
	if r.URL.Path == "/api/clip/start" {
		if s.route == "" || s.route == "00000000" || s.route != r.Header.Get("X-iFruit-Route") || s.recording != nil || s.transfer != nil || c.slots >= 2 {
			return nil, 409
		}
		seconds := 30
		switch r.Header.Get(windowHeader) {
		case "", "30":
		case "60":
			seconds = 60
		default:
			return nil, 400
		}
		rec := &sourceRecording{id: id, seconds: seconds}
		s.recording = rec
		c.slots++
		rec.timer = time.AfterFunc(time.Duration(seconds+5)*time.Second, func() {
			c.mu.Lock()
			defer c.mu.Unlock()
			if s.recording == rec {
				s.clear()
			}
		})
		return nil, 204
	}
	rec := s.recording
	if rec == nil || rec.id != id {
		return nil, 409
	}
	s.clear()
	if r.URL.Path == "/api/clip/cancel" {
		return nil, 204
	}
	start, e1 := strconv.ParseInt(r.Header.Get("X-iFruit-First"), 10, 64)
	stop, e2 := strconv.ParseInt(r.Header.Get("X-iFruit-Last"), 10, 64)
	if e1 != nil || e2 != nil || start < 0 || stop <= start || stop-start > int64(rec.seconds)*1_000_000 {
		return nil, 400
	}
	// Trim both edges, including pictures observed while Stop was in transit.
	limit, cutoff := rec.tail(r, start, stop)
	var selected [][]byte
	for _, frame := range rec.frames {
		if frame.stamp > limit || (frame.stamp > stop && frame.seen.After(cutoff)) {
			break
		}
		if start <= frame.stamp {
			selected = append(selected, frame.jpg)
		}
	}
	if len(selected) < 2 {
		return nil, 409
	}
	c.slots++
	return selected, 200
}

func (c *cameraCopies) serve(w http.ResponseWriter, r *http.Request) {
	send, code := c.beginCopy(r)
	if code != 200 {
		if code == 204 && r.URL.Path == "/api/clip/start" {
			seconds := r.Header.Get(windowHeader)
			if seconds == "" {
				seconds = "30"
			}
			w.Header().Set(windowHeader, seconds)
		}
		w.WriteHeader(code)
		return
	}
	defer c.sentCopy(send)
	frames := send.frames
	if send.transfer != nil {
		w.Header().Set(resumeHeader, r.Header.Get(resumeHeader))
	}
	deadline := send.deadline
	ctl := http.NewResponseController(w)
	_ = ctl.SetWriteDeadline(deadline)
	defer ctl.SetWriteDeadline(time.Time{})
	size := 4
	for _, jpg := range frames {
		size += 4 + len(jpg)
	}
	w.Header().Set("Content-Type", "application/octet-stream")
	w.Header().Set("Content-Length", strconv.Itoa(size))
	var b [4]byte
	binary.BigEndian.PutUint32(b[:], uint32(len(frames)))
	if _, err := w.Write(b[:]); err != nil {
		return
	}
	for _, jpg := range frames {
		select {
		case <-r.Context().Done():
			return
		case <-send.stop:
			return
		default:
		}
		binary.BigEndian.PutUint32(b[:], uint32(len(jpg)))
		if _, err := w.Write(b[:]); err != nil {
			return
		}
		if _, err := w.Write(jpg); err != nil {
			return
		}
	}
}
