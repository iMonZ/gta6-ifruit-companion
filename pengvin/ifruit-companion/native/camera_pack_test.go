// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"bytes"
	"context"
	"crypto/tls"
	"encoding/binary"
	"fmt"
	"net/http"
	"net/http/httptest"
	"testing"
)

func packTestPart(runs int) []byte {
	_, body, _ := bytes.Cut(timedPart(73, "00000031"), []byte("\r\n\r\n"))
	data := bytes.Clone(body[:42])
	for i := 0; i < runs; i++ {
		data = append(data, 0xff, byte(i+1))
		data = append(data, make([]byte, 400+i)...)
	}
	data = append(data, body[42:]...)
	return []byte(fmt.Sprintf("--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n%s", len(data)-2, data))
}

func TestPackCamera(t *testing.T) {
	for _, n := range []int{1, 2, 16, 17, 40} {
		part := packTestPart(n)
		before := bytes.Clone(part)
		wire := packCamera(part)
		if !bytes.Equal(part, before) || len(wire) > len(part)-256 {
			t.Fatal("changed source or no savings")
		}
		h, b, _ := bytes.Cut(wire, []byte("\r\n\r\n"))
		if string(h) != fmt.Sprintf("%s%d", packedPrefix, len(b)-2) {
			t.Fatal("length")
		}
		size := int(binary.BigEndian.Uint32(b))
		count := int(b[4])
		if count != min(16, n) {
			t.Fatal("run limit")
		}
		b = b[5:]
		var result []byte
		for i := 0; i < count; i++ {
			literals := int(binary.BigEndian.Uint32(b))
			zeros := int(binary.BigEndian.Uint32(b[4:]))
			result = append(result, b[8:8+literals]...)
			result = append(result, make([]byte, zeros)...)
			b = b[8+literals:]
		}
		result = append(result, b...)
		_, orig, _ := bytes.Cut(before, []byte("\r\n\r\n"))
		if size != len(result)-2 || !bytes.Equal(orig, result) {
			t.Fatal("original not reconstructed")
		}
	}
	part := packTestPart(2)
	for _, bad := range [][]byte{nil, testPart(9), timedPart(1, "00000031"), bytes.ReplaceAll(part, []byte("IFTS1:"), []byte("OTHER:")), part[:len(part)-1], packTestPart(250)} {
		if !bytes.Equal(packCamera(bad), bad) {
			t.Fatal("packed an ineligible frame")
		}
	}
}

func TestCameraPackNegotiation(t *testing.T) {
	part := packTestPart(2)
	game := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get(cameraPackHeader) != "" {
			t.Error("forwarded relay option")
		}
		if r.Header.Get("X-Test-Length") == "fixed" {
			w.Header().Set("Content-Length", fmt.Sprint(len(part)))
		}
		w.Header().Set(cameraPackHeader, cameraPackVersion)
		w.Header().Set("X-iFruit-Framing", "jpeg-v1")
		w.(http.Flusher).Flush()
		w.Write(part)
		w.(http.Flusher).Flush()
	}))
	defer game.Close()
	s := &relay{public: "127.0.0.1:8768"}
	s.connect("tcp4", game.Listener.Addr().String())
	a := &androidRelay{parent: s, public: "127.0.0.1:53317", creds: credentials{"sample", "test"}}
	for _, mode := range []string{"enabled", "default", "fixed", "no-offer", "duplicate", "old", "disabled", "web", "untimed", "insecure", "persistent", "pacing-off"} {
		t.Run(mode, func(t *testing.T) {
			t.Setenv("IFRUIT_CAMERA_PACK", "1")
			if mode == "default" {
				t.Setenv("IFRUIT_CAMERA_PACK", "")
			}
			if mode == "disabled" {
				t.Setenv("IFRUIT_CAMERA_PACK", "0")
			}
			if mode == "pacing-off" {
				t.Setenv("IFRUIT_CAMERA_PACING", "0")
				t.Setenv("IFRUIT_CAMERA_TRACE", "0")
			}
			req := httptest.NewRequest("GET", "/stream", nil)
			if mode == "fixed" {
				req.Header.Set("X-Test-Length", "fixed")
			}
			req.Host = a.public
			req.TLS = new(tls.ConnectionState)
			req.Close = mode != "persistent"
			req.Header.Set("Authorization", a.bearer())
			req.Header.Set("Accept", "multipart/x-mixed-replace")
			if mode != "untimed" {
				req.Header.Set("X-iFruit-Camera-Timing", "1")
			}
			if mode != "no-offer" {
				req.Header.Set(cameraPackHeader, cameraPackVersion)
			}
			if mode == "duplicate" {
				req.Header.Add(cameraPackHeader, cameraPackVersion)
			}
			if mode == "old" {
				req.Header.Set(cameraPackHeader, "zeros-v0")
			}
			req = req.WithContext(context.WithValue(req.Context(), clientKey{}, &client{secure: mode != "insecure"}))
			w := httptest.NewRecorder()
			if mode == "web" {
				req.Host = s.public
				s.ServeHTTP(w, req)
			} else {
				a.ServeHTTP(w, req)
			}
			expected := part
			header := ""
			if mode == "enabled" || mode == "pacing-off" {
				expected = packCamera(part)
				header = cameraPackVersion
			}
			if w.Code != 200 || !bytes.Equal(w.Body.Bytes(), expected) || w.Header().Get(cameraPackHeader) != header {
				t.Fatalf("wrong negotiation %d %q, %d bytes", w.Code, w.Header().Get(cameraPackHeader), w.Body.Len())
			}
		})
	}
}
