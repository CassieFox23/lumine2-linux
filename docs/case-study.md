# Lumine 2 on a 12 GB RDNA2 card: a case study

Lumine 2 is an open game agent that watches the screen and plays with keyboard and mouse. It was built to run in real time on an RTX 5090 D v2 or an H100. This study runs it on an AMD Radeon RX 6700 XT (12 GB, RDNA2) under Linux, and measures how far that card is from what the model was built for.

The charts and comparison tables are in [case-study.html](case-study.html): download it and open it in a browser. This page carries the same numbers as plain tables. Both are generated from [`case-study/numbers.json`](case-study/numbers.json), which names the source of every number.

## In short

- At the trained 720p, one look takes **1,811 ms**: 9.1x the 200 ms budget. At 540p in live play the median is 1,577 ms (7.9x).
- At similar short context, the RTX 5090 D v2 takes 120 ms, 15.1x faster. An RX 7900 XTX running upstream's own engine takes 865 ms, 2.1x faster.
- The gap is mostly image encoding and prefill: 17.4x, even with the 5090 at 123K context. Here, LLM prefill matmuls already reach 55% of the card's FP16 vector peak, and AMD lists no matrix or 8-bit peak for this card.
- So Lumine plays here only with the game paused between looks: 1/5.6 to 1/7.1 speed in play, across the 5 default live runs.

Each number is sourced in the sections below.

## What Lumine 2 was built for

From the technical report (arXiv 2612.02332v1) and the upstream README at 9c0ab7e:

- **The model.** Qwen3.5-9B, a hybrid of 24 Gated DeltaNet layers and 8 full-attention layers (report §6.1). It sees 720p frames at 5 Hz, 880 visual tokens each, and acts at 30 Hz (§3, §6.2).
- **The budget.** Every routine turn must finish within 200 ms, while the game keeps running (§6).
- **The engine.** A custom single-session server with FP8 weights and KV cache, CUDA graphs and multi-token-prediction drafting (§6.2). Its SASH context keeps up to 120 recent frames and 15 thought episodes in 128K tokens (§6.1).
- **The hardware.** The server needs an RTX 50-series, RTX 40-series or H100, CUDA 13, and at least 16 GB of VRAM (README).
- **The speed.** On the RTX 5090 D v2, an action turn takes 120 ms at 1K context and 156 ms at 123K. Live, sharing the GPU with a game, it averages 136 ms, and 99.6% of turns finish in time (§6.2). One H100 NVL takes 100 ms at 123K (Fig. 7).
- **The training.** 256 H100s for 250 hours, then 21 hours of reasoning training (Table 2).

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
| RTX 5090 D v2, official engine (R3) | 720p | 1K | 20 | 120 ms |
| RTX 5090 D v2, official engine (R3) | 720p | 123K | 20 | 156 ms |
| H100 NVL, official engine (R3) | 720p | 123K | 20 | 100 ms |
| RTX 5090 D v2, BF16 eager baseline (R0) | 720p | 123K | 20 | 745 ms |
| RX 7900 XTX, upstream engine on ROCm | 720p | under 12K | 13 | 865 ms |
| **RX 6700 XT, this client** | 720p | about 2K | 14 | **1,811 ms** |
| RX 6700 XT, this client | 540p | about 2K | 14 | 1,190 ms |
| RX 6700 XT, live play, 5 runs | 540p | up to 17K | varies | 1,498 to 1,589 ms |

Upstream rows are theirs: the report's Fig. 7 and §6.2, and PR #10. Our 720p and 540p rows replay the same 60 gameplay frames at temperature 0, with no history, on the patched server. A second 720p pass gave 1,791 ms (`results/2026-12-07/phase2/res_720_*.json`). The live row is the median step while in play, per run, from `phase2b/playsegs.jsonl`; the context peak is from the runs' step logs.

Our short context flatters us against the 123K rows. At similar short context the 5090 is 15.1x faster.

## Where the time goes

| Part of one 720p look | RX 6700 XT (ours) | RTX 5090 D v2 (R3) |
| --- | --- | --- |
| Image encode + LLM prefill | 1,603 ms | 92 ms (22 + 70) |
| Action decode | 154 ms for 14 tokens | 61 ms for 20 tokens |
| Host and request overhead | 30 ms | 3 ms |

Ours are medians of each part, so they don't add up to the median step exactly. Theirs are read off the report's Fig. 7.

A 540p frame on this card, from the Vulkan per-op timer (`results/2026-12-07/profile/perf.txt`):

| Part | GPU time |
| --- | --- |
| Vision encoder (27 layers, 2,040 patches) | 317 ms |
| LLM prefill (510 image tokens) | 517 ms |

From the same profile: LLM prefill matmuls run at 14.5 TFLOP/s, 55% of the card's FP16 vector peak (weighted by time). Vision attention (head size 72) runs at 3.88 TFLOP/s, 15%. Upstream's whole turn reaches 71.7% of its own roofline (report Table 6), a different measure from our share of a vendor peak.

## How much of the gap is the hardware

Measured against the RTX 5090 D v2's official engine:

| Measure | Times slower |
| --- | --- |
| Image encode + prefill (theirs at 123K) | 17.4 |
| Decode, per token (theirs at 123K) | 3.6 |
| Whole step (theirs at 1K) | 15.1 |

Computed from the figures in [The cards on paper](#the-cards-on-paper), each on its own basis:

| Ratio | Times |
| --- | --- |
| 5090 FP8 tensor (dense) / 6700 XT FP16 vector | 20.4 |
| 5090 BF16 tensor (dense) / 6700 XT FP16 vector | 10.2 |
| 5090 / 6700 XT memory bandwidth | 3.5 |
| 7900 XTX / 6700 XT FP16 vector | 2.3 |
| 7900 XTX / 6700 XT memory bandwidth | 2.5 |

The prefill gap sits between the BF16 and FP8 compute ratios, and the per-token decode gap sits near the bandwidth ratio. That may be chance: weight bits, accepted draft tokens and context all differ between the two setups. Treat it as an observation.

## The cards on paper

| Card | Half precision peak | FP8 or INT8 peak | Bandwidth | VRAM | Source |
| --- | --- | --- | --- | --- | --- |
| RX 6700 XT (ours) | 26.43 TFLOPS, FP16 vector | none listed | 384 GB/s | 12 GB | AMD product page |
| RX 7900 XTX | 123 TFLOPS, FP16 matrix | 123 TOPS, INT8 matrix | 960 GB/s | 24 GB | AMD product page |
| RTX 5090 D v2 | 269 TFLOPS, BF16 tensor, dense | 537.9 TFLOPS, FP8 tensor, dense | 1,344 GB/s | 24 GB | report App. B.2 |
| H100 NVL | 1,671 TFLOPS, with sparsity | 3,341 TFLOPS, with sparsity | 3,900 GB/s | 94 GB | NVIDIA product page |

Vendor pages read 8 Dec 2026. AMD's RX 7900 XTX page also lists an FP16 vector peak of 61.4 TFLOPS, the same basis as the 6700 XT's.

## Why not run the official engine here

| | Official engine (SASH) | llama.cpp Vulkan, this card |
| --- | --- | --- |
| Weights | FP8; GPUs without FP8 fall back to BF16 | Q4_K_M GGUF |
| Half precision on this card | BF16 at 5.89 TFLOP/s at best in PyTorch ROCm; FP16 19.18 | FP16 matmuls through Vulkan |
| Kernels | Triton fails to compile for this card | built in |
| INT8 matmul, the 12 GB NVIDIA route | `torch._int_mm` stops with a hipBLASLt error | not needed |
| Memory | 13.13 GiB peak on an RX 7900 XTX | 8,266 MiB in use on the whole card during a replay |
| 720p step | 865 ms on an RX 7900 XTX | 1,811 ms here |

Our speed numbers are from `results/2026-12-07/phase1/torchbench.json` (PyTorch 2.15 with HIP 7.15). The 13.13 GiB peak is PR #10's; our 8,266 MiB is from `phase2/res_540_a.json`, read from the card's own counter. Upstream merged experimental ROCm support for RDNA 3 on 7 Dec 2026 (PR #10). It was not tried here with upstream's installer; the memory peak and the Triton failure rule it out on 12 GB.

A 12 GB NVIDIA port is in review upstream (PR #24, RTX 3080 Ti): it allocates 7.17 GB with W4A16 weights, or 8.16 GB with INT8 and W4A16. No step time is posted there yet. The primitives that port relies on, `torch._int_mm` and Triton, both failed on this card in a small test (`torchbench.json`).

## What had to change on this side

- **A Linux client.** Upstream's client was Windows-only when this started. It gained an experimental Linux mode on 7 Dec 2026, which captures the desktop and sends input through a virtual device in real time. This client takes another route:
  - the game runs in a **headless gamescope**, and frames come off its PipeWire stream;
  - input goes by XTest **only to that gamescope's own display**, so a wrong action can't reach the desktop;
  - the pointer is drawn onto each frame, because the stream leaves it out and the model trained with one.
- **Step mode.** A real-time loop can't work at 1,811 ms a look. The client pauses the game while the model thinks, then lets it run for one 200 ms action. A small preloaded shim hides the paused time from the game's clock.
- **llama.cpp instead of the official engine**, on Vulkan. The ROCm build of llama.cpp was slower here: 3,156 ms against 2,332 ms at 720p (stock servers, 12 steps, `results/2026-12-07/sweep/`), and it only ran with `-fa off --image-max-tokens 1024`.

## What software won back

| Stage | Slower than real time | Looks per game second | Timer error |
| --- | --- | --- | --- |
| Morning baseline: step mode and time shim | 10.6x | 5 | ±7% |
| Same code, afternoon control | 11.8x | 4.7 | ±17% |
| Overlap, adaptive repeat, image cache; Lumine clicking | 7.5x | 4 | ±17% |
| Same build; Lumine walking | 4.5x | 2.75 | ±8% |

Runs and stretches, from `RESULTS.md` (Phase 1 live runs): 141849 steps 125–200; 163554 steps 121–149; 165341 steps 146–170 and 296–329. Game time is read off the in-game timer in saved frames, ±1 s. Part of the walking gain is looking less often; at the full look rate that stretch would be 7.7x slower than real time.

- **Overlap**: while the action is plain held movement, the game plays it as the model reads the next frame.
- **Adaptive repeat**: a repeated movement is held for a second 200 ms slot during that wait.
- **Image cache** (`patches/llama-server-image-cache.patch`): llama-server keeps decoded, preprocessed and encoded frames instead of redoing them every request. A seeded 150-step replay chose the same actions as the stock server (`phase1/seeded_*.json`).
- **64 context checkpoints**, so the save point after old thoughts survives a full window.

Frame size trades speed for faithfulness. Same 60 frames, temperature 0, no history (`phase2/res_*.json`); matching is the share of 33 ms key chunks equal to the 720p run's:

| Frames | Median step | Key chunks matching 720p |
| --- | --- | --- |
| 720p | 1,811 ms | 1.000 (second pass) |
| 540p | 1,190 ms | 0.683 |
| 450p | 909 ms | 0.789 |

540p stays the default: live, 450p reached gameplay in fewer runs. Other 4-bit quants were no faster than Q4_K_M at 540p (1,179 ms, `phase1/quant_*_a.json`): Q4_K_S 1,166, IQ4_XS 1,201, Q4_0 1,155.

## How it plays at a fraction of real time

| | Report (H100 inference) | This card |
| --- | --- | --- |
| Model | Lumine2 | Lumine2-EN, which "has **not** been through the full evaluation in the technical report" (its model card) |
| Weights and KV cache | FP8 weights, BF16 KV cache | Q4_K_M weights |
| Action sampling | top-p 0.99 | top-p 0.95 |
| Recent frames kept | 120 | 24 |
| Frame size | 720p | 540p |
| Game clock | real time | paused between looks |
| Vampire Survivors | about 5 minutes (§8.2) | best lives 125 s (run 182139) and 95 s (run 230104), both cut off by the step cap |

The setups differ in too many ways to compare play directly; this is not a hardware result.

In play, the 5 default runs (540p, 4 thought rounds) ran at 1/5.6 to 1/7.1 of real speed, read off the in-game timer (`RESULTS.md`, Phase 2 live runs).

- 56% of steps fell outside play (1,351 of 2,400, the six first-pass runs that reached play, `phase2b/playsegs.jsonl`): menus, character select and death screens.
- Lumine waits on start screens unless it stops to think. Forcing a thought, or pressing Space once at start, gets it past them.
- On level-up screens it mouses over the cards to read them. No instruction wording got it to press Enter: 0 of 12 probes (`phase2b/lvhist_*.json`).
- Spelling out the controls in the instruction mattered. Without it, Lumine clicked to "attack" in a game whose weapons fire on their own.

## Lessons for RDNA2 and other cards below the floor

- **Vulkan beat ROCm** for llama.cpp on this card.
- **The card's FP16 vector path is what there is.** AMD lists no matrix or 8-bit peak for it, BF16 ran at 5.89 TFLOP/s in PyTorch, and llama.cpp's prefill matmuls already reach 55% of the FP16 vector peak.
- **Vision attention is the soft spot**: 15% of peak, against 55% for LLM prefill matmuls.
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
