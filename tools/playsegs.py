"""Find Vampire Survivors play stretches in a run from its frames, and sum the play stats.

The in-play HUD has a gold XP-bar border on the top row; menus, start and death
screens don't. python3 tools/playsegs.py runs/<run> [--timers out.jpg]
"""
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

MOVE = {"W", "A", "S", "D", "Up", "Down", "Left", "Right"}


def in_play(path):
    a = np.asarray(Image.open(path).convert("RGB")).astype(int)
    w = a.shape[1]
    r, g, b = a[0, int(w * 0.1):int(w * 0.9)].mean(0)
    return r > 110 and g > 70 and b < 90


def segments(mask, gap=3):
    segs, start, last = [], None, None
    for i, p in enumerate(mask):
        if p:
            if start is None:
                start = i
            elif i - last > gap:
                segs.append((start, last))
                start = i
            last = i
    if start is not None:
        segs.append((start, last))
    return segs


def main():
    p = argparse.ArgumentParser()
    p.add_argument("run")
    p.add_argument("--timers", default=None, help="write the timer crops at each stretch's first and last frame")
    a = p.parse_args()
    run = Path(a.run)
    rows = [json.loads(line) for line in open(run / "steps.jsonl")]
    frames = sorted((run / "frames").glob("*.jpg"))
    mask = [in_play(f) for f in frames]
    segs = [s for s in segments(mask) if s[1] - s[0] >= 5]
    keys = lambda r: {k for c in r["chunks"] for k in c}
    play = [r for r in rows if r["step"] < len(mask) and mask[r["step"]]]
    out = {"run": run.name, "args": {k: v for k, v in json.load(open(run / "args.json")).items()
                                      if k in ("frame_size", "force_thought", "rounds", "rounds_drop_to",
                                               "think_first", "start_keys")},
           "model": json.load(open(run / "args.json"))["model"].split("/")[-1],
           "segments": [], "play_steps": len(play),
           "moving": sum(bool(keys(r) & MOVE) for r in play),
           "lb": sum("LB" in keys(r) for r in play),
           "thoughts_in_play": sum(bool(r["thought"]) for r in play),
           "play_median_ms": int(np.median([r["wall_ms"] for r in play])) if play else None}
    by_step = {r["step"]: r for r in rows}
    for s, e in segs:
        t0, t1 = by_step[s]["t_capture"], by_step[e]["t_capture"]
        out["segments"].append({"from": s, "to": e, "real_s": round((t1 - t0) / 1000, 1)})
    print(json.dumps(out))
    if a.timers and segs:
        crops = []
        for s, e in segs:
            for i in (s, e):
                f = frames[i]
                w, h = Image.open(f).size
                crops += ["(", str(f), "-gravity", "northwest", "-crop",
                          f"{int(w * 0.36)}x{int(h * 0.1)}+{int(w * 0.36)}+0", "+repage", "-resize", "350x",
                          "-gravity", "west", "-splice", "90x0", "-pointsize", "16",
                          "-annotate", "+4+0", f"{run.name[-6:]}\n{i}", ")"]
        subprocess.run(["magick", *crops, "-append", a.timers], check=True)


if __name__ == "__main__":
    main()
