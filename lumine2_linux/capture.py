"""Grab frames from gamescope's PipeWire node with GStreamer, keep the newest."""
import io
import subprocess
import threading
import time

from PIL import Image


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
                with self.lock:
                    self.frame, self.stamp = bytes(buf), time.monotonic()
                    self.count += 1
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

    def latest_image(self):
        with self.lock:
            data = self.frame
        return Image.frombytes("RGB", (self.w, self.h), data)

    def latest_jpeg(self, quality=95):
        buf = io.BytesIO()
        self.latest_image().save(buf, "JPEG", quality=quality)
        return buf.getvalue()

    def stop(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
