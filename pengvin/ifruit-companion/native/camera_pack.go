// SPDX-License-Identifier: GPL-3.0-or-later
package main

import (
	"bytes"
	"encoding/binary"
	"strconv"
)

const cameraPackHeader = "X-iFruit-Camera-Pack"
const cameraPackVersion = "zeros-v1"
const packedPrefix = "--frame\r\nContent-Type: application/x-ifruit-zeros-v1\r\nContent-Length: "

// The flat control area of a camera JPEG often contains long zero runs.
// Work only on the selected part. Never modify the original, which may
// still belong to the PC copy or to a diagnostic reader.
func packCamera(part []byte) []byte {
	if cameraRoute(part) == "" {
		return part
	}
	_, body, _ := bytes.Cut(part, []byte("\r\n\r\n"))
	jpeg := body[:len(body)-2]
	if !bytes.HasSuffix(jpeg, []byte("\xff\xd9")) {
		return part
	}
	var runs [16]struct{ start, end int }
	count, removed := 0, 0
	var zeros [64]byte
	for pos := 42; count < len(runs); {
		index := bytes.Index(jpeg[pos:], zeros[:])
		if index < 0 {
			break
		}
		start := pos + index
		pos = start + len(zeros)
		for pos < len(jpeg) && jpeg[pos] == 0 {
			pos++
		}
		runs[count].start, runs[count].end = start, pos
		count++
		removed += pos - start
	}
	// Big endian original size, run count, then (literal size, zero
	// count, literal bytes) per run. The remaining bytes are literal.
	n := 5 + count*8 + len(jpeg) - removed
	if n+len(packedPrefix)+12+256 > len(part) {
		return part
	}
	out := make([]byte, 0, n+len(packedPrefix)+12)
	out = append(out, packedPrefix...)
	out = strconv.AppendInt(out, int64(n), 10)
	out = append(out, "\r\n\r\n"...)
	out = binary.BigEndian.AppendUint32(out, uint32(len(jpeg)))
	out = append(out, byte(count))
	last := 0
	for _, run := range runs[:count] {
		out = binary.BigEndian.AppendUint32(out, uint32(run.start-last))
		out = binary.BigEndian.AppendUint32(out, uint32(run.end-run.start))
		out = append(out, jpeg[last:run.start]...)
		last = run.end
	}
	out = append(out, jpeg[last:]...)
	return append(out, '\r', '\n')
}
