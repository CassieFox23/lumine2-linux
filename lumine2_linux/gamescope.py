"""Run a game inside a headless gamescope we own, and control only that game.

Safety: input may only go to the Xwayland display this gamescope reports in its
own log, and only if an Xwayland of this same gamescope serves it. The desktop's
display can never qualify.
"""
import json
import mmap
import os
import re
import signal
import struct
import subprocess
import time
from pathlib import Path

X11_DIR = Path("/tmp/.X11-unix")
_DISPLAY_RE = re.compile(r"Starting Xwayland on (:\d+)")


def _children(pid):
    out = []
    for task in Path(f"/proc/{pid}/task").glob("*"):
        try:
            out += [int(c) for c in (task / "children").read_text().split()]
        except OSError:
            pass
    return out


def _descendants(pid):
    seen, todo = [], [pid]
    while todo:
        p = todo.pop()
        for c in _children(p):
            if c not in seen:
                seen.append(c)
                todo.append(c)
    return seen


def _cmd(pid):
    try:
        return Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace").strip()
    except OSError:
        return ""


def _env(pid):
    try:
        raw = Path(f"/proc/{pid}/environ").read_bytes().split(b"\0")
    except OSError:
        return {}
    return dict(kv.decode(errors="replace").split("=", 1) for kv in raw if b"=" in kv)


class Gamescope:
    def __init__(self, cmd, cwd, width, height, log_path, env=None, timeshim=None):
        """`timeshim` is (shim .so path, offset file path): the game alone gets the shim
        preloaded, and pause/resume keep the file's frozen-nanoseconds total current."""
        self.log_path = Path(log_path)
        self.frozen_ns, self.paused_at, self._shm = 0, None, None
        if timeshim:
            so, offset_file = timeshim
            Path(offset_file).write_bytes(struct.pack("<q", 0))
            fd = os.open(offset_file, os.O_RDWR)
            self._shm = mmap.mmap(fd, 8)
            os.close(fd)
            cmd = ["env", f"LD_PRELOAD={so}", f"LUMINE_TIMESHIM={offset_file}", *cmd]
        self.proc = subprocess.Popen(
            ["gamescope", "--backend", "headless", "-w", str(width), "-h", str(height),
             "-W", str(width), "-H", str(height), "--", *cmd],
            cwd=cwd, env={**os.environ, **(env or {})}, stdout=open(self.log_path, "w"),
            stderr=subprocess.STDOUT, start_new_session=True)
        self.display = None
        self.node_serial = None
        self.paused = False

    def wait_ready(self, timeout=60):
        end = time.time() + timeout
        while time.time() < end:
            if self.proc.poll() is not None:
                raise RuntimeError(f"gamescope exited early, see {self.log_path}")
            if self.display is None:
                m = _DISPLAY_RE.search(self.log_path.read_text(errors="replace"))
                if m:
                    self.display = m.group(1)
            if self.display and self.node_serial is None:
                self.node_serial = self._find_node()
            if self.display and self.node_serial and self.game_pids():
                return
            time.sleep(0.25)
        raise RuntimeError("gamescope did not report a display, a PipeWire node and a game process in time")

    def display_name(self):
        """The display only if an Xwayland started by this gamescope is serving it.

        Gamescope's Xwayland is double-forked away from it, so ownership is read from
        GAMESCOPE_LIMITER_FILE, a per-instance path gamescope puts in the environment
        of both its Xwayland and its child; the desktop's Xwayland has none."""
        mine = {_env(p).get("GAMESCOPE_LIMITER_FILE") for p in _descendants(self.proc.pid)} - {None}
        ours = False
        for proc in Path("/proc").iterdir():
            if proc.name.isdigit():
                argv = _cmd(int(proc.name)).split()
                if argv[:1] and argv[0].endswith("Xwayland") and argv[1:2] == [self.display]:
                    ours = ours or _env(int(proc.name)).get("GAMESCOPE_LIMITER_FILE") in mine
        if self.display in (":0", ":1") or not mine or not ours:
            raise RuntimeError(f"refusing display {self.display}: no Xwayland of this gamescope serves it")
        return self.display

    def _find_node(self):
        try:
            objs = json.loads(subprocess.run(["pw-dump"], capture_output=True, text=True, timeout=10).stdout)
        except (subprocess.SubprocessError, json.JSONDecodeError):
            return None
        mine = set(_descendants(self.proc.pid)) | {self.proc.pid}
        best = None
        for o in objs:
            props = ((o.get("info") or {}).get("props") or {})
            if props.get("node.name") != "gamescope" or props.get("media.class") != "Video/Source":
                continue
            pid = props.get("application.process.id")
            if pid is not None and int(pid) not in mine:
                continue
            serial = props.get("object.serial")
            if serial is not None and (best is None or int(serial) > best):
                best = int(serial)
        return best

    def game_pids(self):
        pids = []
        for p in _descendants(self.proc.pid):
            c = _cmd(p)
            if not c or c.startswith(("Xwayland", "gamescope", "/usr/bin/Xwayland", "/usr/bin/gamescope")):
                continue
            pids.append(p)
        return pids

    def pause(self):
        self.paused_at = time.monotonic_ns()
        for p in self.game_pids():
            try:
                os.kill(p, signal.SIGSTOP)
            except ProcessLookupError:
                pass
        self.paused = True

    def resume(self):
        if self.paused_at is not None and self._shm is not None:
            self.frozen_ns += time.monotonic_ns() - self.paused_at
            struct.pack_into("<q", self._shm, 0, self.frozen_ns)
        self.paused_at = None
        for p in self.game_pids():
            try:
                os.kill(p, signal.SIGCONT)
            except ProcessLookupError:
                pass
        self.paused = False

    def mute_game_audio(self):
        """Mute the game's own audio streams (not the whole PC)."""
        pids = {str(p) for p in self.game_pids()}
        try:
            out = subprocess.run(["pactl", "-f", "json", "list", "sink-inputs"], capture_output=True,
                                 text=True, timeout=5).stdout
            for si in json.loads(out or "[]"):
                pid = str((si.get("properties") or {}).get("application.process.id", ""))
                if pid in pids and not si.get("mute"):
                    subprocess.run(["pactl", "set-sink-input-mute", str(si["index"]), "1"], timeout=5)
        except (subprocess.SubprocessError, json.JSONDecodeError, KeyError):
            pass

    def stop(self):
        if self.paused:
            self.resume()
        if self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGTERM)
            try:
                self.proc.wait(15)
            except subprocess.TimeoutExpired:
                os.killpg(self.proc.pid, signal.SIGKILL)
