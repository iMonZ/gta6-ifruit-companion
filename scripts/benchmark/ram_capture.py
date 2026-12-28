"""RAM-only timing workspace and bounded clock-strip recorder for Linux."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

# 570x240 RGB crop of the game, with the replay timestamp in its middle.
WIDTH, HEIGHT = 570, 240
TOP, BOTTOM = 60, 190
STRIDE = WIDTH * 3
FRAME_BYTES = (BOTTOM - TOP) * STRIDE
MAX_FRAMES = 6000


def require_tmpfs(path):
    path = Path(path).resolve(strict=True)
    kind = subprocess.check_output(
        ["findmnt", "-n", "-o", "FSTYPE", "-T", str(path)], text=True
    ).strip()
    if kind != "tmpfs":
        raise RuntimeError(f"Expected tmpfs at {path}, got {kind}")
    return path


def create_session(base="/dev/shm"):
    root = Path(tempfile.mkdtemp(prefix="ifruit-ram.", dir=require_tmpfs(base)))
    for child in ("metrics", "net"):
        (root / child).mkdir(mode=0o700)
    return root


def session():
    root = require_tmpfs(os.environ["BENCH_TMPFS"])
    st = root.stat()
    if st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise PermissionError("Expected a private, user-owned benchmark directory")
    return root


def trial(name):
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", name):
        raise ValueError("Invalid trial name")
    root = session()
    directory = root / "metrics"
    if directory.is_symlink() or directory.resolve(strict=True).parent != root:
        raise ValueError("Invalid metrics path")
    if shutil.disk_usage(root).free < MAX_FRAMES * FRAME_BYTES + 128 * 1024**2:
        raise OSError("Insufficient space for one bounded trial on tmpfs")
    path = directory / name
    path.mkdir(mode=0o700)
    return path


def record_strip(stream, ppm):
    if stream.tell() >= MAX_FRAMES * FRAME_BYTES:
        raise BufferError("Trial exceeds clock strip recording limit")
    start = len(ppm) - HEIGHT * STRIDE
    if start <= 0 or ppm[:start].split() != [b"P6", b"570", b"240", b"255"]:
        raise ValueError("Expected the 570x240 RGB game crop")
    stream.write(memoryview(ppm)[start + TOP * STRIDE : start + BOTTOM * STRIDE])


if __name__ == "__main__":
    print(create_session())
