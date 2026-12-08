"""Play a game with Lumine 2 on Linux: headless gamescope, PipeWire frames,
XTest input into that gamescope only, and a llama-server for the model.

With --step (the default) the game is frozen while the model thinks and runs
for exactly one 200 ms action between frames, so a slow GPU plays in slow motion
instead of acting on stale frames.
"""
import argparse
import json
import os
import select
import shlex
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .capture import Capture
from .gamescope import Gamescope
from .model import LumineClient, build_system_prompt
from .xtest import XInput

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache"))) / "lumine2-linux"
CHUNK_S = 0.2 / 6


def home_tilde(args):
    home = os.path.expanduser("~")
    return {k: "~" + v[len(home):] if isinstance(v, str) and (v == home or v.startswith(home + "/")) else v
            for k, v in args.items()}


def build_timeshim():
    src, so = ROOT / "shim" / "timeshim.c", ROOT / "build" / "timeshim.so"
    if not so.exists() or so.stat().st_mtime < src.stat().st_mtime:
        so.parent.mkdir(exist_ok=True)
        subprocess.run(["gcc", "-shared", "-fPIC", "-O2", "-o", str(so), str(src), "-ldl"], check=True)
    return so


def parse_args(argv=None):
    p = argparse.ArgumentParser(prog="lumine2-linux", description=__doc__.split("\n")[0])
    p.add_argument("--game", required=True, help="prompt name in prompts/, e.g. vampire_survivors_en")
    p.add_argument("--cmd", required=True, help="game command line, run inside gamescope")
    p.add_argument("--cwd", default=None, help="working folder for the game command")
    p.add_argument("--env", action="append", default=[], help="KEY=VALUE for the game, repeatable")
    p.add_argument("--instruction", default="Survive as long as possible")
    p.add_argument("--mode", choices=["instant", "reasoning"], default="instant")
    p.add_argument("--game-size", default="1920x1080", help="gamescope render size (the model card asks for 1080p)")
    p.add_argument("--frame-size", default="960x540", help="size of frames sent to the model")
    p.add_argument("--window", type=int, default=24, help="recent frames kept before a sawtooth reset")
    p.add_argument("--force-thought", action="store_true",
                   help="when the window is full, force a thought instead of a silent reset (upstream SASH)")
    p.add_argument("--think-first", action="store_true", help="force a thought on the first step, to plan from the start")
    p.add_argument("--rounds", type=int, default=4, help="thought rounds kept in context (upstream keeps 15)")
    p.add_argument("--rounds-drop-to", type=int, default=None,
                   help="past --rounds, keep only this many newest rounds (default: slide one at a time)")
    p.add_argument("--max-steps", type=int, default=300)
    p.add_argument("--repeat", default="1",
                   help="200 ms slots per model look: 2 holds each move's last keys one slot longer; "
                        "'auto' adds the slot only on overlapped steps whose held keys repeat")
    p.add_argument("--overlap", action="store_true",
                   help="while the model reads a frame, play the previous action if it is plain held "
                        "movement (see --hold-keys); menus, clicks and presses stay sequential")
    p.add_argument("--hold-keys", default="W,A,S,D,Up,Down,Left,Right",
                   help="keys that count as continuous movement for --overlap and --repeat auto")
    p.add_argument("--startup-wait", type=float, default=20.0, help="seconds to let the game boot before step 1")
    p.add_argument("--start-keys", default="",
                   help="comma-separated keys pressed once each after the boot wait, before step 1 "
                        "(e.g. Space to pass a start screen the model waits on)")
    p.add_argument("--realtime", action="store_true", help="don't freeze the game between steps")
    p.add_argument("--no-timeshim", action="store_true",
                   help="don't hide frozen time from the game (it may then jump ahead on each resume)")
    p.add_argument("--server-url", default=None, help="use an already running llama-server")
    p.add_argument("--server-bin", default=os.path.expanduser("~/code/llama.cpp/build/bin/llama-server"))
    p.add_argument("--model", default=os.path.expanduser("~/models/lumine2/Lumine2-EN.i1-Q4_K_M.gguf"))
    p.add_argument("--mmproj", default=os.path.expanduser("~/models/lumine2/Lumine2-EN.mmproj-f16.gguf"))
    p.add_argument("--port", type=int, default=18095)
    p.add_argument("--server-extra", default="", help="extra llama-server arguments, e.g. '--ctx-checkpoints 96'")
    p.add_argument("--keep-llama-swap", action="store_true", help="don't pause llama-swap during the run")
    p.add_argument("--no-mute", action="store_true", help="leave the game's sound on")
    p.add_argument("--runs-dir", default=str(ROOT / "runs"))
    return p.parse_args(argv)


def wh(s):
    w, h = s.lower().split("x")
    return int(w), int(h)


class StopSwitch:
    """Ctrl+F12 on any keyboard, a stop file, or SIGINT/SIGTERM."""

    def __init__(self, stop_file):
        self.event = threading.Event()
        self.stop_file = Path(stop_file)
        self.stop_file.unlink(missing_ok=True)
        signal.signal(signal.SIGINT, lambda *_: self.event.set())
        signal.signal(signal.SIGTERM, lambda *_: self.event.set())
        threading.Thread(target=self._keys, daemon=True).start()

    def _keys(self):
        try:
            import evdev
            from evdev import ecodes as e
        except ImportError:
            return
        devs = []
        for path in evdev.list_devices():
            try:
                d = evdev.InputDevice(path)
                if e.KEY_F12 in d.capabilities().get(e.EV_KEY, []):
                    devs.append(d)
            except OSError:
                pass
        ctrl = set()
        while not self.event.is_set() and devs:
            r, _, _ = select.select(devs, [], [], 0.5)
            for d in r:
                try:
                    for ev in d.read():
                        if ev.type != e.EV_KEY:
                            continue
                        if ev.code in (e.KEY_LEFTCTRL, e.KEY_RIGHTCTRL):
                            (ctrl.add if ev.value else ctrl.discard)(ev.code)
                        elif ev.code == e.KEY_F12 and ev.value == 1 and ctrl:
                            self.event.set()
                except OSError:
                    pass

    def stopped(self):
        if self.stop_file.exists():
            self.event.set()
        return self.event.is_set()


def start_server(a, log_path):
    cmd = [a.server_bin, "-m", a.model, "--mmproj", a.mmproj, "-ngl", "99", "--host", "127.0.0.1",
           "--port", str(a.port), "--ctx-size", "32768", "--parallel", "1", "--special",
           "--reasoning-format", "none", "--no-webui", "--spec-type", "draft-mtp",
           "--ctx-checkpoints", "64"] + shlex.split(getattr(a, "server_extra", "") or "")
    url = f"http://127.0.0.1:{a.port}"
    try:
        urllib.request.urlopen(url + "/health", timeout=2)
        taken = True
    except urllib.error.HTTPError:
        taken = True
    except OSError:
        taken = False
    if taken:
        raise RuntimeError(f"something already answers on port {a.port} (a leftover llama-server?); stop it first")
    proc = subprocess.Popen(cmd, stdout=open(log_path, "w"), stderr=subprocess.STDOUT, start_new_session=True)
    for _ in range(180):
        if proc.poll() is not None:
            raise RuntimeError(f"llama-server exited, see {log_path}")
        try:
            urllib.request.urlopen(url + "/health", timeout=2)
            return proc, url
        except OSError:
            time.sleep(1)
    raise RuntimeError("llama-server did not come up")


def do_action(x, action, gs, realtime, repeat=1):
    """Run one 200 ms action: six 33 ms chunks of held keys, mouse spread evenly.

    With repeat > 1 the keys held at the end stay held for (repeat - 1) more
    200 ms slots, with no new presses and no mouse motion, so the model looks
    once per repeat x 200 ms of game time."""
    if not realtime:
        gs.resume()
    t_start = time.monotonic()
    moves = [(action.dx * (i + 1) // 6 - action.dx * i // 6, action.dy * (i + 1) // 6 - action.dy * i // 6)
             for i in range(6)]
    if action.wheel:
        x.wheel(round(action.wheel / 120) or (1 if action.wheel > 0 else -1))
    t0 = time.perf_counter()
    for i, keys in enumerate(action.chunks):
        x.hold(set(keys))
        x.move(*moves[i])
        x.flush()
        delay = t0 + (i + 1) * CHUNK_S - time.perf_counter()
        if delay > 0:
            time.sleep(delay)
    extra = (repeat - 1) * 6 * CHUNK_S
    if extra > 0:
        delay = t0 + 6 * CHUNK_S + extra - time.perf_counter()
        if delay > 0:
            time.sleep(delay)
    if not realtime:
        gs.pause()
    return t_start, time.monotonic()


def hold_slot(x, keys, gs, realtime):
    """Keep `keys` held for one more 200 ms slot of game time."""
    if not realtime:
        gs.resume()
    t_start = time.monotonic()
    x.hold(set(keys))
    x.flush()
    time.sleep(max(0.0, t_start + 6 * CHUNK_S - time.monotonic()))
    if not realtime:
        gs.pause()
    return t_start, time.monotonic()


def is_continuous(action, hold_keys):
    """Plain held movement: no mouse, no wheel, only movement keys (or none)."""
    return (action.valid and not action.dx and not action.dy and not action.wheel
            and all(k in hold_keys for chunk in action.chunks for k in chunk))


def tail(action):
    return frozenset(action.chunks[-1]) if action and action.valid else frozenset()


def main(argv=None):
    a = parse_args(argv)
    repeat_auto = a.repeat == "auto"
    fixed_slots = 1 if repeat_auto else int(a.repeat)
    hold_keys = frozenset(k.strip() for k in a.hold_keys.split(",") if k.strip())
    gw, gh = wh(a.game_size)
    fw, fh = wh(a.frame_size)
    run_dir = Path(a.runs_dir) / time.strftime("%Y%m%d-%H%M%S")
    (run_dir / "frames").mkdir(parents=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    stop = StopSwitch(CACHE / "stop")
    swap_paused = server = gs = cap = x = pool = None
    log = open(run_dir / "steps.jsonl", "w")
    cleaned = set()

    def cleanup(x_alive=True):
        """Undo everything the run started, one guarded step at a time. Also called from
        Xlib's I/O error handler when the game's display dies; Xlib exits right after, so
        that call (which can land inside this one, from the X step) runs the steps left."""
        def step(name, fn):
            if name in cleaned:
                return
            cleaned.add(name)
            try:
                fn()
            except Exception as e:
                print(f"cleanup {name}: {e}", flush=True)

        def stop_server():
            os.killpg(server.pid, signal.SIGTERM)
            try:
                server.wait(15)
            except subprocess.TimeoutExpired:
                os.killpg(server.pid, signal.SIGKILL)

        if x and x_alive:
            step("x", lambda: (x.release_all(), x.close()))
        if pool:
            step("pool", lambda: pool.shutdown(wait=True, cancel_futures=True))
        if cap:
            step("capture", cap.stop)
        if gs:
            step("gamescope", gs.stop)
        if server and server.poll() is None:
            step("server", stop_server)
        if swap_paused:
            step("llama-swap", lambda: subprocess.run(["systemctl", "--user", "start", "llama-swap"]))
        step("log", log.close)
        if "saved" not in cleaned:
            cleaned.add("saved")
            print(f"run saved in {run_dir}" + ("" if x_alive else " (the game's display closed)"), flush=True)

    (run_dir / "args.json").write_text(json.dumps(home_tilde(vars(a)), indent=1))
    t0 = time.monotonic()
    try:
        if a.server_url:
            url = a.server_url
        else:
            if not a.keep_llama_swap and subprocess.run(
                    ["systemctl", "--user", "is-active", "--quiet", "llama-swap"]).returncode == 0:
                subprocess.run(["systemctl", "--user", "stop", "llama-swap"], check=True)
                swap_paused = True
            server, url = start_server(a, run_dir / "llama-server.log")
        client = LumineClient(url, build_system_prompt(a.game, a.mode, a.instruction, a.rounds),
                              mode=a.mode, window=a.window, history_rounds=a.rounds,
                              rounds_drop_to=a.rounds_drop_to, force_thought=a.force_thought,
                              think_first=a.think_first, top_p=0.95 if a.mode == "reasoning" else 0.99)
        env = dict(kv.split("=", 1) for kv in a.env)
        shim = None if (a.realtime or a.no_timeshim) else (build_timeshim(), CACHE / "frozen-ns")
        gs = Gamescope(shlex.split(a.cmd), a.cwd, gw, gh, run_dir / "gamescope.log", env, shim)
        gs.wait_ready()
        if not a.no_mute:
            gs.mute_game_audio()
        x = XInput(gs.display_name(), on_lost=lambda: cleanup(x_alive=False))
        cap = Capture(gs.node_serial, fw, fh)
        cap.wait_first()
        print(f"game up on {gs.display} (node {gs.node_serial}); booting {a.startup_wait:.0f}s", flush=True)
        end = time.time() + a.startup_wait
        while time.time() < end and not stop.stopped():
            if not a.no_mute:
                gs.mute_game_audio()
            time.sleep(0.2)
        for key in filter(None, (k.strip() for k in a.start_keys.split(","))):
            x.hold({key})
            x.flush()
            time.sleep(0.1)
            x.hold(set())
            x.flush()
            time.sleep(1.5)
        if not a.realtime:
            gs.pause()
            time.sleep(0.15)
        pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="lumine-request")
        rel = lambda t: None if t is None else round((t - t0) * 1000)
        pending = played_before = None   # decided but not yet played; the last action played
        ran_since_capture = False
        for step in range(a.max_steps):
            if stop.stopped() or gs.proc.poll() is not None:
                break
            if not a.no_mute and step % 25 == 0:
                gs.mute_game_audio()
            cont = a.overlap and pending is not None and is_continuous(pending, hold_keys)
            mode = "pipe" if cont and ran_since_capture else "bridge" if cont else "seq"
            t_act0 = t_act1 = None
            slots, n_act = 0, 0
            if pending is not None and mode != "pipe":
                n0 = cap.count
                slots = fixed_slots
                t_act0, t_act1 = do_action(x, pending, gs, a.realtime, slots)
                n_act = cap.count - n0
                played_before, ran_since_capture = pending, True
            t_set = time.monotonic()
            if not a.realtime and gs.paused_at is not None:
                cap.wait_settled(gs.paused_at / 1e9)
            settle_ms = round((time.monotonic() - t_set) * 1000)
            t_cap = time.monotonic()
            jpeg = cap.latest_jpeg(cursor=x.pointer(), game_size=(gw, gh))
            stamp, paused_at = cap.stamp, gs.paused_at
            (run_dir / "frames" / f"{step:05d}.jpg").write_bytes(jpeg)
            ran_since_capture = False
            future = pool.submit(client.step, jpeg)
            if mode == "pipe":
                same = (played_before is not None and tail(pending) and tail(pending) == tail(played_before)
                        and is_continuous(played_before, hold_keys))
                slots = 2 if repeat_auto and same else fixed_slots
                n0 = cap.count
                t_act0, t_act1 = do_action(x, pending, gs, a.realtime, slots)
                n_act = cap.count - n0
                played_before, ran_since_capture = pending, True
            elif mode == "bridge":
                n0 = cap.count
                hold_slot(x, tail(pending), gs, a.realtime)
                n_act, slots, ran_since_capture = n_act + cap.count - n0, slots + 1, True
            action, text, timing = future.result()
            t_reply = time.monotonic()
            pending = action
            rec = {"step": step, **timing, "mode": mode, "slots": slots,
                   "t_capture": rel(t_cap), "t_reply": rel(t_reply), "t_act0": rel(t_act0), "t_act1": rel(t_act1),
                   "settle_ms": settle_ms, "frames_in_action": n_act,
                   "frame_age_ms": round((t_cap - stamp) * 1000),
                   "since_pause_ms": None if paused_at is None else round((stamp - paused_at / 1e9) * 1000),
                   "valid": action.valid, "dx": action.dx, "dy": action.dy,
                   "wheel": action.wheel, "chunks": action.chunks, "thought": action.thought}
            log.write(json.dumps(rec) + "\n")
            log.flush()
            print(f"{step:4d} {mode:6s} {timing['wall_ms']:5d} ms  {action.dx:+5d} {action.dy:+5d}  "
                  f"{' | '.join(' '.join(c) for c in action.chunks)}"
                  + (f"  ~ {action.thought[:80]}" if action.thought else ""), flush=True)
    finally:
        cleanup()

if __name__ == "__main__":
    sys.exit(main())
