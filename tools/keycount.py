"""Count which inputs a replay JSON chose: python3 tools/keycount.py REPLAY.json [...]"""
import json
import sys

GROUPS = {"enter": {"Enter"}, "space": {"Space"}, "lb": {"LB"},
          "move": {"W", "A", "S", "D", "Up", "Down", "Left", "Right"}, "esc": {"Esc"}}

for p in sys.argv[1:]:
    steps = json.load(open(p))["steps"]
    keys = [{k for c in s["chunks"] for k in c} for s in steps]
    counts = {g: sum(bool(k & ks) for k in keys) for g, ks in GROUPS.items()}
    counts["mouse"] = sum(bool(s["dx"] or s["dy"]) for s in steps)
    counts["nothing"] = sum(not k and not (s["dx"] or s["dy"]) for k, s in zip(keys, steps))
    counts["thought"] = sum(s["thought"] for s in steps)
    print(f"{p.split('/')[-1]:28s} n={len(steps)} " + " ".join(f"{g}={v}" for g, v in counts.items()))
