"""Summarise a live run, and make frame sheets to read the game state by eye.

python3 tools/runstats.py runs/<run> [--play FROM:TO] [--sheet out.jpg --every 20] [--hud out.jpg --every 20]
"""
import argparse
import json
import statistics
import subprocess
from pathlib import Path

MOVE = {"W", "A", "S", "D", "Up", "Down", "Left", "Right"}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("--play", default=None, help="FROM:TO step range of gameplay, for the play stats")
    p.add_argument("--sheet", default=None, help="write a thumbnail sheet of every Nth frame")
    p.add_argument("--hud", default=None, help="write a sheet of the top HUD strip (timer, kills) of every Nth frame")
    p.add_argument("--every", type=int, default=20)
    p.add_argument("--range", default=None, help="FROM:TO steps for the sheets")
    a = p.parse_args()
    run = Path(a.run)
    rows = [json.loads(line) for line in open(run / "steps.jsonl")]
    keys = lambda r: {k for c in r["chunks"] for k in c}
    out = {"run": run.name, "steps": len(rows),
           "median_wall_ms": round(statistics.median(r["wall_ms"] for r in rows)),
           "thoughts": sum(bool(r["thought"]) for r in rows),
           "forced": sum(bool(r.get("forced")) for r in rows),
           "invalid": sum(not r["valid"] for r in rows),
           "first_enter_space": next((r["step"] for r in rows if keys(r) & {"Enter", "Space"}), None)}
    if rows and "t_reply" in rows[-1]:
        out["real_s"] = round(rows[-1]["t_reply"] / 1000)
    if a.play:
        lo, hi = (int(x) for x in a.play.split(":"))
        pr = [r for r in rows if lo <= r["step"] <= hi]
        out["play"] = {"steps": len(pr), "moving": sum(bool(keys(r) & MOVE) for r in pr),
                       "lb": sum("LB" in keys(r) for r in pr),
                       "enter_space": sum(bool(keys(r) & {"Enter", "Space"}) for r in pr),
                       "mouse": sum(bool(r["dx"] or r["dy"]) for r in pr),
                       "game_slots": sum(r.get("slots", 1) for r in pr),
                       "median_wall_ms": round(statistics.median(r["wall_ms"] for r in pr)) if pr else None}
    print(json.dumps(out))
    lo, hi = (int(x) for x in a.range.split(":")) if a.range else (0, len(rows) - 1)
    frames = [run / "frames" / f"{s:05d}.jpg" for s in range(lo, hi + 1, a.every)]
    frames = [f for f in frames if f.exists()]
    if a.sheet:
        subprocess.run(["magick", "montage", "-label", "%t", *map(str, frames), "-tile", "6x",
                        "-geometry", "320x180+2+2", "-pointsize", "12", a.sheet], check=True)
    if a.hud:
        crops = []
        for f in frames:
            crops += ["(", str(f), "-gravity", "northwest", "-crop", "560x56+380+0", "+repage", "-gravity", "west", "-splice", "60x0",
                      "-pointsize", "18", "-annotate", "+4+0", f.stem.lstrip("0") or "0", ")"]
        subprocess.run(["magick", *crops, "-append", a.hud], check=True)


if __name__ == "__main__":
    main()
