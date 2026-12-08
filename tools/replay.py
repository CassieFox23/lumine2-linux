"""Replay a saved run's frames through Lumine on a fresh llama-server and time every step.

PYTHONPATH=. python3 tools/replay.py --frames runs/20261207-141849/frames --out results/x.json \
    [--server-bin BIN] [--model GGUF] [--window 24] [--mode reasoning] [--temperature 1.0] \
    [--no-history] [--n 150]
"""
import argparse
import json
import os
import re
import signal
import statistics
import subprocess
import time
from pathlib import Path

from lumine2_linux.model import LumineClient, build_system_prompt
from lumine2_linux.run import start_server

INSTRUCTION = "Start a new run from the main menu, then survive as long as possible"


def cpu_secs(pid):
    f = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()
    return (int(f[11]) + int(f[12])) / os.sysconf("SC_CLK_TCK")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--frames", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--server-bin", default=os.path.expanduser("~/code/llama.cpp/build/bin/llama-server"))
    p.add_argument("--model", default=os.path.expanduser("~/models/lumine2/Lumine2-EN.i1-Q4_K_M.gguf"))
    p.add_argument("--mmproj", default=os.path.expanduser("~/models/lumine2/Lumine2-EN.mmproj-f16.gguf"))
    p.add_argument("--port", type=int, default=18096)
    p.add_argument("--server-extra", default="", help="extra llama-server arguments")
    p.add_argument("--game", default="vampire_survivors_en")
    p.add_argument("--mode", choices=["instant", "reasoning"], default="reasoning")
    p.add_argument("--window", type=int, default=24)
    p.add_argument("--temperature", type=float, default=1.0)
    p.add_argument("--no-history", action="store_true")
    p.add_argument("--n", type=int, default=150)
    p.add_argument("--start", type=int, default=0, help="first frame index")
    p.add_argument("--seed", type=int, default=None, help="fixed sampling seed, for exact A/B at temperature 1")
    p.add_argument("--instruction", default=INSTRUCTION)
    p.add_argument("--force-thought", action="store_true")
    p.add_argument("--rounds", type=int, default=4)
    p.add_argument("--think-first", action="store_true")
    p.add_argument("--rounds-drop-to", type=int, default=None)
    p.add_argument("--frame-list", default=None, help="comma-separated frame indices, instead of --start/--n")
    a = p.parse_args()

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    log_path = out.with_suffix(".server.log")
    server, url = start_server(a, log_path)
    try:
        vram = int(open("/sys/class/drm/card1/device/mem_info_vram_used").read()) // 2**20
        client = LumineClient(url, build_system_prompt(a.game, a.mode, a.instruction, a.rounds), mode=a.mode,
                              window=a.window, temperature=a.temperature, history_rounds=a.rounds,
                              rounds_drop_to=a.rounds_drop_to, force_thought=a.force_thought, think_first=a.think_first,
                              top_p=0.95 if a.mode == "reasoning" else 0.99,
                              extra=None if a.seed is None else {"seed": a.seed})
        frames = sorted(Path(a.frames).glob("*.jpg"))
        if a.frame_list:
            frames = [frames[int(i)] for i in a.frame_list.split(",")]
        else:
            frames = frames[a.start:a.start + a.n]
        rows = []
        c0, t0 = cpu_secs(server.pid), time.perf_counter()
        for i, f in enumerate(frames):
            if a.no_history:
                client.recent, client.episodes = [], []
            hist = len(client.recent) if len(client.recent) < a.window else 0
            action, text, tm = client.step(f.read_bytes())
            rows.append({"i": i, "frame": f.name, "hist_frames": hist, "episodes": len(client.episodes),
                         **tm, "overhead_ms": tm["wall_ms"] - tm["prompt_ms"] - tm["gen_ms"],
                         "thought": bool(action.thought), "thought_text": action.thought, "valid": action.valid,
                         "dx": action.dx, "dy": action.dy, "wheel": action.wheel, "chunks": action.chunks})
        cpu = (cpu_secs(server.pid) - c0) / (time.perf_counter() - t0)
        log = log_path.read_text(errors="replace")
        plain = [r for r in rows[1:] if not r["thought"]]
        med = lambda k: round(statistics.median(r[k] for r in plain)) if plain else None
        summary = {"steps": len(rows), "thoughts": sum(r["thought"] for r in rows), "valid": sum(r["valid"] for r in rows),
                   "median_wall_ms": med("wall_ms"), "median_prompt_ms": med("prompt_ms"),
                   "median_gen_ms": med("gen_ms"), "median_overhead_ms": med("overhead_ms"),
                   "vram_mib": vram, "cpu_cores_busy": round(cpu, 2),
                   "mtp_loaded": "creating MTP draft context" in log,
                   "draft_acceptance": [float(x) for x in re.findall(r"draft acceptance = ([\d.]+)", log)[:5]]}
        res = {"config": {k: v for k, v in vars(a).items()}, "summary": summary, "steps": rows}
        out.write_text(json.dumps(res, indent=1))
        print(json.dumps(summary), flush=True)
    finally:
        os.killpg(server.pid, signal.SIGTERM)
        try:
            server.wait(15)
        except subprocess.TimeoutExpired:
            os.killpg(server.pid, signal.SIGKILL)
        time.sleep(2)


if __name__ == "__main__":
    main()
