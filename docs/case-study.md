# Lumine 2 on a 12 GB RDNA2 card: a case study

Lumine 2 is an open game agent that watches the screen and plays with keyboard and mouse. It was built to run in real time on an RTX 5090 D v2, or with the model on a remote H100. This study runs it on an AMD Radeon RX 6700 XT (12 GB, RDNA2) under Linux, and measures how far that setup is from what the model was built for.

The charts and comparison tables are in [case-study.html](case-study.html): download it and open it in a browser. This page carries the same numbers as plain tables. Both are generated from [`case-study/numbers.json`](case-study/numbers.json), which names the source of every number.

## In short

- At the trained 720p with no history, one look takes **1,811 ms**: 9.1x the 200 ms budget. On another set of frames, history in the prompt added about 389 ms a look (1,943 against 2,332 ms, stock server, 12 steps each). In live play at 540p the median step was 1,577 ms.
- With a similarly short context, the RTX 5090 D v2 takes 120 ms: 15.1x faster than this setup. An RX 7900 XTX running upstream's own engine took 865 ms in a contributor's test.
- 89% of our step is the prompt phase: preparing the image, encoding it and reading it in. This study can't say how much of the gap is the card and how much is the engine and the 4-bit weights, because no run used the same engine on both.
- So Lumine plays here only with the game paused between looks. In play the game ran at 1/5.6 to 1/7.1 of real speed by the in-game timer; whole runs, menus included, ran at 1/6 to 1/8.3 by the step logs.

Each number is sourced in the sections below. Most rest on one run or one replay; the text says where.

## What Lumine 2 was built for

From the technical report (arXiv 2612.02332v1) and the upstream README at 9c0ab7e:

- **The model.** Qwen3.5-9B, a hybrid of 24 Gated DeltaNet layers and 8 full-attention layers (report §6.1). It sees 720p frames at 5 Hz, 880 visual tokens each, and acts at 30 Hz (§3, §6.2).
- **The budget.** Every routine action turn must finish within 200 ms while the game keeps running (§6). Turns where the model writes a thought take longer, even on the RTX 5090: 327 to 447 ms (§6.2).
- **The engine.** A custom single-session server with FP8 weights and KV cache, CUDA graphs and multi-token-prediction drafting (§6.2). Its SASH context keeps up to 120 recent frames and 15 thought episodes in 128K tokens (§6.1). The report's gameplay runs used a BF16 KV cache instead (§8), which the README says plays slightly better but runs slower.
- **The hardware.** The server needs an RTX 50-series, RTX 40-series or H100, CUDA 13, and at least 16 GB of VRAM (README).
- **The speed.** On the RTX 5090 D v2, a 20-token action turn takes 120 ms at 1K context and 156 ms at 123K (§6.2, Fig. 7). In one 2,541-turn live run sharing the GPU with a game, action turns averaged 136 ms and 99.6% finished within 200 ms (§6.2, Table 7). One H100 NVL takes 100 ms at 123K (Fig. 7).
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

| Setup | Frames | Context | Tokens out | Step |
| --- | --- | --- | --- | --- |
| RTX 5090 D v2, official engine (R3) | 720p | 1K | 20 | 120 ms |
| RTX 5090 D v2, official engine (R3) | 720p | 123K | 20 | 156 ms |
| H100 NVL, official engine (R3) | 720p | 123K | 20 | 100 ms |
| RTX 5090 D v2, BF16 eager baseline (R0) | 720p | 123K | 20 | 745 ms |
| RX 7900 XTX, upstream engine on ROCm, WSL2 | 720p | under 12K | 13 | median 865 ms, mean 966.1 ms (10 turns) |
| **RX 6700 XT, this setup, no history** | 720p | about 2K | 14 | **1,811 ms** |
| RX 6700 XT, stock server, no history (Cyberpunk frames) | 720p | about 2K | 23 | 1,943 ms |
| RX 6700 XT, stock server, with history (same frames) | 720p | history building over 12 steps | 23 | 2,332 ms |
| RX 6700 XT, this setup, no history | 540p | about 2K | 14 | 1,190 ms |
| RX 6700 XT, live play, 5 runs | 540p | up to 17K | varies | 1,498 to 1,589 ms (per-run medians) |

- Upstream rows are theirs: the report's Fig. 7 and §6.2, and PR #10 (one contributor's run).
- Our no-history rows replay the same 60 gameplay frames at temperature 0 on the patched server. A second 720p pass gave 1,791 ms (`results/2026-12-07/phase2/res_720_*.json`).
- The two stock-server rows are from the morning's sweep (`results/2026-12-07/sweep/R_f_nohist.json` and `A_ub512.json`): 12 frames from a Cyberpunk 2077 demo, a stock server without MTP drafting, so they write more tokens. Only those two compare history against no history like for like.
- The live row is the median step while in play, per run, from `results/2026-12-07/phase2b/playsegs.jsonl`. It includes thought steps; the context peak is from the runs' step logs.

Our short context flatters us against the 123K rows, and the no-history replay flatters us against live play.

## Where the time goes

| Part of one 720p look | RX 6700 XT (ours, about 2K context) | RTX 5090 D v2 (R3, 123K context) |
| --- | --- | --- |
| Prompt phase | 1,603 ms: image preparation, encoding and prefill | 92 ms: image encoding 22 + prefill 70 |
| Action decode | 154 ms for 14 tokens | 61 ms for 20 tokens |
| Host and request overhead | 30 ms | 3 ms |

Ours are medians of each part, so they don't add up to the median step exactly. Theirs are read off the report's Fig. 7, the only per-phase split it gives, and only at 123K context. Upstream counts frame decoding and preprocessing in its 3 ms of host time and uploads the next frame while the current action plays; ours sits inside the prompt phase.

A 540p frame on this card, from the Vulkan per-op timer (`results/2026-12-07/profile/perf.txt`, one capture with the timer on):

| Part | GPU time |
| --- | --- |
| Vision encoder (27 layers, 2,040 patches) | 317 ms |
| LLM prefill (510 image tokens) | 517 ms |

From the same profile: LLM prefill matmuls run at 14.5 TFLOP/s, 55% of the card's FP16 vector peak (weighted by time). Vision attention (head size 72) runs at 3.88 TFLOP/s, 15%.

These percentages assume the matmuls run as FP16 arithmetic. llama.cpp's Vulkan backend also has integer dot-product matmul kernels (`mul_mmq`), used when the driver offers fast 8-bit dot products; whether they ran here wasn't checked, and if they did, the FP16 peak is the wrong yardstick. PyTorch's best FP16 matmul here reached 19.18 TFLOP/s, so the vector peak isn't the practical ceiling either. Upstream's whole turn reaches 71.7% of its own roofline (report Table 6), a different measure again.

## Spec ratios beside the measured gap

Measured against the RTX 5090 D v2's official engine:

| Measure | Times slower |
| --- | --- |
| Prompt phase against image encoding + prefill (theirs at 123K) | 17.4 |
| Decode, per token (theirs at 123K) | 3.6 |
| Whole step (theirs at 1K) | 15.1 |

Computed from the figures in [The cards on paper](#the-cards-on-paper), each on its own basis:

| Ratio | Times |
| --- | --- |
| 5090 FP8 tensor (dense) / 6700 XT FP16 vector | 20.4 |
| 5090 BF16 tensor (dense) / 6700 XT FP16 vector | 10.2 |
| 5090 / 6700 XT memory bandwidth | 3.5 |
| 7900 XTX / 6700 XT FP16 vector, as AMD lists them | 2.3 |
| 7900 XTX / 6700 XT memory bandwidth | 2.5 |

These can't split the gap into hardware and software. The two sides differ in card, engine, weight format (4-bit against FP8), drafting and context, and no run put the same engine on both cards. The prefill gap lands inside the wide band between the BF16 and FP8 compute ratios, and the per-token decode gap lands near the bandwidth ratio; both may be chance.

## The cards on paper

| Card | Half precision peak | FP8 or INT8 peak | Bandwidth | VRAM | Source |
| --- | --- | --- | --- | --- | --- |
| RX 6700 XT (ours) | 26.43 TFLOPS, FP16 vector | none listed | 384 GB/s | 12 GB | AMD product page |
| RX 7900 XTX | 123 TFLOPS, FP16 matrix | 123 TOPS, INT8 matrix | 960 GB/s | 24 GB | AMD product page |
| RTX 5090 D v2 | 269 TFLOPS, BF16 tensor, dense | 537.9 TFLOPS, FP8 tensor, dense | 1,344 GB/s | 24 GB | report App. B.2 |
| H100 NVL | 1,671 TFLOPS, with sparsity | 3,341 TFLOPS, with sparsity | 3,900 GB/s | 94 GB | NVIDIA product page |

Peaks are as each source lists them, read 8 Dec 2026; the report gives the RTX 5090 D v2's at its 3.09 GHz boost clock. AMD's RX 7900 XTX page also lists an FP16 vector peak of 61.4 TFLOPS, the basis of the 6700 XT's figure. AMD's page for the 6700 XT lists no matrix or 8-bit peak.

## Why not run the official engine here

| | Official engine (SASH) | llama.cpp Vulkan, this card |
| --- | --- | --- |
| Weights | FP8; on GPUs without FP8 matrix support, PR #10 converts them to BF16 for the maths | Q4_K_M GGUF |
| Half precision here, in one PyTorch test | BF16 at 5.89 TFLOP/s at best; FP16 19.18 | FP16 matmuls through Vulkan |
| Kernels, in the same test | Triton failed to compile a matmul kernel at four block sizes | built in |
| INT8 matmul, the 12 GB NVIDIA route | `torch._int_mm` stopped with a hipBLASLt error | not needed |
| Memory | 13.13 GiB peak allocation on an RX 7900 XTX, with a 128K-token cache | 8,266 MiB in use on the whole card during a short-context replay |
| 720p step | 865 ms median on an RX 7900 XTX | 1,811 ms here |

The test is `results/2026-12-07/phase1/torchbench.json`: PyTorch 2.15 with HIP 7.15, run as gfx1030 through `HSA_OVERRIDE_GFX_VERSION=10.3.0` (per `tools/torchbench.py`), the usual way to use ROCm on this card. It shows what failed in that one environment, not what upstream's kernels would do. The memory row isn't like for like: one is PyTorch's peak allocation, the other the whole card's use.

Upstream merged experimental ROCm support for RDNA 3 on 7 Dec 2026 (PR #10). It wasn't tried here with upstream's installer: its reported peak is above this card's 12 GB, and the one Triton test failed.

A 12 GB NVIDIA port is in review upstream (PR #24, RTX 3080 Ti): it allocates 7.17 GB with W4A16 weights, or 8.16 GB with INT8 and W4A16. No step time is posted there yet. The two primitives it relies on, `torch._int_mm` and Triton, both failed in the test above.

## What had to change on this side

- **A Linux client.** Upstream's client was Windows-only when this started. It gained an experimental Linux mode on 7 Dec 2026 (PR #5), which captures the desktop and sends input through a virtual device in real time. This client takes another route:
  - the game runs in a **headless gamescope**, and frames come off its PipeWire stream;
  - input goes by XTest **only to that gamescope's own display**, so a wrong action can't reach the desktop;
  - the pointer is drawn onto each frame, because the stream leaves it out and the model trained with one.
- **Step mode.** A real-time loop can't work at 1,811 ms a look. The client pauses the game while the model thinks, then lets it run for one 200 ms action. A small preloaded shim hides the paused time from the game's clock.
- **llama.cpp instead of the official engine**, on Vulkan. In one 12-frame comparison the ROCm build of llama.cpp was slower: 3,156 ms against 2,332 ms at 720p (stock servers, `results/2026-12-07/sweep/`). It only ran with `-fa off --image-max-tokens 1024`, so flash attention was off on that side only.

## What software won back

Game speed in the afternoon's live runs, read off the in-game timer in saved frames (±1 s):

| Stage | Slower than real time | Looks per game second | Timer error |
| --- | --- | --- | --- |
| Morning baseline: step mode and time shim | 10.6x | 5 | ±7% |
| Same code, afternoon control | 11.8x | 4.7 | ±17% |
| Overlap, adaptive repeat, image cache; Lumine clicking | 7.5x | 4 | ±17% |
| Same run (165341); Lumine walking | 4.5x | 2.75 | ±8% |

- Runs and stretches, from `RESULTS.md` (Phase 1 live runs): 141849 steps 125–200; 163554 steps 121–149; 165341 steps 146–170 and 296–329. Each row is one stretch of one run. The morning baseline also left the llama-swap model server running beside it; the others paused it.
- The walking row's step logs agree: 4.8x from the logged action slots.
- **Most of the walking gain is looking less often.** Adaptive repeat holds a movement for two 200 ms slots, so Lumine decides about half as often. At one look per 200 ms, that stretch's 1,645 ms steps would be 8.2x slower than real time: the gain from faster steps alone is 10.6x to about 8.2x.
- **Run 165341 used the first version of the image cache**, which could hand llama-server a wrong frame on some re-read steps (fixed later the same day, c4905ef). Its timings stand; whether its choices were affected can't be told from its logs.
- **Overlap acts on older frames.** On plain movement steps the game plays the last action while the model reads the next frame, so that decision comes from a frame one action old, as with upstream's real-time client.

The changes:
- **Overlap**: while the action is plain held movement, the game plays it as the model reads the next frame.
- **Adaptive repeat**: a repeated movement is held for a second 200 ms slot during that wait.
- **Image cache** (`patches/llama-server-image-cache.patch`): llama-server keeps decoded, preprocessed and encoded frames instead of redoing them every request. A seeded 150-step replay chose the same actions as the stock server (`results/2026-12-07/phase1/seeded_*.json`).
- **64 context checkpoints**, so the save point after old thoughts survives a full window.

Live runs with the evening defaults (540p, 4 thought rounds), one run each:

| Run | Flags | In play, by the timer | Whole run, by the logs |
| --- | --- | --- | --- |
| 202154 | no forced thoughts | 1/7 | 1/7.3 |
| 213729 | Space at start | 1/5.6 | 1/6.1 |
| 203359 | forced thoughts | 1/6.6 | 1/6.6 |
| 223925 | forced thoughts, Space at start | 1/7.1 | 1/8.3 |
| 230104 | forced thoughts, Space at start; ran on 223925's leftover server | 1/6.4 | 1/6 |

"In play" covers the stretches with the game HUD on screen, timed off the in-game timer (`RESULTS.md`, Phase 2 live runs). "Whole run" is real time over the logged 200 ms action slots, menus included (`results/2026-12-07/runs/*.steps.jsonl`).

## Frame size and quantization

Same 60 frames at each size, temperature 0, no history (`results/2026-12-07/phase2/res_*.json`):

| Frames | Median step | Steps that press keys | Of the 720p run's 18 key-pressing chunks, matched |
| --- | --- | --- | --- |
| 720p | 1,811 ms | 3 of 60 | 18 (second pass) |
| 540p | 1,190 ms | 19 of 60 | 6 |
| 450p | 909 ms | 14 of 60 | 12 |

At 720p the model pressed keys on only 3 of these frames, so this sample can't rank the sizes. It shows that frame size changes the actions a lot. Live, 450p reached gameplay in 2 of 6 runs, against 4 of 5 at 540p (`results/2026-12-07/phase2b/runs.tsv`): too few to decide, so 540p stayed the default.

Other 4-bit quants ran within 2% of Q4_K_M at 540p (1,179 ms against Q4_K_S 1,166, IQ4_XS 1,201, Q4_0 1,155; one 80-frame replay each, `results/2026-12-07/phase1/quant_*_a.json`), inside the noise, so Q4_K_M stayed.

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

The setups differ in too many ways to compare play directly; this is not a hardware result. Everything below is one game, one prompt and one evening.

- **Menus.** In the 6 first-pass runs that reached play, 56% of steps (1,351 of 2,400) were outside play: menus, character select and death screens. Counting the 4 that never left the menus too, 10 runs in all, it was 74% (`results/2026-12-07/phase2b/playsegs.jsonl`; "in play" is spotted by the game HUD's border).
- **Start screens.** Lumine waited on start screens unless it stopped to think. Forcing a thought, or pressing Space once at start, got it past them.
- **Level-ups.** On one recorded level-up, replayed 12 times (4 instruction wordings, 3 seeds each), Lumine never pressed Enter: it moused over the cards to read them (`results/2026-12-07/phase2b/lvhist_*.json`). One live run did get through a level-up, by mouse.
- **The instruction.** With a bare instruction, the first runs clicked to "attack" in a game whose weapons fire on their own. The two runs with the controls spelled out (180112 and 181136) never clicked LB in play. Later default runs clicked LB 0 to 18 times in play, and LB is also how upgrades are picked. Spelling the controls out went with less clicking, though on few runs.

## Lessons for RDNA2 and other cards below upstream's 16 GB floor

- **Vulkan beat ROCm** for llama.cpp in this build and configuration.
- **Plain FP16 arithmetic is the main path.** AMD lists no matrix or 8-bit peak for this card, BF16 ran at 5.89 TFLOP/s in PyTorch, and llama.cpp's prefill matmuls reach 55% of the FP16 vector peak, if they run as FP16 maths.
- **Vision attention is the soft spot**: 15% of that peak, against 55% for LLM prefill matmuls.
- **Pausing the game is what makes it playable.** Below real time, a step mode and a time shim matter more than any single speedup.
- **Deciding less often gained more than faster steps did.** Adaptive repeat did most of the walking gain.
- **Menus cost as much as speed.** In these runs, over half the steps went to screens outside play.

## Not measured yet

- The same engine on another card (llama.cpp on an RTX 5090 or an RX 7900 XTX), the only way to split the gap into hardware and software.
- How the Q4_K_M GGUF's choices compare with the FP8 model's on the same frames.
- Overlap, adaptive repeat and the image cache one at a time, rather than together.
- Every step-time row from one session on one build, with the slow steps (thoughts, re-reads) shown, not only medians.
- Frame sizes on frames from a 1080p game: the 540p and 450p replays used frames scaled down from a 720p game.
- A run long enough to reach a level-up with forced thoughts on.
- Actions sampled at top-p 0.99, as the report does.
- The original Lumine2 with Chinese prompts (the report says the Chinese prompt works better).
- Faster Vulkan kernels for vision attention.

## Reproduce

The client's usage is in the [README](../README.md). The day's notes, run by run, are in [`results/2026-12-07/RESULTS.md`](../results/2026-12-07/RESULTS.md). To rebuild this page and its numbers from the committed results:

```bash
python3 docs/case-study/make_numbers.py && python3 docs/case-study/render.py
```

The HTML page is then built with [Archify](https://github.com/tt-a1i/archify):

```bash
node <archify>/bin/archify.mjs finalize explainer docs/case-study/case-study.archify.md docs/case-study.html
```

Every measured number and every ratio comes from `make_numbers.py`. Fixed facts about the model and the setup (layer counts, frame sizes, versions) are typed with their source beside them. A few numbers can't be recomputed from the repo: game times read by eye off frames that aren't committed (they show account names), and the outside sources. `numbers.json` marks those as `timer` or by their source.

## Sources

- [Lumine 2 technical report](https://arxiv.org/abs/2612.02332), arXiv 2612.02332v1
- [LumineResearch/Lumine2 README](https://github.com/LumineResearch/Lumine2/blob/9c0ab7ea833663fde46939a7f632b48f2326f7bd/README.md) at 9c0ab7e
- [PR #5](https://github.com/LumineResearch/Lumine2/pull/5): experimental Linux client, merged 7 Dec 2026
- [PR #10](https://github.com/LumineResearch/Lumine2/pull/10): experimental AMD ROCm support, merged 7 Dec 2026
- [PR #24](https://github.com/LumineResearch/Lumine2/pull/24): Ampere INT8 and W4A16 backend, open
- [Lumine2-EN model card](https://huggingface.co/LumineResearch/Lumine2-EN)
- [AMD Radeon RX 6700 XT specifications](https://www.amd.com/en/products/graphics/desktops/radeon/6000-series/amd-radeon-rx-6700-xt.html)
- [AMD Radeon RX 7900 XTX specifications](https://www.amd.com/en/products/graphics/desktops/radeon/7000-series/amd-radeon-rx-7900xtx.html)
- [NVIDIA H100 specifications](https://www.nvidia.com/en-us/data-center/h100/), H100 NVL column

Upstream, vendor and report numbers were read on 8 Dec 2026. Our measurements are from 7 Dec 2026.

## Terms

| Term | Meaning here |
| --- | --- |
| Look, step | One screenshot in, one 200 ms action out. Lumine 2 was built to take a look five times a second. |
| Run 182139 and the like | A live run, named by its start time (18:21:39 on 7 Dec 2026). Each ran to a step cap (`--max-steps`, 400 or 650 here). |
| Game agent | An AI that plays a game through the same screen, keyboard and mouse a person uses. |
| LB, HUD | Lumine's key name for the left mouse button; the game's on-screen display of health, level and time. |
| Lumine2, Lumine2-EN | The model in the report, which usually thinks in Chinese, and its English-leaning sibling, which this study runs. |
| Official engine, SASH | Upstream's own server for the model. SASH is its memory layout: recent frames, cleared whenever the model thinks, plus a short list of past thoughts. |
| llama.cpp, llama-server | An open engine for running language models on ordinary hardware, and its HTTP server. This study runs the model there instead of the official engine. |
| GGUF, mmproj | llama.cpp's model file format. The mmproj file is the vision part of the model, kept in its own file. |
| Q4_K_M, Q4_K_S, IQ4_XS, Q4_0, i1 | 4-bit-class quantizations in llama.cpp: each weight is stored in under 5 bits instead of 16, at some cost in accuracy. The `i1` builds were quantized with an importance matrix. |
| W4A16, INT8 W8A8 | Weights in 4 bits with 16-bit activations; weights and activations both in 8-bit integers. |
| Matmul | A matrix multiplication, most of the work in a model like this. |
| FP16, BF16, FP8, INT8 | Number formats, 16, 16, 8 and 8 bits wide. Fewer bits means less memory to read and, on cards built for it, faster maths. |
| Vector peak, matrix or tensor peak | A card's top speed on plain arithmetic, against its speed on the dedicated matrix units (tensor cores on NVIDIA). The RX 6700 XT's spec page lists only the first. |
| RDNA2, RDNA 3 | AMD graphics generations: the RX 6000 series and the RX 7000 series. |
| Vulkan, ROCm, HIP | Two ways to compute on an AMD card: Vulkan is a graphics API that llama.cpp can also compute through; ROCm is AMD's compute stack, and HIP its CUDA-like programming interface. |
| Triton, hipBLASLt | A compiler for GPU kernels that upstream's engine relies on (in one test here it failed to compile a matmul kernel), and AMD's matrix-multiply library (its error stopped the INT8 test). |
| gfx1031, gfx1030, HSA_OVERRIDE_GFX_VERSION | AMD's names for this card's chip and a close sibling; the variable makes ROCm treat the card as the sibling, which it supports better. |
| Vision encoder (ViT), head size | The part of the model that turns a screenshot into tokens the language model can read; head size is the width of each attention head inside it (72 here). |
| Prefill, decode | Reading the prompt (here mostly the image's tokens) in one pass, then writing the answer one token at a time. |
| Context, KV cache | How much the model has in view at once, counted in tokens, and the memory that holds it. |
| MTP drafting | A small extra head guesses the next few tokens, and the model checks them all in one pass, so the answer comes out faster. |
| GBNF | llama.cpp's grammar format, used here to make the model start a reply with a thought. |
| top-p | A sampling setting: the model picks only among its most likely next tokens, up to that share of the probability. |
| Roofline, speed of light | The fastest a piece of work could run on a card, given its memory speed and arithmetic speed. |
| gamescope, Xwayland, XTest | Valve's compositor, which runs the game off screen here; the X server inside it; and the X extension the client uses to send key and mouse events to it. |
| PipeWire, GStreamer | The Linux media layer gamescope streams its frames through, and the pipeline tool that reads them. |
| Step mode, time shim | Pausing the game while the model thinks, and the small preloaded library that hides those pauses from the game's clock. |
| Overlap, adaptive repeat, image cache | This client's speedups: play plain movement while the model reads the next frame; hold a repeated movement for a second 200 ms slot; keep already-processed frames in llama-server instead of redoing them. |
| llama-swap | A server that swaps local models in and out. The client pauses it for a run so the two don't share the GPU. |
