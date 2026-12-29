// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"bytes"
	"encoding/binary"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func copyRequest(action, viewer string) *http.Request {
	r := httptest.NewRequest("POST", "/api/clip/"+action, nil)
	r.Header.Set(streamHeader, viewer)
	r.Header.Set(clipHeader, strings.Repeat("c", 32))
	r.Header.Set("X-iFruit-Route", "00000031")
	r.Header.Set("X-iFruit-First", "100000")
	r.Header.Set("X-iFruit-Last", "400000")
	return r
}

func copyViewer(c *cameraCopies, viewer string) (*captureStream, func()) {
	r, detach := c.subscribe(copyRequest("stream", viewer))
	return r.Context().Value(captureKey{}).(*captureStream), detach
}

func copyPart(us int) []byte {
	return []byte(fmt.Sprintf("header\r\n\r\n\xff\xd8\xff\xef\x00\x10IFRT1:00000031\xff\xef\x00\x14IFTS1:%012X\xff\xda\x01\x02\xff\xd9\r\n", us))
}

func TestCameraCopyBoundaries(t *testing.T) {
	var c cameraCopies
	viewer := strings.Repeat("d", 32)
	s, detach := copyViewer(&c, viewer)
	defer detach()
	command := func(action string, expected int) {
		t.Helper()
		if _, code := c.command(copyRequest(action, viewer)); code != expected {
			t.Fatalf("%s: %d", action, code)
		}
	}
	command("start", 409)
	part := copyPart(0)
	route := cameraRoute(part)
	s.observe(part, route)
	if s.recording != nil {
		t.Fatal("recording without explicit request")
	}
	command("start", 204)
	command("start", 409)
	for i := 0; i <= 500000; i += 50000 {
		p := copyPart(i)
		s.observe(p, route)
		s.observe(p, route)
	}
	wrong := copyRequest("finish", viewer)
	wrong.Header.Set(clipHeader, strings.Repeat("b", 32))
	if _, code := c.command(wrong); code != 409 {
		t.Fatal("accepted different clip")
	}
	w := httptest.NewRecorder()
	c.serve(w, copyRequest("finish", viewer))
	if w.Code != 200 || c.slots != 0 || binary.BigEndian.Uint32(w.Body.Next(4)) != 7 {
		t.Fatal("bad response")
	}
	for i := 100000; i <= 400000; i += 50000 {
		n := binary.BigEndian.Uint32(w.Body.Next(4))
		_, body, _ := bytes.Cut(copyPart(i), []byte("\r\n\r\n"))
		if !bytes.Equal(w.Body.Next(int(n)), body[:len(body)-2]) {
			t.Fatal("wrong picture")
		}
	}
	if w.Body.Len() != 0 {
		t.Fatal("unexpected data")
	}
	command("finish", 409)
	command("start", 204)
	s.observe(part, "")
	command("finish", 409)
	s.observe(part, route)
	command("start", 204)
	s.observe(part, "00000033")
	command("finish", 409)
	s.observe(part, route)
	command("start", 204)
	for i := 0; i <= copyFrames; i++ {
		s.observe(copyPart(i*33333), route)
	}
	if c.slots != 1 || len(s.recording.frames) != copyFrames {
		t.Fatal("frame limit lost the recording")
	}
	command("cancel", 204)
	command("start", 204)
	s.recording.timer.Reset(time.Millisecond)
	for deadline := time.Now().Add(time.Second); ; {
		c.mu.Lock()
		expired := c.slots == 0 && s.recording == nil
		c.mu.Unlock()
		if expired {
			break
		}
		if time.Now().After(deadline) {
			t.Fatal("expired clip retained")
		}
		time.Sleep(time.Millisecond)
	}
}

func TestCameraCopyIsolation(t *testing.T) {
	var c cameraCopies
	viewers := []string{strings.Repeat("a", 32), strings.Repeat("b", 32), strings.Repeat("e", 32)}
	for i, v := range viewers {
		s, detach := copyViewer(&c, v)
		defer detach()
		s.observe(copyPart(0), "00000031")
		_, status := c.command(copyRequest("start", v))
		if (i < 2 && status != 204) || (i == 2 && status != 409) {
			t.Fatal(status)
		}
		if i == 0 {
			s.observe(copyPart(200000), "00000031")
		}
		if i == 1 && len(s.recording.frames) != 0 {
			t.Fatal("viewer crossed streams")
		}
	}
	if _, code := c.command(copyRequest("cancel", viewers[0])); code != 204 {
		t.Fatal(code)
	}
	if c.slots != 1 {
		t.Fatal("slot leaked")
	}
	// The HTTPS-only action must never fall through to the public game proxy.
	w := httptest.NewRecorder()
	req := copyRequest("start", viewers[0])
	req.Host = "localhost"
	(&relay{public: "localhost"}).ServeHTTP(w, req)
	if w.Code != 404 {
		t.Fatal(w.Code)
	}
}

// A slow network reader can lose pending pictures while a camera recording
// still sees the full timed sequence, with no waits for the network.
func TestCameraCopyBeforeReplacement(t *testing.T) {
	var c cameraCopies
	viewer := strings.Repeat("a", 32)
	s, detach := copyViewer(&c, viewer)
	defer detach()
	s.observe(copyPart(0), "00000031")
	if _, code := c.command(copyRequest("start", viewer)); code != 204 {
		t.Fatal(code)
	}
	var input bytes.Buffer
	for i := 1; i <= 40; i++ {
		_, jpg, _ := bytes.Cut(copyPart(i*40000), []byte("\r\n\r\n"))
		fmt.Fprintf(&input, "--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n", len(jpg)-2)
		input.Write(jpg)
	}
	flow := &cameraFlow{capture: s}
	body := startStream(io.NopCloser(&input), true, flow)
	defer body.Close()
	select {
	case <-body.done:
	case <-time.After(time.Second):
		t.Fatal("upstream blocked")
	}
	if len(s.recording.frames) != 40 || flow.replaced.Load() < 40-maxBurst {
		t.Fatal("copy lost replaced frames")
	}
	if len(body.pending) > maxBurst {
		t.Fatal("copy affected live queue")
	}
	if _, code := c.command(copyRequest("cancel", viewer)); code != 204 {
		t.Fatal(code)
	}
}

func TestCameraCopyReleaseOnInvalidInput(t *testing.T) {
	var c cameraCopies
	viewer := strings.Repeat("a", 32)
	s, detach := copyViewer(&c, viewer)
	s.observe(copyPart(0), "00000031")
	start := func() {
		t.Helper()
		if _, code := c.command(copyRequest("start", viewer)); code != 204 {
			t.Fatal(code)
		}
	}
	start()
	s.recording.size = copyLimit - 10
	s.observe(copyPart(10000), "00000031")
	if c.slots != 0 {
		t.Fatal("byte budget ignored")
	}
	start()
	s.observe(copyPart(30000), "00000031")
	s.observe(copyPart(20000), "00000031")
	if c.slots != 0 {
		t.Fatal("backward timestamp accepted")
	}
	start()
	detach()
	if c.slots != 0 || len(c.streams) != 0 || s.recording != nil {
		t.Fatal("recording survived disconnect")
	}
}

func TestCameraCopyBudget(t *testing.T) {
	for _, tc := range []struct {
		name                string
		seconds, bytes, gap int
	}{
		{"legacy", 30, 30000, 66666},
		{"minute", 60, 30000, 133332},
		{"minuteSmall", 60, 10000, 33333},
		{"minuteLarge", 60, 60000, 266664},
	} {
		t.Run(tc.name, func(t *testing.T) {
			var c cameraCopies
			v := strings.Repeat("d", 32)
			s, detach := copyViewer(&c, v)
			defer detach()
			s.observe(copyPart(0), "00000031")
			r := copyRequest("start", v)
			if tc.seconds > 30 {
				r.Header.Set("X-iFruit-Clip-Seconds", "60")
			}
			w := httptest.NewRecorder()
			c.serve(w, r)
			if w.Code != 204 || w.Header().Get("X-iFruit-Clip-Seconds") != fmt.Sprint(tc.seconds) {
				t.Fatal("window negotiation", w.Code, w.Header())
			}
			limit := tc.seconds * 30
			for i := 0; i <= limit; i++ {
				part := copyPart(i * 33333)
				part = bytes.Replace(part, []byte{0xff, 0xd9}, append(make([]byte, tc.bytes-len(part)), 0xff, 0xd9), 1)
				s.observe(part, cameraRoute(part))
				if s.recording == nil || s.recording.size > copyLimit {
					t.Fatalf("lost recording or exceeded budget at %d", i)
				}
			}
			stop := copyRequest("finish", v)
			stop.Header.Set("X-iFruit-First", "0")
			stop.Header.Set("X-iFruit-Last", fmt.Sprint(limit*33333))
			frames, code := c.command(stop)
			if code != 200 || len(frames) != min(limit+1, copyLimit/tc.bytes) {
				t.Fatal("selection", code, len(frames))
			}
			last := -1
			for i, jpg := range frames {
				var stamp int
				if _, err := fmt.Sscanf(string(jpg[30:42]), "%X", &stamp); err != nil || (i == 0 && stamp != 0) || stamp <= last || stamp-last > tc.gap {
					t.Fatal(i, stamp, last, err)
				}
				last = stamp
			}
			if last != limit*33333 {
				t.Fatal("lost end", last)
			}
		})
	}
}

func TestCameraCopyWindow(t *testing.T) {
	var c cameraCopies
	v := strings.Repeat("d", 32)
	s, detach := copyViewer(&c, v)
	defer detach()
	s.observe(copyPart(0), "00000031")
	for _, window := range []string{"61", "", "30", "60"} {
		r := copyRequest("start", v)
		if window != "" {
			r.Header.Set(windowHeader, window)
		}
		_, code := c.command(r)
		if window == "61" {
			if code != 400 || c.slots != 0 {
				t.Fatal("invalid window", code, c.slots)
			}
			continue
		}
		seconds := 30
		if window == "60" {
			seconds = 60
		}
		if code != 204 || s.recording.seconds != seconds {
			t.Fatal(window, code)
		}
		s.observe(copyPart(0), "00000031")
		s.observe(copyPart(seconds*1000000), "00000031")
		stop := copyRequest("finish", v)
		stop.Header.Set("X-iFruit-First", "0")
		stop.Header.Set("X-iFruit-Last", fmt.Sprint(seconds*1000000+1))
		if _, code := c.command(stop); code != 400 || c.slots != 0 {
			t.Fatal("past deadline", window, code, c.slots)
		}
	}
}

// A large picture needs multiple removals. Keep both edges of the existing
// pause even if they are next to the oldest pictures in the buffer.
func TestCameraCopyUnevenBudget(t *testing.T) {
	rec := sourceRecording{seconds: 30}
	const n = 30000
	for i := 0; i < copyLimit/n; i++ {
		stamp := int64(i * 33333)
		if i > 1 {
			stamp += 700000
		}
		rec.frames = append(rec.frames, sourcePicture{jpg: []byte{1}, stamp: stamp, bytes: n})
		rec.size += n
	}
	original := rec.frames
	last := rec.frames[len(rec.frames)-1].stamp
	if !rec.makeRoom(last+33333, 96000) || rec.size+96000 > copyLimit {
		t.Fatal("picture does not fit")
	}
	if len(rec.frames) != len(original)-3 || rec.frames[0].stamp != 0 || rec.frames[1].stamp != 33333 || rec.frames[2].stamp != 766666 {
		t.Fatal("extended a pause")
	}
	for _, frame := range original[len(rec.frames):] {
		if frame.jpg != nil {
			t.Fatal("stale backing store reference")
		}
	}
}

func TestCopyTailCutoffs(t *testing.T) {
	for _, tc := range []struct {
		name, anchor, span string
		want               int
	}{
		{"old client", "", "", 4},
		{"in flight", "200000", "500000", 6},
		{"unsampled anchor", "290000", "500000", 6},
		{"stale", "200000", "3500001", 4},
		{"unknown anchor", "99000", "500000", 4},
		{"later anchor", "500000", "500000", 4},
		{"missing elapsed", "200000", "", 4},
		{"source limit", "200000", "300000", 5},
	} {
		t.Run(tc.name, func(t *testing.T) {
			var c cameraCopies
			viewer := strings.Repeat("a", 32)
			s, detach := copyViewer(&c, viewer)
			defer detach()
			s.observe(copyPart(0), "00000031")
			if _, code := c.command(copyRequest("start", viewer)); code != 204 {
				t.Fatal(code)
			}
			start := time.Now()
			for i := 1; i <= 8; i++ {
				s.observe(copyPart(i*100000), "00000031")
				// The seventh publication appeared after the relay cutoff despite a
				// source timestamp inside the requested window.
				delay := time.Duration(i) * 100 * time.Millisecond
				if i >= 7 {
					delay += time.Millisecond
				}
				s.recording.frames[i-1].seen = start.Add(delay)
			}
			r := copyRequest("finish", viewer)
			if tc.anchor != "" {
				r.Header.Set("X-iFruit-Anchor", tc.anchor)
			}
			if tc.span != "" {
				r.Header.Set("X-iFruit-Elapsed-Us", tc.span)
			}
			frames, code := c.command(r)
			if code != 200 || len(frames) != tc.want {
				t.Fatalf("got %d frames, code %d", len(frames), code)
			}
		})
	}
}

func TestCopyTailCannotExtendNegotiatedWindow(t *testing.T) {
	for _, seconds := range []int{30, 60} {
		end := int64(seconds) * 1_000_000
		seen := time.Now()
		rec := sourceRecording{seconds: seconds, frames: []sourcePicture{{seen: seen, stamp: end - 100_000}}}
		r := copyRequest("finish", strings.Repeat("a", 32))
		r.Header.Set("X-iFruit-Anchor", fmt.Sprint(end-100_000))
		r.Header.Set("X-iFruit-Elapsed-Us", "1500000")
		limit, cutoff := rec.tail(r, 0, end-50_000)
		if limit != end || cutoff.Sub(seen) != 1500*time.Millisecond {
			t.Fatalf("window %d limit %d cutoff %v", seconds, limit, cutoff)
		}
	}
}

// Exercise selection without an HTTP response writer.
func (c *cameraCopies) command(r *http.Request) ([][]byte, int) {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.commandLocked(r)
}
