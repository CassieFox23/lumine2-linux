"""How do gamescope's PipeWire frames arrive around a SIGSTOP pause?

Boots the game in a headless gamescope, then runs cycles of: resume, tap a key
for 100 ms, run to 200 ms, pause, watch frames for 600 ms. Prints, per cycle,
the frames that arrived after the pause and which of them changed.
"""
import json
import shlex
import sys
import time

from lumine2_linux.capture import Capture
from lumine2_linux.gamescope import Gamescope
from lumine2_linux.run import CACHE, ROOT, build_timeshim
from lumine2_linux.xtest import XInput

CMD = "./VampireSurvivors.exe"
CWD = str(__import__("pathlib").Path.home() / ".local/share/Steam/steamapps/common/Vampire Survivors")
ENV = {"SteamAppId": "1794680", "SteamGameId": "1794680"}


def main(cycles=20, key="Down"):
    out = ROOT / "runs" / time.strftime("settleprobe-%Y%m%d-%H%M%S")
    out.mkdir(parents=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    gs = Gamescope(shlex.split(CMD), CWD, 1280, 720, out / "gamescope.log", ENV,
                   (build_timeshim(), CACHE / "frozen-ns"))
    cap = x = None
    try:
        gs.wait_ready()
        gs.mute_game_audio()
        x = XInput(gs.display_name())
        cap = Capture(gs.node_serial, 960, 540)
        cap.wait_first()
        time.sleep(20)
        gs.mute_game_audio()
        for k in ("space", "space"):
            x.hold({"Space"}); x.flush(); time.sleep(0.1)
            x.hold(set()); x.flush(); time.sleep(1.5)
        time.sleep(2)
        run_start = time.monotonic()
        time.sleep(1.0)
        running = [t for t, _ in cap.arrivals if t >= run_start]
        rows = []
        gs.pause()
        time.sleep(1.0)
        for c in range(cycles):
            gs.resume()
            t_res = time.monotonic()
            x.hold({key}); x.flush()
            time.sleep(0.1)
            x.hold(set()); x.flush()
            time.sleep(max(0.0, t_res + 0.2 - time.monotonic()))
            gs.pause()
            t_pause = gs.paused_at / 1e9
            time.sleep(0.6)
            arr = [(round((t - t_pause) * 1000, 1), ch) for t, ch in cap.arrivals if t >= t_res]
            after = [(dt, ch) for dt, ch in arr if dt >= 0]
            changed_after = [dt for dt, ch in after if ch]
            rows.append({"cycle": c, "during": len(arr) - len(after),
                         "changed_during": sum(1 for dt, ch in arr if dt < 0 and ch),
                         "after": len(after), "changed_after_ms": changed_after,
                         "first_after_ms": after[0][0] if after else None})
            time.sleep(0.4)
        gaps = [round((b - a) * 1000, 1) for a, b in zip(running, running[1:])]
        summary = {"running_fps": round(len(running) / 1.0, 1), "running_gap_ms_max": max(gaps) if gaps else None,
                   "cycles": rows}
        (out / "settleprobe.json").write_text(json.dumps(summary, indent=1))
        print(json.dumps(summary, indent=1))
    finally:
        if x:
            x.release_all()
            x.close()
        if cap:
            cap.stop()
        gs.stop()


if __name__ == "__main__":
    sys.exit(main())
