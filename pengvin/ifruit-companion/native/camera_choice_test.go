// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"context"
	"crypto/tls"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestAndroidPacingNegotiation(t *testing.T) {
	for _, trace := range []string{"0", "1"} {
		t.Run("trace="+trace, func(t *testing.T) {
			t.Setenv("IFRUIT_CAMERA_TRACE", trace)
			checkAndroidPacing(t, trace == "1")
		})
	}
}

func checkAndroidPacing(t *testing.T, trace bool) {
	const h = "X-iFruit-Camera-Pacing"
	game := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if len(r.Header.Values(h)) != 0 {
			t.Error("pacing preference forwarded to game")
		}
		w.Header().Set(h, "upstream")
		w.Header().Set("X-iFruit-Framing", "jpeg-v1")
		w.Write(timedPart(73, "00000031"))
	}))
	defer game.Close()
	s := &relay{public: "127.0.0.1:8768"}
	s.connect("tcp4", game.Listener.Addr().String())
	a := &androidRelay{parent: s, public: "127.0.0.1:53317", creds: credentials{"sample", "test"}}
	for _, tc := range []struct {
		pc, master, choice, want string
		web, untimed             bool
	}{
		{"", "", "", "standard", false, false},
		{"", "", "early", "early", false, false},
		{"", "", "", "standard", false, false},
		{"1", "", "standard", "standard", false, false},
		{"1", "", "", "early", false, false},
		{"1", "0", "early", "off", false, false},
		{"", "", "duplicate", "standard", false, false},
		{"", "", "unknown", "standard", false, false},
		{"", "", "early", "", true, false},
		{"", "", "early", "", false, true},
	} {
		t.Setenv("IFRUIT_CAMERA_GUARD", tc.pc)
		t.Setenv("IFRUIT_CAMERA_PACING", tc.master)
		req := httptest.NewRequest(http.MethodGet, "/stream", nil)
		req.TLS = new(tls.ConnectionState)
		req.Host = a.public
		req.Header.Set("Authorization", a.bearer())
		if !tc.untimed {
			req.Header.Set("X-iFruit-Camera-Timing", "1")
		}
		if tc.choice == "duplicate" {
			req.Header.Add(h, "early")
			req.Header.Add(h, "standard")
		} else if tc.choice != "" {
			req.Header.Set(h, tc.choice)
		}
		c := &client{secure: true}
		req = req.WithContext(context.WithValue(req.Context(), clientKey{}, c))
		w := httptest.NewRecorder()
		if tc.web {
			req.Host = s.public
			s.ServeHTTP(w, req)
		} else {
			a.ServeHTTP(w, req)
		}
		if w.Code != 200 || w.Header().Get(h) != tc.want || w.Body.Len() == 0 {
			t.Fatalf("%+v got %d pacing=%q", tc, w.Code, w.Header().Get(h))
		}
		if trace && !tc.untimed {
			reports := s.cameraReports.recent
			if len(reports) == 0 || reports[len(reports)-1].Guard != (tc.want == "early") {
				t.Fatalf("effective policy differs for %+v", tc)
			}
		}
	}
}

func TestDedicatedCameraFraming(t *testing.T) {
	part := timedPart(1, "00000031")
	game := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("X-iFruit-Framing", "jpeg-v1")
		w.(http.Flusher).Flush()
		w.Write(part)
	}))
	defer game.Close()
	s := &relay{public: "127.0.0.1:8768"}
	s.connect("tcp4", game.Listener.Addr().String())
	a := &androidRelay{parent: s, public: "127.0.0.1:53317", creds: credentials{"sample", "test"}}
	for _, tc := range []struct {
		mode                                           string
		keepAlive, untimed, otherAccept, web, identity bool
	}{
		{mode: "0", identity: true},
		{mode: "0", keepAlive: true},
		{mode: "0", untimed: true},
		{mode: "0", otherAccept: true},
		{mode: "0", web: true},
		{mode: "1"},
		{mode: ""},
		{mode: "invalid"},
	} {
		t.Setenv("IFRUIT_CAMERA_CHUNKED", tc.mode)
		req := httptest.NewRequest("GET", "/stream", nil)
		req.Host = a.public
		req.TLS = new(tls.ConnectionState)
		req.Close = !tc.keepAlive
		req.Header.Set("Authorization", a.bearer())
		if !tc.untimed {
			req.Header.Set("X-iFruit-Camera-Timing", "1")
		}
		if !tc.otherAccept {
			req.Header.Set("Accept", "multipart/x-mixed-replace")
		}
		req = req.WithContext(context.WithValue(req.Context(), clientKey{}, &client{secure: true}))
		w := httptest.NewRecorder()
		if tc.web {
			req.Host = s.public
			s.ServeHTTP(w, req)
		} else {
			a.ServeHTTP(w, req)
		}
		if w.Code != 200 || w.Body.String() != string(part) || (w.Header().Get("Transfer-Encoding") == "identity") != tc.identity {
			t.Fatalf("wrong stream or framing for %+v, code %d", tc, w.Code)
		}
	}
}
