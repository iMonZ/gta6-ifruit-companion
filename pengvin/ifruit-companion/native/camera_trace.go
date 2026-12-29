// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"bytes"
	"encoding/json"
	"net/http"
	"os"
	"strconv"
	"sync"
	"time"
)

// Keep only numerical publication stamps and fixed decision names. The
// reader and the HTTP writer may make decisions concurrently. Neither
// holds a lock during network I/O, JSON encoding or JPEG processing.
// Allow setup and Exit around a minute at 60 pictures per second.
// Only opt-in traces on secure connections allocate this ring.
const tracePictures = 80 * 60
const traceStreams = 8
const traceWrites = 512

// Relative to the same subscription clock as the queue decisions. A
// socket write can cover part of a JPEG or several records. Never infer
// picture boundaries from TLS write boundaries.
type slowWrite struct {
	Begin    int64 `json:"begin_us"`
	Duration int64 `json:"duration_us"`
	Bytes    int   `json:"bytes"`
}

type cameraDecision struct {
	At        int64  `json:"at_us"`
	Queued    int64  `json:"queued_us"`
	Published int64  `json:"published_us"`
	Action    string `json:"action"`
}

type decisionLog struct {
	mu         sync.Mutex
	count      int
	events     [tracePictures]cameraDecision
	writeCount int
	writes     [traceWrites]slowWrite
}

func (f *cameraFlow) decision(part []byte, action string, arrived time.Time) {
	if f.decisions != nil {
		f.decide(part, action, arrived, time.Now())
	}
}

func (f *cameraFlow) decide(part []byte, action string, arrived, now time.Time) {
	if f.decisions == nil || cameraRoute(part) == "" {
		return
	}
	_, jpeg, _ := bytes.Cut(part, []byte("\r\n\r\n"))
	stamp, err := strconv.ParseUint(string(jpeg[30:42]), 16, 48)
	if err != nil || stamp == 0 {
		return
	}
	d := f.decisions
	d.mu.Lock()
	d.events[d.count%tracePictures] = cameraDecision{
		Published: int64(stamp), Action: action, At: now.Sub(f.started).Microseconds(), Queued: now.Sub(arrived).Microseconds(),
	}
	d.count++
	d.mu.Unlock()
}

type cameraSummary struct {
	Writes        []slowWrite      `json:"slow_writes"`
	WritesOmitted int              `json:"writes_evicted"`
	Guard         bool             `json:"guard_enabled"`
	Guarded       int64            `json:"guarded_inputs"`
	Sequence      int64            `json:"sequence"`
	Adaptive      bool             `json:"adaptive"`
	Sharing       bool             `json:"sharing_enabled"`
	Shared        int64            `json:"shared_inputs"`
	Blocked       int64            `json:"writes_at_least_80ms"`
	Longest       int64            `json:"max_write_us"`
	Bytes         int64            `json:"socket_bytes"`
	Omitted       int              `json:"evicted"`
	Events        []cameraDecision `json:"decisions"`
}

type cameraReports struct {
	mu       sync.Mutex
	sequence int64
	recent   []cameraSummary
}

func (h *cameraReports) finish(f *cameraFlow) {
	d := f.decisions
	if d == nil {
		return
	}
	report := cameraSummary{Guard: f.guard != nil, Guarded: f.guarded.Load(), Adaptive: f.adaptive, Sharing: f.pool != nil, Shared: f.shared.Load(),
		Blocked: f.blocked.Load(), Longest: f.maxWriteUs.Load(), Bytes: f.bytes.Load()}
	d.mu.Lock()
	report.Omitted = max(0, d.count-tracePictures)
	report.Events = make([]cameraDecision, d.count-report.Omitted)
	for i := range report.Events {
		report.Events[i] = d.events[(report.Omitted+i)%tracePictures]
	}
	report.WritesOmitted = max(0, d.writeCount-traceWrites)
	report.Writes = make([]slowWrite, d.writeCount-report.WritesOmitted)
	for i := range report.Writes {
		report.Writes[i] = d.writes[(report.WritesOmitted+i)%traceWrites]
	}
	d.mu.Unlock()

	h.mu.Lock()
	defer h.mu.Unlock()
	h.sequence++
	report.Sequence = h.sequence
	if len(h.recent) == traceStreams {
		copy(h.recent, h.recent[1:])
		h.recent = h.recent[:traceStreams-1]
	}
	h.recent = append(h.recent, report)
}

// Called only after the loopback setup handler checks Host, Origin and
// the setup header. Completed reports are immutable and scoped to one relay.
func (h *cameraReports) serve(w http.ResponseWriter, r *http.Request) {
	if os.Getenv("IFRUIT_CAMERA_TRACE") != "1" {
		http.NotFound(w, r)
		return
	}
	h.mu.Lock()
	reports := append([]cameraSummary{}, h.recent...)
	h.mu.Unlock()
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(reports)
}
