"""Grab frames from gamescope's PipeWire node with GStreamer, keep the newest."""
import io
import subprocess
import threading
import time
from collections import deque

from PIL import Image, ImageDraw

# A plain arrow pointer, tip at (0, 0), sized for a 720p frame.
_ARROW = [(0, 0), (0, 17), (4, 13), (7, 20), (10, 19), (7, 12), (12, 12)]


class Capture:
    def __init__(self, node_serial, width, height, fps=15):
        self.w, self.h = width, height
        self.size = width * height * 3
        self.proc = subprocess.Popen(
            ["gst-launch-1.0", "-q", "pipewiresrc", f"path={node_serial}", "always-copy=true", "!",
             "videoconvert", "!", "videoscale", "!",
             f"video/x-raw,format=RGB,width={width},height={height}", "!", "fdsink", "fd=1", "sync=false"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
        self.lock = threading.Lock()
        self.frame, self.stamp, self.count = None, 0.0, 0
        self.last_change = 0.0
        self.arrivals = deque(maxlen=512)  # (monotonic time, bytes differ from the previous frame)
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        buf = bytearray()
        out = self.proc.stdout
        while True:
            chunk = out.read(self.size - len(buf))
            if not chunk:
                return
            buf += chunk
            if len(buf) == self.size:
                now = time.monotonic()
                data = bytes(buf)
                with self.lock:
                    changed = data != self.frame
                    self.frame, self.stamp = data, now
                    if changed:
                        self.last_change = now
                    self.count += 1
                    self.arrivals.append((now, changed))
                buf = bytearray()

    def wait_first(self, timeout=30):
        end = time.time() + timeout
        while time.time() < end:
            if self.frame is not None:
                return
            if self.proc.poll() is not None:
                raise RuntimeError("frame capture exited")
            time.sleep(0.1)
        raise RuntimeError("no frames from gamescope's PipeWire node")

    def wait_settled(self, since, quiet=0.035, timeout=0.12):
        """Wait until no frame has arrived for `quiet` s, counting from `since` (the pause,
        monotonic s), at most `timeout` s past it. Gamescope streams at 60 fps while the game
        runs and stops within ~22 ms of a SIGSTOP (tools/settleprobe.py, 7 Dec)."""
        end = since + timeout
        while True:
            now = time.monotonic()
            if now - max(self.stamp, since) >= quiet or now >= end:
                return
            time.sleep(0.003)

    def latest_image(self):
        with self.lock:
            data = self.frame
        return Image.frombytes("RGB", (self.w, self.h), data)

    def latest_jpeg(self, quality=95, cursor=None, game_size=None):
        """JPEG of the newest frame; `cursor` (x, y in game pixels) draws a pointer on it,
        since gamescope's stream leaves the cursor out and the model was trained with one."""
        im = self.latest_image()
        if cursor and game_size:
            sx, sy = self.w / game_size[0], self.h / game_size[1]
            k = self.h / 720
            x, y = cursor[0] * sx, cursor[1] * sy
            pts = [(x + px * k, y + py * k) for px, py in _ARROW]
            ImageDraw.Draw(im).polygon(pts, fill=(255, 255, 255), outline=(0, 0, 0), width=max(1, round(k)))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=quality)
        return buf.getvalue()

    def stop(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
