"""Fill the case-study templates from numbers.json.

python3 docs/case-study/make_numbers.py && python3 docs/case-study/render.py   (from the repo root)

Every {{key}} in a template is a key of numbers.json; an unknown key stops
the render. {{key}} writes 1,000 and up with commas, {{key:n}} writes a bare
number (for charts and directive values), and {{key:.3f}} takes a format spec. Writes case-study.archify.md and step.waterfall.json here, and
docs/case-study.md for GitHub.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
N = json.load(open(HERE / "numbers.json"))["numbers"]


def fmt(key, spec=""):
    if key not in N:
        sys.exit(f"unknown key in template: {key}")
    v = N[key]["value"]
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if spec == "n":
        return str(v)
    if spec:
        return format(v, spec)
    if isinstance(v, (int, float)) and abs(v) >= 1000:
        return f"{v:,}"
    return str(v)


def render(src, dst):
    text = (HERE / src).read_text()
    out = re.sub(r"\{\{([a-z0-9_.]+)(?::([^}]+))?\}\}", lambda m: fmt(m.group(1), m.group(2) or ""), text)
    if "{{" in out:
        sys.exit(f"{src}: a placeholder didn't match the key pattern")
    dst.write_text(out)


def v(key):
    return N[key]["value"]


ours_end = v("ours.720p_prompt_ms") + v("ours.720p_gen_ms") + v("ours.720p_overhead_ms")
r3 = [v(f"their.r3_5090_{k}_ms") for k in ("vit", "prefill", "decode", "host")]
waterfall = {
    "schema_version": 1,
    "diagram_type": "waterfall",
    "meta": {
        "title": "One 720p look, RX 6700 XT against RTX 5090 D v2",
        "subtitle": "Ours: median parts of 60 replayed steps (their medians need not add up to the median step). Theirs: report Fig. 7, R3 engine at 123K context.",
        "evidence": "measured",
        "unit": "ms",
        "quality_profile": "showcase",
    },
    "spans": [
        {"id": "ours", "name": "RX 6700 XT, llama.cpp Vulkan", "service": "ours", "start": 0, "end": v("ours.720p_step_ms"),
         "detail": "Median step, Q4_K_M, about 2K context, 14 tokens"},
        {"id": "ours-prompt", "name": "Prompt phase: image prep, encode, prefill", "service": "ours", "parent": "ours", "start": 0,
         "duration": v("ours.720p_prompt_ms"), "detail": f"{fmt('ours.720p_frame_tokens')} prompt tokens per new frame"},
        {"id": "ours-decode", "name": "Action decode", "service": "ours", "parent": "ours", "start": v("ours.720p_prompt_ms"),
         "duration": v("ours.720p_gen_ms"), "detail": f"{fmt('ours.720p_gen_tokens')} tokens with MTP drafting"},
        {"id": "ours-host", "name": "Request overhead", "service": "ours", "parent": "ours",
         "start": v("ours.720p_prompt_ms") + v("ours.720p_gen_ms"), "duration": v("ours.720p_overhead_ms")},
        {"id": "theirs", "name": "RTX 5090 D v2, official engine", "service": "upstream", "start": 0, "end": sum(r3),
         "detail": "FP8 weights and KV cache, CUDA graphs, 20 tokens"},
        {"id": "theirs-vit", "name": "ViT encode", "service": "upstream", "parent": "theirs", "start": 0, "duration": r3[0]},
        {"id": "theirs-prefill", "name": "LLM prefill", "service": "upstream", "parent": "theirs", "start": r3[0], "duration": r3[1]},
        {"id": "theirs-decode", "name": "Decode", "service": "upstream", "parent": "theirs", "start": r3[0] + r3[1], "duration": r3[2]},
        {"id": "theirs-host", "name": "Host", "service": "upstream", "parent": "theirs", "start": sum(r3[:3]), "duration": r3[3]},
    ],
}
assert ours_end <= v("ours.720p_step_ms") + 50, ours_end
(HERE / "step.waterfall.json").write_text(json.dumps(waterfall, indent=1) + "\n")
render("case-study.archify.tmpl.md", HERE / "case-study.archify.md")
render("case-study.tmpl.md", HERE.parent / "case-study.md")
print("rendered")
