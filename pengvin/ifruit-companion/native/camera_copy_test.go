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
		s.observe(copyPart(i*50000), route)
	}
	if c.slots != 0 || s.recording != nil {
		t.Fatal("overflow persisted")
	}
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
