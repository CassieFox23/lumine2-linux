# Lumine 2 on a 12 GB RDNA2 card: a case study

Lumine 2 is an open game agent that watches the screen and plays with keyboard and mouse. It was built to run in real time on an RTX 5090 D v2 or an H100. This study runs it on an AMD Radeon RX 6700 XT (12 GB, RDNA2) under Linux, and measures how far that card is from what the model was built for.

The charts and comparison tables are in [case-study.html](case-study.html): download it and open it in a browser. This page carries the same numbers as plain tables. Both are generated from [`case-study/numbers.json`](case-study/numbers.json), which names the source of every number.

## In short

- At the trained 720p, one look takes **{{ours.720p_step_ms}} ms**: {{gap.720p_vs_budget}}x the 200 ms budget. At 540p in live play the median is {{ours.540p_live_median_ms}} ms ({{gap.540p_live_vs_budget}}x).
- At similar short context, the RTX 5090 D v2 takes {{their.r3_5090_1k_ms}} ms, {{gap.720p_vs_5090_1k}}x faster. An RX 7900 XTX running upstream's own engine takes {{pr10.xtx_720p_median_ms}} ms, {{gap.720p_vs_7900xtx}}x faster.
- The gap is mostly image encoding and prefill: {{gap.prefill}}x, even with the 5090 at 123K context. Here, LLM prefill matmuls already reach {{ours.llm_prefill_pct_peak}}% of the card's FP16 vector peak, and AMD lists no matrix or 8-bit peak for this card.
- So Lumine plays here only with the game paused between looks: 1/{{ours.play_slowdown_min}} to 1/{{ours.play_slowdown_max}} speed in play, across the {{ours.540p_live_runs}} default live runs.

Each number is sourced in the sections below.

## What Lumine 2 was built for

From the technical report (arXiv 2612.02332v1) and the upstream README at 9c0ab7e:

- **The model.** Qwen3.5-9B, a hybrid of 24 Gated DeltaNet layers and 8 full-attention layers (report §6.1). It sees 720p frames at 5 Hz, {{their.frame_tokens}} visual tokens each, and acts at 30 Hz (§3, §6.2).
- **The budget.** Every routine turn must finish within 200 ms, while the game keeps running (§6).
- **The engine.** A custom single-session server with FP8 weights and KV cache, CUDA graphs and multi-token-prediction drafting (§6.2). Its SASH context keeps up to 120 recent frames and 15 thought episodes in 128K tokens (§6.1).
- **The hardware.** The server needs an RTX 50-series, RTX 40-series or H100, CUDA 13, and at least {{their.min_vram_gb}} GB of VRAM (README).
- **The speed.** On the RTX 5090 D v2, an action turn takes {{their.r3_5090_1k_ms}} ms at 1K context and {{their.r3_5090_123k_ms}} ms at 123K. Live, sharing the GPU with a game, it averages {{their.live_5090_mean_ms}} ms, and {{their.live_5090_within_budget_pct}}% of turns finish in time (§6.2). One H100 NVL takes {{their.r3_h100_123k_ms}} ms at 123K (Fig. 7).
- **The training.** {{their.train_h100s}} H100s for {{their.train_hours_cpt}} hours, then {{their.train_hours_reason}} hours of reasoning training (Table 2).

## The box

| Part | What |
| --- | --- |
| GPU | AMD Radeon RX 6700 XT, 12 GB GDDR6, RDNA2 (gfx1031) |
| CPU and memory | AMD Ryzen 9 5900X, 32 GB DDR4-3600 |
| OS | Nobara 44 (Fedora-based), kernel 7.3.7, Mesa 26.3.1, gamescope 3.16.23 |
| Engine | llama.cpp at a105b1924, Vulkan build, with this repo's image-cache patch |
| Model | Lumine2-EN, mradermacher i1-Q4_K_M GGUF, with the f16 vision projector |

## How long one look takes

| Setup | Frames | Context | Tokens out | Median step |
| --- | --- | --- | --- | --- |
| RTX 5090 D v2, official engine (R3) | 720p | 1K | 20 | {{their.r3_5090_1k_ms}} ms |
| RTX 5090 D v2, official engine (R3) | 720p | 123K | 20 | {{their.r3_5090_123k_ms}} ms |
| H100 NVL, official engine (R3) | 720p | 123K | 20 | {{their.r3_h100_123k_ms}} ms |
| RTX 5090 D v2, BF16 eager baseline (R0) | 720p | 123K | 20 | {{their.r0_5090_123k_ms}} ms |
| RX 7900 XTX, upstream engine on ROCm | 720p | under 12K | 13 | {{pr10.xtx_720p_median_ms}} ms |
| **RX 6700 XT, this client** | 720p | about 2K | 14 | **{{ours.720p_step_ms}} ms** |
| RX 6700 XT, this client | 540p | about 2K | 14 | {{ours.540p_step_ms}} ms |
| RX 6700 XT, live play, {{ours.540p_live_runs}} runs | 540p | up to {{ours.540p_live_peak_ctx_k}}K | varies | {{ours.540p_live_min_ms}} to {{ours.540p_live_max_ms}} ms |

Upstream rows are theirs: the report's Fig. 7 and §6.2, and PR #10. Our 720p and 540p rows replay the same 60 gameplay frames at temperature 0, with no history, on the patched server. A second 720p pass gave {{ours.720p_step_b_ms}} ms (`results/2026-12-07/phase2/res_720_*.json`). The live row is the median step while in play, per run, from `phase2b/playsegs.jsonl`; the context peak is from the runs' step logs.

Our short context flatters us against the 123K rows. At similar short context the 5090 is {{gap.720p_vs_5090_1k}}x faster.

## Where the time goes

| Part of one 720p look | RX 6700 XT (ours) | RTX 5090 D v2 (R3) |
| --- | --- | --- |
| Image encode + LLM prefill | {{ours.720p_prompt_ms}} ms | {{their.r3_5090_vit_prefill_ms}} ms ({{their.r3_5090_vit_ms}} + {{their.r3_5090_prefill_ms}}) |
| Action decode | {{ours.720p_gen_ms}} ms for {{ours.720p_gen_tokens}} tokens | {{their.r3_5090_decode_ms}} ms for {{their.decode_tokens}} tokens |
| Host and request overhead | {{ours.720p_overhead_ms}} ms | {{their.r3_5090_host_ms}} ms |

Ours are medians of each part, so they don't add up to the median step exactly. Theirs are read off the report's Fig. 7.

A 540p frame on this card, from the Vulkan per-op timer (`results/2026-12-07/profile/perf.txt`):

| Part | GPU time |
| --- | --- |
| Vision encoder (27 layers, 2,040 patches) | {{ours.540p_vision_ms}} ms |
| LLM prefill (510 image tokens) | {{ours.540p_llm_prefill_ms}} ms |

From the same profile: LLM prefill matmuls run at {{ours.llm_prefill_matmul_tflops}} TFLOP/s, {{ours.llm_prefill_pct_peak}}% of the card's FP16 vector peak (weighted by time). Vision attention (head size 72) runs at {{ours.vision_attn_tflops}} TFLOP/s, {{ours.vision_attn_pct_peak}}%. Upstream's whole turn reaches {{their.sol_e2e_pct}}% of its own roofline (report Table 6), a different measure from our share of a vendor peak.

## How much of the gap is the hardware

Measured against the RTX 5090 D v2's official engine:

| Measure | Times slower |
| --- | --- |
| Image encode + prefill (theirs at 123K) | {{gap.prefill}} |
| Decode, per token (theirs at 123K) | {{gap.decode_per_token}} |
| Whole step (theirs at 1K) | {{gap.720p_vs_5090_1k}} |

Computed from the figures in [The cards on paper](#the-cards-on-paper), each on its own basis:

| Ratio | Times |
| --- | --- |
| 5090 FP8 tensor (dense) / 6700 XT FP16 vector | {{hw.fp8_5090_vs_fp16_ours}} |
| 5090 BF16 tensor (dense) / 6700 XT FP16 vector | {{hw.bf16_5090_vs_fp16_ours}} |
| 5090 / 6700 XT memory bandwidth | {{hw.bw_5090_vs_ours}} |
| 7900 XTX / 6700 XT FP16 vector | {{hw.fp16vec_7900_vs_ours}} |
| 7900 XTX / 6700 XT memory bandwidth | {{hw.bw_7900_vs_ours}} |

The prefill gap sits between the BF16 and FP8 compute ratios, and the per-token decode gap sits near the bandwidth ratio. That may be chance: weight bits, accepted draft tokens and context all differ between the two setups. Treat it as an observation.

## The cards on paper

| Card | Half precision peak | FP8 or INT8 peak | Bandwidth | VRAM | Source |
| --- | --- | --- | --- | --- | --- |
| RX 6700 XT (ours) | {{hw.rx_6700_xt_ours.fp16_tflops}} TFLOPS, FP16 vector | none listed | {{hw.rx_6700_xt_ours.bandwidth_gbs}} GB/s | {{hw.rx_6700_xt_ours.vram_gb}} GB | AMD product page |
| RX 7900 XTX | {{hw.rx_7900_xtx.fp16_tflops}} TFLOPS, FP16 matrix | {{hw.rx_7900_xtx.fp8_tflops}} TOPS, INT8 matrix | {{hw.rx_7900_xtx.bandwidth_gbs}} GB/s | {{hw.rx_7900_xtx.vram_gb}} GB | AMD product page |
| RTX 5090 D v2 | {{hw.rtx_5090_d_v2.fp16_tflops}} TFLOPS, BF16 tensor, dense | {{hw.rtx_5090_d_v2.fp8_tflops}} TFLOPS, FP8 tensor, dense | {{hw.rtx_5090_d_v2.bandwidth_gbs}} GB/s | {{hw.rtx_5090_d_v2.vram_gb}} GB | report App. B.2 |
| H100 NVL | {{hw.h100_nvl.fp16_tflops}} TFLOPS, with sparsity | {{hw.h100_nvl.fp8_tflops}} TFLOPS, with sparsity | {{hw.h100_nvl.bandwidth_gbs}} GB/s | {{hw.h100_nvl.vram_gb}} GB | NVIDIA product page |

Vendor pages read 8 Dec 2026. AMD's RX 7900 XTX page also lists an FP16 vector peak of {{hw.rx_7900_xtx.fp16_vector_tflops}} TFLOPS, the same basis as the 6700 XT's.

## Why not run the official engine here

| | Official engine (SASH) | llama.cpp Vulkan, this card |
| --- | --- | --- |
| Weights | FP8; GPUs without FP8 fall back to BF16 | Q4_K_M GGUF |
| Half precision on this card | BF16 at {{ours.torch_bf16_best_tflops}} TFLOP/s at best in PyTorch ROCm; FP16 {{ours.torch_fp16_best_tflops}} | FP16 matmuls through Vulkan |
| Kernels | Triton fails to compile for this card | built in |
| INT8 matmul, the 12 GB NVIDIA route | `torch._int_mm` stops with a hipBLASLt error | not needed |
| Memory | {{pr10.xtx_peak_vram_gib}} GiB peak on an RX 7900 XTX | {{ours.vram_card_mib}} MiB in use on the whole card during a replay |
| 720p step | {{pr10.xtx_720p_median_ms}} ms on an RX 7900 XTX | {{ours.720p_step_ms}} ms here |

Our speed numbers are from `results/2026-12-07/phase1/torchbench.json` (PyTorch 2.15 with HIP 7.15). The {{pr10.xtx_peak_vram_gib}} GiB peak is PR #10's; our {{ours.vram_card_mib}} MiB is from `phase2/res_540_a.json`, read from the card's own counter. Upstream merged experimental ROCm support for RDNA 3 on 7 Dec 2026 (PR #10). It was not tried here with upstream's installer; the memory peak and the Triton failure rule it out on 12 GB.

A 12 GB NVIDIA port is in review upstream (PR #24, RTX 3080 Ti): it allocates {{pr24.w4a16_alloc_gb}} GB with W4A16 weights, or {{pr24.int8w4a16_alloc_gb}} GB with INT8 and W4A16. No step time is posted there yet. The primitives that port relies on, `torch._int_mm` and Triton, both failed on this card in a small test (`torchbench.json`).

## What had to change on this side

- **A Linux client.** Upstream's client was Windows-only when this started. It gained an experimental Linux mode on 7 Dec 2026, which captures the desktop and sends input through a virtual device in real time. This client takes another route:
  - the game runs in a **headless gamescope**, and frames come off its PipeWire stream;
  - input goes by XTest **only to that gamescope's own display**, so a wrong action can't reach the desktop;
  - the pointer is drawn onto each frame, because the stream leaves it out and the model trained with one.
- **Step mode.** A real-time loop can't work at {{ours.720p_step_ms}} ms a look. The client pauses the game while the model thinks, then lets it run for one 200 ms action. A small preloaded shim hides the paused time from the game's clock.
- **llama.cpp instead of the official engine**, on Vulkan. The ROCm build of llama.cpp was slower here: {{ours.720p_rocm_ms}} ms against {{ours.720p_hist_stock_ms}} ms at 720p (stock servers, 12 steps, `results/2026-12-07/sweep/`), and it only ran with `-fa off --image-max-tokens 1024`.

## What software won back

| Stage | Slower than real time | Looks per game second | Timer error |
| --- | --- | --- | --- |
| Morning baseline: step mode and time shim | {{ours.ladder_0_slowdown}}x | {{ours.ladder_0_looks}} | ±{{ours.ladder_0_timer_err_pct}}% |
| Same code, afternoon control | {{ours.ladder_1_slowdown}}x | {{ours.ladder_1_looks}} | ±{{ours.ladder_1_timer_err_pct}}% |
| Overlap, adaptive repeat, image cache; Lumine clicking | {{ours.ladder_2_slowdown}}x | {{ours.ladder_2_looks}} | ±{{ours.ladder_2_timer_err_pct}}% |
| Same build; Lumine walking | {{ours.ladder_3_slowdown}}x | {{ours.ladder_3_looks}} | ±{{ours.ladder_3_timer_err_pct}}% |

Runs and stretches, from `RESULTS.md` (Phase 1 live runs): 141849 steps 125–200; 163554 steps 121–149; 165341 steps 146–170 and 296–329. Game time is read off the in-game timer in saved frames, ±1 s. Part of the walking gain is looking less often; at the full look rate that stretch would be {{ours.walk_full_look_rate_slowdown}}x slower than real time.

- **Overlap**: while the action is plain held movement, the game plays it as the model reads the next frame.
- **Adaptive repeat**: a repeated movement is held for a second 200 ms slot during that wait.
- **Image cache** (`patches/llama-server-image-cache.patch`): llama-server keeps decoded, preprocessed and encoded frames instead of redoing them every request. A seeded 150-step replay chose the same actions as the stock server (`phase1/seeded_*.json`).
- **64 context checkpoints**, so the save point after old thoughts survives a full window.

Frame size trades speed for faithfulness. Same 60 frames, temperature 0, no history (`phase2/res_*.json`); matching is the share of 33 ms key chunks equal to the 720p run's:

| Frames | Median step | Key chunks matching 720p |
| --- | --- | --- |
| 720p | {{ours.720p_step_ms}} ms | {{ours.agree_720p_vs_720p:.3f}} (second pass) |
| 540p | {{ours.540p_step_ms}} ms | {{ours.agree_540p_vs_720p:.3f}} |
| 450p | {{ours.450p_step_ms}} ms | {{ours.agree_450p_vs_720p:.3f}} |

540p stays the default: live, 450p reached gameplay in fewer runs. Other 4-bit quants were no faster than Q4_K_M at 540p ({{ours.quant_q4_k_m_ms}} ms, `phase1/quant_*_a.json`): Q4_K_S {{ours.quant_q4_k_s_ms}}, IQ4_XS {{ours.quant_iq4_xs_ms}}, Q4_0 {{ours.quant_q4_0_ms}}.

## How it plays at a fraction of real time

| | Report (H100 inference) | This card |
| --- | --- | --- |
| Model | Lumine2 | Lumine2-EN, which "has **not** been through the full evaluation in the technical report" (its model card) |
| Weights and KV cache | FP8 weights, BF16 KV cache | Q4_K_M weights |
| Action sampling | top-p 0.99 | top-p 0.95 |
| Recent frames kept | 120 | 24 |
| Frame size | 720p | 540p |
| Game clock | real time | paused between looks |
| Vampire Survivors | about {{their.vs_survive_min}} minutes (§8.2) | best lives {{ours.best_life_s}} s (run 182139) and {{ours.best_forced_life_s}} s (run 230104), both cut off by the step cap |

The setups differ in too many ways to compare play directly; this is not a hardware result.

In play, the {{ours.540p_live_runs}} default runs (540p, 4 thought rounds) ran at 1/{{ours.play_slowdown_min}} to 1/{{ours.play_slowdown_max}} of real speed, read off the in-game timer (`RESULTS.md`, Phase 2 live runs).

- {{ours.menu_share_pct}}% of steps fell outside play ({{ours.outside_play_steps}} of {{ours.outside_play_total}}, the six first-pass runs that reached play, `phase2b/playsegs.jsonl`): menus, character select and death screens.
- Lumine waits on start screens unless it stops to think. Forcing a thought, or pressing Space once at start, gets it past them.
- On level-up screens it mouses over the cards to read them. No instruction wording got it to press Enter: {{ours.levelup_enter}} of {{ours.levelup_probes}} probes (`phase2b/lvhist_*.json`).
- Spelling out the controls in the instruction mattered. Without it, Lumine clicked to "attack" in a game whose weapons fire on their own.

## Lessons for RDNA2 and other cards below the floor

- **Vulkan beat ROCm** for llama.cpp on this card.
- **The card's FP16 vector path is what there is.** AMD lists no matrix or 8-bit peak for it, BF16 ran at {{ours.torch_bf16_best_tflops}} TFLOP/s in PyTorch, and llama.cpp's prefill matmuls already reach {{ours.llm_prefill_pct_peak}}% of the FP16 vector peak.
- **Vision attention is the soft spot**: {{ours.vision_attn_pct_peak}}% of peak, against {{ours.llm_prefill_pct_peak}}% for LLM prefill matmuls.
- **Pausing the game is what makes it playable.** Below real time, a step mode and a clock shim matter more than any single speedup.
- **Menus cost more than speed.** Over half the steps went to screens outside play.

## Not measured yet

- Every step-time row from one session on one build.
- A run long enough to reach a level-up with forced thoughts on.
- Actions sampled at top-p 0.99, as the report does.
- The original Lumine2 with Chinese prompts (the report says the Chinese prompt works better).
- Faster Vulkan kernels for vision attention.

## Reproduce

The client's usage is in the [README](../README.md). The day's notes, run by run, are in [`results/2026-12-07/RESULTS.md`](../results/2026-12-07/RESULTS.md). To rebuild this page and its numbers from the committed results:

```bash
python3 docs/case-study/numbers.py && python3 docs/case-study/render.py
```

The HTML page is then built with [Archify](https://github.com/tt-a1i/archify):

```bash
node <archify>/bin/archify.mjs finalize explainer docs/case-study/case-study.archify.md docs/case-study.html
```

## Sources

- [Lumine 2 technical report](https://arxiv.org/abs/2612.02332), arXiv 2612.02332v1
- [LumineResearch/Lumine2 README](https://github.com/LumineResearch/Lumine2/blob/9c0ab7ea833663fde46939a7f632b48f2326f7bd/README.md) at 9c0ab7e
- [PR #10](https://github.com/LumineResearch/Lumine2/pull/10): experimental AMD ROCm support
- [PR #24](https://github.com/LumineResearch/Lumine2/pull/24): Ampere INT8 and W4A16 backend
- [Lumine2-EN model card](https://huggingface.co/LumineResearch/Lumine2-EN)
- [AMD Radeon RX 6700 XT specifications](https://www.amd.com/en/products/graphics/desktops/radeon/6000-series/amd-radeon-rx-6700-xt.html)
- [AMD Radeon RX 7900 XTX specifications](https://www.amd.com/en/products/graphics/desktops/radeon/7000-series/amd-radeon-rx-7900xtx.html)
- [NVIDIA H100 specifications](https://www.nvidia.com/en-us/data-center/h100/), H100 NVL column

Upstream, vendor and report numbers were read on 8 Dec 2026. Our measurements are from 7 Dec 2026.
