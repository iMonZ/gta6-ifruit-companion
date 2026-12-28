// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"bytes"
	"fmt"
	"io"
	"testing"
	"time"
)

func testPart(n int) []byte {
	data := fmt.Sprintf("jpeg-%06d", n)
	return []byte(fmt.Sprintf("--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n%s\r\n", len(data), data))
}

func TestSlowViewerGetsNewestCompletePart(t *testing.T) {
	r, w := io.Pipe()
	stream := latestStream(r, false)
	defer stream.Close()
	defer w.Close()
	go func() { _, _ = w.Write(testPart(1)) }()
	// Start delivering a frame. The next one must not overwrite the part in flight.
	first := make([]byte, 9)
	if _, err := io.ReadFull(stream, first); err != nil {
		t.Fatal(err)
	}
	go func() {
		for i := 2; i <= 120; i++ {
			if _, err := w.Write(testPart(i)); err != nil {
				return
			}
		}
		w.Close()
	}()
	select {
	case <-stream.done:
	case <-time.After(2 * time.Second):
		t.Fatal("a slow receiver blocked capture")
	}
	rest, err := io.ReadAll(stream)
	if err != nil || !bytes.Equal(append(first, rest...), append(testPart(1), testPart(120)...)) {
		t.Fatal("torn or queued old frames", err, len(rest))
	}
}

func TestStreamCloseCancelsIdleRead(t *testing.T) {
	r, w := io.Pipe()
	defer w.Close()
	stream := latestStream(r, false)
	stream.Close()
	select {
	case <-stream.done:
	case <-time.After(time.Second):
		t.Fatal("idle read leaked")
	}
}

func TestStreamRejectsTruncatedOrOversizePart(t *testing.T) {
	for _, bad := range [][]byte{testPart(1)[:60], bytes.Replace(testPart(1), []byte("11\r\n"), []byte("99999999\r\n"), 1)} {
		s := latestStream(io.NopCloser(bytes.NewReader(bad)), false)
		if b, err := io.ReadAll(s); err == nil || len(b) > 0 {
			t.Fatal("forwarded invalid frame", err, len(b))
		}
		s.Close()
	}
}

func timedPart(n int, route string) []byte {
	data := fmt.Sprintf("\xff\xd8\xff\xef\x00\x10IFRT1:%s\xff\xef\x00\x14IFTS1:%012X\xff\xd9", route, n)
	return []byte(fmt.Sprintf("--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n%s\r\n", len(data), data))
}

func TestTimedCameraBurst(t *testing.T) {
	const route = "00000031"
	var batch []byte
	for n := 0; n < 10; n++ {
		batch = append(batch, timedPart(n, route)...)
	}
	for _, tc := range []struct {
		name    string
		enabled bool
		end     []byte
		want    int
	}{
		{"preview only", false, nil, 1},
		{"bounded", true, nil, maxBurst},
		{"new route", true, timedPart(10, "00000032"), 1},
		{"home", true, testPart(11), 1},
	} {
		t.Run(tc.name, func(t *testing.T) {
			stream := latestStream(io.NopCloser(bytes.NewReader(append(batch, tc.end...))), tc.enabled)
			defer stream.Close()
			<-stream.done
			if len(stream.pending) != tc.want {
				t.Fatalf("got %d pending", len(stream.pending))
			}
			for i := 0; i < tc.want; i++ {
				item := <-stream.pending
				want := tc.end
				if want == nil {
					want = timedPart(10-tc.want+i, route)
				}
				if !bytes.Equal(item.part, want) {
					t.Fatal("wrong burst ordering")
				}
			}
		})
	}
}

func TestSlowCameraViewerDropsExpiredBurst(t *testing.T) {
	stream := &videoBody{pending: make(chan picture, maxBurst), err: io.EOF}
	for i := 1; i <= maxBurst; i++ {
		stream.pending <- picture{testPart(i), time.Now().Add(-time.Second)}
	}
	close(stream.pending)
	got, err := io.ReadAll(stream)
	if err != nil || !bytes.Equal(got, testPart(maxBurst)) {
		t.Fatal("retained stale burst", err)
	}
}
