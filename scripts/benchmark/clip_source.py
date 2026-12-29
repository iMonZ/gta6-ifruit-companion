"""Replay 300 game pictures at a fixed rate, optionally releasing six at a time.

This is a synthetic loopback game endpoint for the native relay. Supply a private
test config and a square MP4 or numbered native JPEGs. Never use a live game
config or a public listener.
"""
import argparse
import io
import json
import re
import socket
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image


def pictures(path):
    cmd = ["ffmpeg", "-v", "error", "-threads", "2", "-i", path, "-an", "-vf",
           "scale=512:512", "-frames:v", "300", "-enc_time_base", "demux", "-fps_mode", "passthrough",
           "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as decoder:
        for _ in range(300):
            pixels = decoder.stdout.read(512 * 512 * 3)
            if len(pixels) != 512 * 512 * 3:
                raise ValueError("Supply at least 300 game frames")
            image = Image.new("RGB", (512, 1024), "#ff00ff")
            image.paste(Image.frombytes("RGB", (512, 512), pixels))
            jpeg = io.BytesIO()
            image.save(jpeg, format="JPEG", quality=78)
            yield jpeg.getvalue()[2:]
        if decoder.wait():
            raise RuntimeError("Failed to decode clip")


def native_pictures(folder):
    """Replay an uninterrupted set of timed camera JPEGs without transcoding."""
    route = None
    previous = -1
    for index in range(300):
        path = folder / f"{index:03d}.jpg"
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 4 << 20:
            raise ValueError(f"Missing or invalid camera frame {index}")
        data = path.read_bytes()
        header = re.match(rb"\xff\xd8\xff\xef\x00\x10IFRT1:([0-9A-F]{8})"
                          rb"\xff\xef\x00\x14IFTS1:([0-9A-F]{12})\xff", data)
        if not header or not data.endswith(b"\xff\xd9"):
            raise ValueError(f"Expected a timed JPEG at frame {index}")
        current, stamp = (int(value, 16) for value in header.groups())
        if not current or (route is not None and current != route) or stamp <= previous:
            raise ValueError(f"Camera route or timestamp changed at frame {index}")
        with Image.open(io.BytesIO(data)) as frame:
            if frame.format != "JPEG" or frame.size != (512, 1024):
                raise ValueError(f"Unexpected camera canvas at frame {index}")
            frame.load()
        route, previous = current, stamp
        # part() inserts SOI, fixture route and scheduled publication time.
        yield data[42:]


def part(jpeg, us):
    markers = b"\xff\xd8\xff\xef\x00\x10IFRT1:00000031\xff\xef\x00\x14IFTS1:%012X" % us
    return (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n"
            % (len(markers) + len(jpeg)) + markers + jpeg + b"\r\n")


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.headers.get("Authorization") != self.server.auth:
            self.send_error(401)
            return
        path = self.path.split("?")[0]
        if path == "/internal/android":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"0")
        elif path == "/stream":
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.send_header("X-iFruit-Framing", "jpeg-v1")
            self.end_headers()
            self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            start = time.monotonic()
            origin = int(start * 1_000_000) if self.server.host_clock else 0
            index = 0
            try:
                while True:
                    batch = 6 if self.server.burst.exists() else 1
                    deadline = start + (index + batch - 1) / self.server.fps
                    time.sleep(max(0, deadline - time.monotonic()))
                    self.wfile.write(b"".join(part(self.server.images[i % 300], origin + i * 1_000_000 // self.server.fps)
                                              for i in range(index, index + batch)))
                    index += batch
            except (BrokenPipeError, ConnectionResetError):
                pass
        elif path in ("/api/status", "/api/lock", "/api/unlock", "/api/look"):
            status = dict(ok=True, game_hooked=True, unlocked=True, batch_input=True, phone_visible=True,
                          viewer=True, camera=True, touch=True, ws=False, header_auth=True,
                          frame_routes=True, scoped_input=True, route_id=49)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(status).encode())
        else:
            self.send_error(404)

    do_POST = do_GET


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clip", type=Path)
    parser.add_argument("config", type=Path)
    parser.add_argument("--native", action="store_true",
                        help="read 000.jpg through 299.jpg from a timed camera folder")
    parser.add_argument("--burst", type=Path, default=Path("burst"))
    parser.add_argument("--port", type=int, default=28768)
    parser.add_argument("--host-clock", action="store_true",
                        help="stamp replay deadlines in desktop monotonic microseconds")
    parser.add_argument("--fps", type=int, default=25, help="publication rate from 1 to 60")
    args = parser.parse_args()
    if not 1 <= args.fps <= 60:
        parser.error("--fps must be between 1 and 60")
    creds = json.loads(args.config.read_text())
    with ThreadingHTTPServer(("127.0.0.1", args.port), Fixture) as game:
        game.fps = args.fps
        game.host_clock = args.host_clock
        game.auth = "Bearer " + creds["token"] + ":" + creds["pin"]
        game.images = list(native_pictures(args.clip) if args.native else pictures(args.clip))
        game.burst = args.burst
        print("300 frames ready", flush=True)
        game.serve_forever()
