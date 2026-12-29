// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"bytes"
	"encoding/binary"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func TestCameraCopyResume(t *testing.T) {
	const header = "X-iFruit-Clip-Resume"
	viewer := strings.Repeat("a", 32)
	for _, end := range []string{"retry", "release", "route", "disconnect"} {
		t.Run(end, func(t *testing.T) {
			var c cameraCopies
			s, detach := copyViewer(&c, viewer)
			s.observe(copyPart(0), "00000031")
			call := func(action, offset, route, id string, code int) *httptest.ResponseRecorder {
				t.Helper()
				r := copyRequest(action, viewer)
				r.Header.Set("X-iFruit-Route", route)
				r.Header.Set(clipHeader, strings.Repeat(id, 32))
				if offset != "" {
					r.Header.Set(header, offset)
				}
				w := httptest.NewRecorder()
				c.serve(w, r)
				if w.Code != code {
					t.Fatalf("%s offset %q got %d want %d", action, offset, w.Code, code)
				}
				return w
			}
			call("start", "", "00000031", "c", 204)
			for i := 100000; i <= 400000; i += 50000 {
				s.observe(copyPart(i), "00000031")
			}
			call("finish", "0", "00000031", "c", 409)
			first := call("finish", "ready", "00000031", "c", 200)
			if first.Header().Get(header) != "ready" || c.slots != 1 {
				t.Fatal("no retry offered")
			}
			s.observe(copyPart(450000), "00000031")
			switch end {
			case "release":
				call("cancel", "", "00000031", "c", 204)
			case "route":
				s.observe(copyPart(500000), "00000032")
			case "disconnect":
				detach()
			case "retry":
				call("start", "", "00000031", "d", 409)
				call("finish", "2", "00000031", "d", 409)
				call("finish", "2", "00000032", "c", 409)
				call("finish", "7", "00000031", "c", 409)
				call("finish", "ready", "00000031", "c", 409)
				call("finish", "", "00000031", "c", 409)
				again := call("finish", "2", "00000031", "c", 200)
				if again.Header().Get(header) != "2" || binary.BigEndian.Uint32(again.Body.Next(4)) != 5 {
					t.Fatal("offset not acknowledged")
				}
				first.Body.Next(4)
				for i := 0; i < 2; i++ {
					first.Body.Next(int(binary.BigEndian.Uint32(first.Body.Next(4))))
				}
				if !bytes.Equal(first.Body.Bytes(), again.Body.Bytes()) {
					t.Fatal("snapshot changed")
				}
			}
			call("finish", "3", "00000031", "c", 409)
			if c.slots != 0 {
				t.Fatal("leaked slot")
			}
			if end != "disconnect" {
				detach()
			}
		})
	}
}

func TestCameraCopyActiveWriter(t *testing.T) {
	for _, end := range []string{"cancel", "expire", "retry"} {
		t.Run(end, func(t *testing.T) {
			var c cameraCopies
			viewer := strings.Repeat("b", 32)
			s, detach := copyViewer(&c, viewer)
			defer detach()
			s.observe(copyPart(0), "00000031")
			if _, code := c.command(copyRequest("start", viewer)); code != 204 {
				t.Fatal(code)
			}
			for i := 100000; i <= 400000; i += 50000 {
				s.observe(copyPart(i), "00000031")
			}
			r := copyRequest("finish", viewer)
			r.Header.Set(resumeHeader, "ready")
			send, code := c.beginCopy(r)
			if code != 200 {
				t.Fatal(code)
			}
			switch end {
			case "expire":
				send.transfer.timer.Reset(time.Millisecond)
			case "cancel":
				if _, code := c.beginCopy(copyRequest("cancel", viewer)); code != 204 {
					t.Fatal(code)
				}
			case "retry":
				r.Header.Set(resumeHeader, "0")
				next, code := c.beginCopy(r)
				if code != 200 || !next.deadline.Equal(send.deadline) || len(next.frames) != len(send.frames) {
					t.Fatal(code)
				}
				if _, code := c.beginCopy(r); code != 409 {
					t.Fatal("multiple retries")
				}
				c.sentCopy(next)
			}
			select {
			case <-send.stop:
			case <-time.After(time.Second):
				t.Fatal("original writer not stopped")
			}
			c.mu.Lock()
			retained := c.slots == 1 && s.transfer == nil
			c.mu.Unlock()
			if !retained {
				t.Fatal("released memory budget before original writer exited")
			}
			c.sentCopy(send)
			if c.slots != 0 {
				t.Fatal("writer slot leak")
			}
		})
	}
}
