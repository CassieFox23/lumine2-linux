"""Every number in the case study, from the committed results or a cited outside source.

python3 docs/case-study/make_numbers.py   (from the repo root)

Writes numbers.json and the chart CSVs next to this file. The case study's
pages take their numbers from these outputs; nothing is typed in by hand.
"""
import csv
import json
import re
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
RES = HERE.parent.parent / "results" / "2026-12-07"

SOURCES = {
    "report": "Lumine 2 technical report, arXiv 2612.02332v1 (1 Dec 2026)",
    "readme": "LumineResearch/Lumine2 README at 9c0ab7e (read 8 Dec 2026)",
    "pr10": "LumineResearch/Lumine2 PR #10, merged 7 Dec 2026 (read 8 Dec 2026)",
    "pr24": "LumineResearch/Lumine2 PR #24, open (read 8 Dec 2026)",
    "amd6700": "AMD Radeon RX 6700 XT product page, amd.com (read 8 Dec 2026)",
    "amd7900": "AMD Radeon RX 7900 XTX product page, amd.com (read 8 Dec 2026)",
    "nvh100": "NVIDIA H100 product page, H100 NVL column, nvidia.com (read 8 Dec 2026)",
    "ours": "measured on the RX 6700 XT, 7 Dec 2026, results/2026-12-07",
    "timer": "in-game timer read off saved run frames by eye, +/- 1 s (RESULTS.md, 7 Dec 2026)",
    "derived": "computed by make_numbers.py from the rows it names",
}

N = {}


def put(key, value, unit, source, note=""):
    N[key] = {"value": value, "unit": unit, "source": source, "note": note}
    return value


def load(rel):
    return json.load(open(RES / rel))


# --- What it was built for (their numbers) ---------------------------------
put("their.r3_5090_123k_ms", 156, "ms", "report", "Fig. 7 / §6.2: R3 engine, RTX 5090 D v2, 20-token action, 123K context, 720p")
put("their.r3_5090_1k_ms", 120, "ms", "report", "§6.2: standalone RTX 5090 at 1K context")
put("their.live_5090_mean_ms", 136, "ms", "report", "§6.2: live mean co-running Genshin at 30 fps, SASH, 41.4K mean context")
put("their.live_turns", 2541, "turns", "report", "Table 7 note: the live navigation rollout behind the 136 ms mean")
put("their.live_5090_within_budget_pct", 99.6, "%", "report", "§6.2: share of action turns within 200 ms")
put("their.r3_h100_123k_ms", 100, "ms", "report", "Fig. 7: R3, one H100 NVL, 123K context")
put("their.r0_5090_123k_ms", 745, "ms", "report", "Fig. 7: R0, BF16 eager baseline, RTX 5090 D v2")
put("their.r0_h100_123k_ms", 552, "ms", "report", "Fig. 7: R0, BF16 eager baseline, one H100 NVL")
for k, v in {"vit": 22, "prefill": 70, "decode": 61, "host": 3}.items():
    put(f"their.r3_5090_{k}_ms", v, "ms", "report", "Fig. 7, R3 row, RTX 5090 D v2 (read off the rendered figure)")
for k, v in {"vit": 34, "prefill": 155, "decode": 554, "host": 3}.items():
    put(f"their.r0_5090_{k}_ms", v, "ms", "report", "Fig. 7, R0 row, RTX 5090 D v2 (read off the rendered figure)")
put("their.decode_tokens", 20, "tokens", "report", "Fig. 7: matched 20-token action turns")
put("their.frame_tokens", 880, "tokens", "report", "§6.2: a 720p frame is 880 visual tokens")
put("their.prefill_tokens", 892, "tokens", "report", "App. B.2: warm turns prefill T=892 tokens")
put("their.peak_vram_5090_gb", 14.1, "GB", "report", "Fig. 7, R3, PyTorch peak allocated")
put("their.min_vram_gb", 16, "GB", "readme", "Server needs ≥16 GB VRAM (24 GB+ recommended)")
put("their.r3_5090_decode_step_ms", 10.36, "ms", "report", "Table 6: one T=4 decode step (draft + verify), 123K context")
put("pr24.w4a16_alloc_gb", 7.17, "GB", "pr24", "RTX 3080 Ti 12 GB, w4a16 checkpoint, allocated; smoke test only, no step time posted")
put("pr24.int8w4a16_alloc_gb", 8.16, "GB", "pr24", "same PR, int8-w4a16 checkpoint, allocated")
put("their.sol_e2e_pct", 71.7, "%", "report", "Table 6: end-to-end turn, % of speed-of-light")
put("their.sol_vit_pct", 51.4, "%", "report", "Table 6: ViT")
put("their.sol_prefill_gemm_pct", 86.6, "%", "report", "Table 6: LLM prefill FP8 GEMMs")
put("their.train_h100s", 256, "GPUs", "report", "Table 2")
put("their.train_hours_cpt", 250, "h", "report", "Table 2: continual pretraining")
put("their.train_hours_reason", 21, "h", "report", "Table 2: reasoning training")
put("their.vs_survive_min", 5, "min", "report", "§8.2: about 5 minutes in Vampire Survivors, real time, H100 inference")
put("pr10.xtx_720p_median_ms", 865.0, "ms", "pr10", "RX 7900 XTX, upstream engine on ROCm 7.2.1 in WSL2, 720p, 893 prefill + 13 generated tokens, turns 3-12, kv up to 11,752")
put("pr10.xtx_peak_vram_gib", 13.13, "GiB", "pr10", "allocated peak across 12 turns")
put("pr10.xtx_720p_mean_ms", 966.1, "ms", "pr10", "mean of the same steady-state turns 3-12 (10 turns), Windows 11 + WSL2")
put("pr10.xtx_turns", 10, "turns", "pr10", "steady-state turns in the median")
put("their.reason_5090_min_ms", 327, "ms", "report", "§6.2: 65-token reasoning turns, standalone RTX 5090, 1K-123K context")
put("their.reason_5090_max_ms", 447, "ms", "report", "§6.2: same, upper end")

# --- Hardware, each on its own stated basis ---------------------------------
HW = [
    # card, fp16 (basis), fp8/int8 (basis), bandwidth GB/s, VRAM GB, source
    ("RX 6700 XT (ours)", 26.43, "FP16 vector peak", None, "none listed", 384, 12, "amd6700"),
    ("RX 7900 XTX", 123, "FP16 matrix peak", 123, "INT8 matrix peak (TOPS)", 960, 24, "amd7900"),
    ("RTX 5090 D v2", 269.0, "BF16 tensor, dense, FP32 accumulate", 537.9, "FP8 tensor, dense, FP32 accumulate", 1344, 24, "report"),
    ("H100 NVL", 1671, "FP16/BF16 tensor, with sparsity", 3341, "FP8 tensor, with sparsity", 3900, 94, "nvh100"),
]
for card, f16, f16b, f8, f8b, bw, vram, src in HW:
    slug = re.sub(r"[^a-z0-9]+", "_", card.lower()).strip("_")
    put(f"hw.{slug}.fp16_tflops", f16, "TFLOPS", src, f16b)
    put(f"hw.{slug}.fp8_tflops", f8, "TFLOPS", src, f8b)
    put(f"hw.{slug}.bandwidth_gbs", bw, "GB/s", src, "memory bandwidth as listed")
    put(f"hw.{slug}.vram_gb", vram, "GB", src, "")
put("hw.rx_7900_xtx.fp16_vector_tflops", 61.4, "TFLOPS", "amd7900", "FP16 vector peak, same basis as the 6700 XT's")

# --- Ours --------------------------------------------------------------------
def summary(rel):
    return load(rel)["summary"]


s720 = summary("phase2/res_720_a.json")
s720b = summary("phase2/res_720_b.json")
s540 = summary("phase2/res_540_a.json")
s450 = summary("phase2/res_450_a.json")
steps720 = load("phase2/res_720_a.json")["steps"]
put("ours.720p_step_ms", s720["median_wall_ms"], "ms", "ours", "phase2/res_720_a.json: patched server, Q4_K_M, temperature 0, 60 frames, no history (~2K context), MTP on")
put("ours.720p_step_b_ms", s720b["median_wall_ms"], "ms", "ours", "phase2/res_720_b.json: same, second pass")
put("ours.720p_prompt_ms", s720["median_prompt_ms"], "ms", "ours", "vision encoder + LLM prefill + preprocessing, as llama-server reports it")
put("ours.720p_gen_ms", s720["median_gen_ms"], "ms", "ours", "action decode")
put("ours.720p_overhead_ms", s720["median_overhead_ms"], "ms", "ours", "request time outside prompt and decode")
put("ours.720p_frame_tokens", statistics.median(r["prompt_n"] for r in steps720), "tokens", "ours", "prompt tokens per new 720p frame")
put("ours.720p_gen_tokens", statistics.median(r["gen_n"] for r in steps720), "tokens", "ours", "tokens per action")
put("ours.540p_step_ms", s540["median_wall_ms"], "ms", "ours", "phase2/res_540_a.json, same setup as the 720p row")
put("ours.450p_step_ms", s450["median_wall_ms"], "ms", "ours", "phase2/res_450_a.json, same setup")
for name, rel in {"720p_hist_stock": "sweep/A_ub512.json", "720p_hist_stock_mtp": "sweep/C_ub2048_mtp.json",
                  "720p_rocm": "sweep/hip_try3_A_ub512.json", "540p_rocm": "sweep/hip_try3_S_r540_nohist_ub512.json",
                  "540p_vulkan_stock": "sweep/S_r540_nohist_ub512.json", "360p_stock": "sweep/R_r360_nohist.json"}.items():
    put(f"ours.{name}_ms", load(rel)["res"]["median_wall_ms"], "ms", "ours", f"{rel}: stock server, 12 steps")

def chunk_agreement(ref, other):
    a, b = load(ref)["steps"], load(other)["steps"]
    pairs = list(zip(a, b))
    same = sum(set(x) == set(y) for p, q in pairs for x, y in zip(p["chunks"], q["chunks"]))
    return round(same / (6 * len(pairs)), 3)


for size in ("720_b", "540_a", "450_a"):
    put(f"ours.agree_{size[:3]}p_vs_720p", chunk_agreement("phase2/res_720_a.json", f"phase2/res_{size}.json"), "share", "ours",
        f"phase2/res_{size}.json against res_720_a.json: share of 33 ms key chunks that match (temperature 0, 60 frames)")
    ref, oth = load("phase2/res_720_a.json")["steps"], load(f"phase2/res_{size}.json")["steps"]
    put(f"ours.keysteps_{size[:3]}p", sum(any(c for c in y["chunks"]) for y in oth), "of 60 steps", "ours",
        f"phase2/res_{size}.json: steps that press any key")
    keyed = [(a, b) for x, y in zip(ref, oth) for a, b in zip(x["chunks"], y["chunks"]) if a]
    put(f"ours.keychunks_match_{size[:3]}p", sum(set(a) == set(b) for a, b in keyed), "chunks", "ours",
        f"phase2/res_{size}.json: of the 720p run's key-pressing 33 ms chunks, how many it matches")
put("ours.keysteps_720p", sum(any(c for c in x["chunks"]) for x in load("phase2/res_720_a.json")["steps"]), "of 60 steps", "ours",
    "phase2/res_720_a.json: steps that press any key")
put("ours.keychunks_720p", sum(1 for x in load("phase2/res_720_a.json")["steps"] for c in x["chunks"] if c), "chunks", "ours",
    "phase2/res_720_a.json: 33 ms chunks with a key held")
for q in ("Q4_K_M", "Q4_K_S", "IQ4_XS", "Q4_0"):
    put(f"ours.quant_{q.lower()}_ms", summary(f"phase1/quant_{q}_a.json")["median_wall_ms"], "ms", "ours",
        f"phase1/quant_{q}_a.json: 540p, no history, temperature 0, 80 frames, patched server")

qref = N["ours.quant_q4_k_m_ms"]["value"]
put("ours.quant_max_gain_pct", round(100 * (qref - min(N[f"ours.quant_{q}_ms"]["value"] for q in ("q4_k_s", "iq4_xs", "q4_0"))) / qref, 1),
    "%", "derived", "the fastest other quant's step time against Q4_K_M's, one 80-frame replay each")

put("ours.720p_nohist_stock_ms", load("sweep/R_f_nohist.json")["res"]["median_wall_ms"], "ms", "ours", "sweep/R_f_nohist.json: 720p, no history, stock server, no MTP, Cyberpunk demo frames, 12 steps")
put("ours.history_cost_ms", load("sweep/A_ub512.json")["res"]["median_wall_ms"] - load("sweep/R_f_nohist.json")["res"]["median_wall_ms"], "ms", "derived", "sweep/A_ub512.json minus sweep/R_f_nohist.json: same frames and server, with and without history")
put("ours.720p_hist_gen_tokens", load("sweep/A_ub512.json")["res"]["median_tg_tokens"], "tokens", "ours", "sweep/A_ub512.json: median tokens per action, no MTP")
put("ours.720p_prompt_share_pct", round(100 * N["ours.720p_prompt_ms"]["value"] / N["ours.720p_step_ms"]["value"]), "%", "derived", "720p prompt phase / median step")

# The 540p profile: GPU time per graph from GGML_VK_PERF_LOGGER
graphs, cur = [], None
for line in open(RES / "profile" / "perf.txt"):
    m = re.match(r"== graph \d+: total ([\d.]+) ms", line)
    if m:
        cur = {"ms": float(m.group(1)), "vision": False, "lines": []}
        graphs.append(cur)
    elif cur is not None:
        cur["lines"].append(line)
        if "q(72,2040" in line:
            cur["vision"] = True
vision = [g["ms"] for g in graphs if g["vision"]]
prefill = [g["ms"] for g in graphs if not g["vision"] and g["ms"] > 400]
put("ours.540p_vision_ms", round(statistics.median(vision)), "ms", "ours", "profile/perf.txt: vision encoder graph, median")
put("ours.540p_llm_prefill_ms", round(statistics.median(prefill)), "ms", "ours", "profile/perf.txt: LLM prefill graph (510 image tokens), median")
attn = [float(re.search(r"\(([\d.]+) GFLOPS/s\)", l).group(1)) / 1000 for g in graphs if g["vision"]
        for l in g["lines"] if "FLASH_ATTN_EXT" in l and "q(72,2040" in l]
put("ours.vision_attn_tflops", round(statistics.median(attn), 2), "TFLOP/s", "ours", "profile/perf.txt: vision attention, head size 72")
mm = [(float(m.group(2)), float(m.group(1))) for g in graphs if not g["vision"] and g["ms"] > 400 for l in g["lines"]
      if l.lstrip().startswith("MUL_MAT ") and (m := re.search(r"= ([\d.]+) us \(([\d.]+) GFLOPS/s\)", l))]
put("ours.llm_prefill_matmul_tflops", round(sum(g * t for g, t in mm) / sum(t for _, t in mm) / 1000, 1), "TFLOP/s",
    "ours", "profile/perf.txt: LLM prefill matmuls (q4_K/q6_K), throughput weighted by time; matmul time only")

tb = load("phase1/torchbench.json")
put("ours.torch_bf16_best_tflops", max(v["bf16"]["tflops"] for v in tb["gemm"].values()), "TFLOP/s", "ours", "phase1/torchbench.json: best BF16 GEMM in PyTorch ROCm")
put("ours.torch_fp16_best_tflops", max(v["fp16"]["tflops"] for v in tb["gemm"].values()), "TFLOP/s", "ours", "phase1/torchbench.json: best FP16 GEMM in PyTorch ROCm")

# Live play at 540p (EN model): per-run median step while in play
segs = [json.loads(l) for l in open(RES / "phase2b" / "playsegs.jsonl")]
DEFAULT = lambda s: (s["args"]["frame_size"] == "960x540" and s["model"].startswith("Lumine2-EN")
                     and s["args"]["rounds"] == 4)
live540 = [s["play_median_ms"] for s in segs if s.get("play_median_ms") and DEFAULT(s)]
put("ours.540p_live_min_ms", min(live540), "ms", "ours", "phase2b/playsegs.jsonl: lowest per-run median step in play, 540p EN runs")
put("ours.540p_live_max_ms", max(live540), "ms", "ours", "same, highest")
live_runs = [s["run"] for s in segs if s.get("play_median_ms") and DEFAULT(s)]
peak_ctx = max(r["cache_n"] + r["prompt_n"] for run in live_runs
               for r in map(json.loads, open(RES / "runs" / f"{run}.steps.jsonl")))
put("ours.540p_live_peak_ctx_k", round(peak_ctx / 1000), "K tokens", "ours", "runs/<run>.steps.jsonl: highest cache_n + prompt_n in the live 540p runs")
put("ours.540p_live_runs", len(live540), "runs", "ours", "runs in the live 540p rows")
put("ours.540p_live_median_ms", statistics.median(live540), "ms", "ours", f"same, median of {len(live540)} runs (540p, EN model, 4 thought rounds)")
played = [s for s in segs if s["run"] in ("20261207-202154", "20261207-203359", "20261207-205252",
                                          "20261207-211039", "20261207-212824", "20261207-213729")]
outside = 400 * len(played) - sum(s["play_steps"] for s in played)
put("ours.outside_play_steps", outside, "steps", "ours", f"phase2b/playsegs.jsonl: steps outside play in the {len(played)} first-pass runs that played, 400 steps each")
put("ours.outside_play_total", 400 * len(played), "steps", "ours", "same runs, all steps")
put("ours.menu_share_pct", round(100 * outside / (400 * len(played))), "%", "derived", "outside_play_steps / outside_play_total")
first = [s for s in segs if s["run"] in ("20261207-202154", "20261207-203359", "20261207-204624", "20261207-205252", "20261207-210326",
                                         "20261207-211039", "20261207-212205", "20261207-212824", "20261207-213729", "20261207-214756")]
put("ours.played_runs", len(played), "runs", "ours", "first-pass runs that reached play")
put("ours.firstpass_runs", len(first), "runs", "ours", "first-pass runs in all")
put("ours.unplayed_runs", len(first) - len(played), "runs", "ours", "first-pass runs that never left the menus")
put("ours.menu_share_all_pct", round(100 * (400 * len(first) - sum(s["play_steps"] for s in first)) / (400 * len(first))), "%", "derived",
    f"phase2b/playsegs.jsonl: all {len(first)} first-pass runs, counting the ones that never reached play")
put("ours.lb_clicks_max", max(s.get("lb", 0) for s in segs if s["run"][-6:] in ("202154", "213729", "203359", "223925", "230104")), "clicks", "ours", "phase2b/playsegs.jsonl: most LB clicks in play in one default run")
put("ours.lb_clicks_min", min(s.get("lb", 0) for s in segs if s["run"][-6:] in ("202154", "213729", "203359", "223925", "230104")), "clicks", "ours", "phase2b/playsegs.jsonl: fewest")
tsv = [l.split("\t") for l in open(RES / "phase2b" / "runs.tsv").read().splitlines()[1:]]
p450 = [r for r in tsv if r[2] == "800x450"]
m540 = [r for r in tsv if r[0][-6:] in ("202154", "210326", "213729", "223925", "230104")]
put("ours.p450_reached", sum(r[7] != "-" for r in p450), "runs", "ours", "phase2b/runs.tsv: 450p runs that reached gameplay")
put("ours.p450_runs", len(p450), "runs", "ours", "phase2b/runs.tsv: 450p runs")
put("ours.p540_reached", sum(r[7] != "-" for r in m540), "runs", "ours", "phase2b/runs.tsv: 540p runs under the flags the 450p runs used")
put("ours.p540_runs", len(m540), "runs", "ours", "phase2b/runs.tsv: those 540p runs")
put("ours.vram_card_mib", s540["vram_mib"], "MiB", "ours", "phase2/res_540_a.json: whole card in use during the replay (sysfs), desktop included")

# Game speed, from the in-game timer read off frames (+/- 1 s), RESULTS.md tables.
# (label, slowdown, looks per game second, steps in the stretch, run and stretch)
LADDER = [
    ("Morning baseline: step mode + time shim", 10.6, 5.0, 75, "run 141849, steps 125-200"),
    ("Same code, afternoon control", 11.8, 4.7, 28, "run 163554, steps 121-149"),
    ("+ overlap, repeat auto, image cache; clicking", 7.5, 4.0, 24, "run 165341, steps 146-170"),
    ("+ same build; walking", 4.5, 2.75, 33, "run 165341, steps 296-329"),
]
for i, (label, slow, looks, steps, where) in enumerate(LADDER):
    game_s = steps / looks
    put(f"ours.ladder_{i}_slowdown", slow, "x slower than real time", "timer", f"{label}: {where}")
    put(f"ours.ladder_{i}_looks", looks, "looks per game second", "timer", where)
    put(f"ours.ladder_{i}_timer_err_pct", round(100 / game_s), "%", "derived", f"+/- 1 s on about {game_s:.0f} s of game time")
walk = [json.loads(l) for l in open(RES / "runs" / "20261207-165341.steps.jsonl")]
walk = [r for r in walk if 296 <= r["step"] <= 329]
walk_real = (walk[-1]["t_capture"] - walk[0]["t_capture"]) / 1000
walk_steps = len(walk) - 1
put("ours.walk_real_step_ms", round(1000 * walk_real / walk_steps), "ms", "ours", "runs/20261207-165341.steps.jsonl, steps 296-329: real time per step between captures")
put("ours.walk_full_look_rate_slowdown", round(walk_real / walk_steps / 0.2, 1), "x", "derived", "that step time at one look per 200 ms of game time")
put("ours.walk_logged_slowdown", round(walk_real / (0.2 * sum(r["slots"] for r in walk[1:])), 1), "x", "derived", "real time over the logged 200 ms action slots in the stretch (repeat auto plays two on some steps)")
PLAY = {"202154": 7.0, "213729": 5.6, "203359": 6.6, "223925": 7.1, "230104": 6.4}
RUNFLAGS = {"202154": "no forced thoughts", "213729": "Space at start", "203359": "forced thoughts",
            "223925": "forced thoughts, Space at start", "230104": "forced thoughts, Space at start; on 223925's leftover server"}
whole = {}
for run in PLAY:
    rows = [json.loads(l) for l in open(RES / "runs" / f"20261207-{run}.steps.jsonl")]
    caps = [r["t_capture"] for r in rows if r.get("t_capture") is not None]
    whole[run] = round((caps[-1] - caps[0]) / 1000 / (0.2 * sum(r["slots"] for r in rows)), 1)
    put(f"ours.whole_slowdown_{run}", whole[run], "x", "derived", f"runs/20261207-{run}.steps.jsonl: whole run, real time over logged 200 ms action slots, menus included")
    put(f"ours.play_slowdown_{run}", PLAY[run], "x", "timer", f"run {run} ({RUNFLAGS[run]}): in-play stretches, game time read off the in-game timer")
put("ours.whole_slowdown_min", min(whole.values()), "x", "derived", "lowest of the whole-run figures above")
put("ours.whole_slowdown_max", max(whole.values()), "x", "derived", "highest of the whole-run figures above")
put("ours.play_slowdown_min", min(PLAY.values()), "x", "timer", "in-play game speed, fastest of the default-arm runs (540p, EN, 4 rounds)")
put("ours.play_slowdown_max", max(PLAY.values()), "x", "timer", "same, slowest")
put("ours.best_life_s", 125, "s", "timer", "run 182139: alive at 2:05 when the 650-step run ended")
put("ours.best_forced_life_s", 95, "s", "timer", "run 230104: alive at 1:35 when the 400-step run ended")
lv = sorted(RES.glob("phase2b/lvhist_*.json"))
put("ours.levelup_wordings", len({f.stem.split("_")[1] for f in lv}), "wordings", "ours", "phase2b/lvhist_<wording>_s<seed>.json")
put("ours.levelup_seeds", len({f.stem.split("_")[2] for f in lv}), "seeds", "ours", "phase2b/lvhist_<wording>_s<seed>.json")
put("ours.levelup_probes", len(lv), "probes", "ours", "phase2b/lvhist_*.json: 4 instruction wordings x 3 seeds on level-up frames")
put("ours.levelup_enter", sum(any(any("Enter" in c for c in r.get("chunks", [])) for r in json.load(open(f))["steps"]) for f in lv),
    "probes", "ours", "probes in which Lumine pressed Enter at all")

# --- Derived -------------------------------------------------------------------
def ratio(key, a, b, note):
    return put(key, round(N[a]["value"] / N[b]["value"], 1), "x", "derived", f"{a} / {b}: {note}")


put("budget_ms", 200, "ms", "report", "§6: one frame every 200 ms (5 Hz)")
ratio("gap.720p_vs_budget", "ours.720p_step_ms", "budget_ms", "our 720p step against the 200 ms budget")
ratio("gap.540p_live_vs_budget", "ours.540p_live_median_ms", "budget_ms", "our 540p step in live play against the budget")
ratio("gap.720p_vs_5090_1k", "ours.720p_step_ms", "their.r3_5090_1k_ms", "both at short context (ours ~2K, theirs 1K)")
ratio("gap.720p_vs_5090_123k", "ours.720p_step_ms", "their.r3_5090_123k_ms", "theirs at 123K context, ours ~2K: flatters us")
ratio("gap.720p_vs_7900xtx", "ours.720p_step_ms", "pr10.xtx_720p_median_ms", "both 720p, short context; different engines")
put("their.r3_5090_vit_prefill_ms", N["their.r3_5090_vit_ms"]["value"] + N["their.r3_5090_prefill_ms"]["value"], "ms", "derived", "ViT + LLM prefill, R3 row")
ratio("gap.prefill", "ours.720p_prompt_ms", "their.r3_5090_vit_prefill_ms", "image + prefill; theirs at 123K, ours ~2K")
put("ours.720p_ms_per_token", round(N["ours.720p_gen_ms"]["value"] / N["ours.720p_gen_tokens"]["value"], 2), "ms/token", "derived", "720p decode / tokens")
put("their.r3_5090_ms_per_token", round(N["their.r3_5090_decode_ms"]["value"] / N["their.decode_tokens"]["value"], 2), "ms/token", "derived", "R3 decode / 20 tokens")
ratio("gap.decode_per_token", "ours.720p_ms_per_token", "their.r3_5090_ms_per_token", "both with MTP drafting; theirs at 123K")
ratio("hw.bw_5090_vs_ours", "hw.rtx_5090_d_v2.bandwidth_gbs", "hw.rx_6700_xt_ours.bandwidth_gbs", "pin bandwidth, same basis")
ratio("hw.bf16_5090_vs_fp16_ours", "hw.rtx_5090_d_v2.fp16_tflops", "hw.rx_6700_xt_ours.fp16_tflops", "5090 dense BF16 tensor vs 6700 XT FP16 vector: each card's best half-precision path")
ratio("hw.fp8_5090_vs_fp16_ours", "hw.rtx_5090_d_v2.fp8_tflops", "hw.rx_6700_xt_ours.fp16_tflops", "5090 dense FP8 tensor vs 6700 XT FP16 vector: the format their engine runs in")
ratio("hw.bw_7900_vs_ours", "hw.rx_7900_xtx.bandwidth_gbs", "hw.rx_6700_xt_ours.bandwidth_gbs", "AMD pages, same basis")
ratio("hw.fp16vec_7900_vs_ours", "hw.rx_7900_xtx.fp16_vector_tflops", "hw.rx_6700_xt_ours.fp16_tflops", "AMD pages, FP16 vector, same basis")
put("ours.llm_prefill_pct_peak", round(100 * N["ours.llm_prefill_matmul_tflops"]["value"] / N["hw.rx_6700_xt_ours.fp16_tflops"]["value"]), "%", "derived", "LLM prefill matmul TFLOP/s / FP16 vector peak (AMD's basis, not a roofline)")
put("ours.vision_attn_pct_peak", round(100 * N["ours.vision_attn_tflops"]["value"] / N["hw.rx_6700_xt_ours.fp16_tflops"]["value"]), "%", "derived", "vision attention TFLOP/s / FP16 vector peak")

# --- Outputs -------------------------------------------------------------------
(HERE / "numbers.json").write_text(json.dumps({"sources": SOURCES, "numbers": N}, indent=1, ensure_ascii=False) + "\n")


def csv_out(name, header, rows):
    with open(HERE / name, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


v = lambda k: N[k]["value"]
csv_out("gap.csv", ["measure", "times"], [
    ["Prompt phase (theirs at 123K)", v("gap.prefill")],
    ["Decode per token (theirs at 123K)", v("gap.decode_per_token")],
    ["Whole step (theirs at 1K)", v("gap.720p_vs_5090_1k")],
])
csv_out("ladder.csv", ["stage", "slowdown"], [[l, sl] for l, sl, *_ in LADDER])
print(f"{len(N)} numbers, 2 CSVs")
