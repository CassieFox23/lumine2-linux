"""Action agreement between replay JSONs: python3 tools/agree.py REF.json OTHER.json [...]"""
import json
import sys


def load(p):
    return json.load(open(p))["steps"]


def keys(r):
    return [frozenset(c) for c in r["chunks"]]


def sign(v):
    return (v > 0) - (v < 0)


def same(x, y):
    return keys(x) == keys(y) and x["dx"] == y["dx"] and x["dy"] == y["dy"] and x["thought"] == y["thought"]


ref = load(sys.argv[1])
for p in sys.argv[2:]:
    o = load(p)
    n = min(len(ref), len(o))
    pairs = list(zip(ref[:n], o[:n]))
    chunk = sum(a == b for x, y in pairs for a, b in zip(keys(x), keys(y))) / (6 * n)
    exact = sum(keys(x) == keys(y) and x["dx"] == y["dx"] and x["dy"] == y["dy"] for x, y in pairs) / n
    mdir = sum(sign(x["dx"]) == sign(y["dx"]) and sign(x["dy"]) == sign(y["dy"]) for x, y in pairs) / n
    th = sum(x["thought"] == y["thought"] for x, y in pairs) / n
    first = next((i for i, (x, y) in enumerate(pairs) if not same(x, y)), None)
    print(f"{p.split('/')[-1]:36s} n={n} chunk-keys {chunk:.3f} exact {exact:.3f} "
          f"mouse-dir {mdir:.3f} thought-flag {th:.3f} first-diff {first}")
