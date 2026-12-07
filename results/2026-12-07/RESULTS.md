# Results, 7 Dec 2026

Lumine2-EN on an RX 6700 XT (12 GB, RDNA2), Ryzen 9 5900X, llama.cpp Vulkan build a105b1924.
Model: mradermacher `Lumine2-EN.i1-Q4_K_M.gguf` with `Lumine2-EN.mmproj-f16.gguf`.

## Does the GGUF behave like Lumine 2?

- The five Lumine tokens tokenize as single ids 248077–248081, matching upstream `special_tokens.py`.
- The GGUF embeds Lumine's own chat template. With `enable_thinking: false` the prompt ends in a bare `<|im_start|>assistant\n`, which upstream requires.
- On 20 consecutive Cyberpunk demo frames (720p, 200 ms apart) every reply was a valid action and none were idle: aim down sights, fire bursts, turn (`tools/gate.py`, and `tools/sweep.py` for the rest).

## Step time (`sweep/`)

| Setting | Median step | Note |
|---|---|---|
| 720p, with history, `-ub 512` | 2332 ms | image prefill 1690 ms, action 389 ms |
| 720p, `-ub 2048` | 2309 ms | no gain |
| 720p, `-ub 2048` + MTP | 2289 ms | action 389 → 245 ms, 12/12 identical (greedy), prefill +6% |
| 720p, no history | 1943 ms | |
| 540p, no history | 1322–1356 ms | keys held matched 720p 9/12 (run-to-run noise is also 9/12) |
| 360p, no history | 856 ms | keys held 4/12, mouse direction 3/12: drifts |
| ROCm build, 720p | 3156 ms | needs `-fa off --image-max-tokens 1024`; crashed without them |
| ROCm build, 540p | 1671 ms | slower than Vulkan |

Text prefill reaches ~13.9 TFLOP/s, about 53% of the card's 26.43 TFLOPS FP16 peak (AMD spec page). The CPU was 0.3–0.44 cores busy during runs, so nothing falls back to it.

## Where one 540p frame goes (`profile/`, `GGML_VK_PERF_LOGGER=1`)

| Part | Time |
|---|---|
| Vision encoder (27 layers, 2040 patches) | ~317 ms. Attention 133 ms at ~3.9 TFLOP/s (head size 72); FFN down 57 ms at 9.6; other matmuls ~15.7; ADDs 29 ms |
| Language model, 510 image tokens | ~514 ms. q4_K matmuls ~16 TFLOP/s, q6_K ~11 |
| Rest | ~100 ms |

With `-fa off` the vision attention runs as f32 matmuls plus softmax, about 143 ms in total: no better.

## Live runs, Vampire Survivors (`runs/`)

| Run | What changed | Outcome |
|---|---|---|
| 131227 | first try | all frames black: capture `videorate` passed only one frame |
| 131659 | capture fixed | instant mode idles on "press to start" for 90 steps |
| 132030 | reasoning mode | presses Space through the warning screen |
| 132247 | 320 steps | stuck clicking START: the stream has no cursor |
| 133623 | pointer drawn on frames | menus, character select, run starts; timer 0.57 s per step (resume jump) |
| 141849 | time shim | timer 00:05 → 00:34 over 140 steps = 0.207 s per step; 2.18 s real per step (1/10.5 speed); one level-up |
| 143846 | `--repeat 2` | 0.4 s per step, 2.28 s real (1/5.7 speed); died at 0:56, level 1, 8 kills |

## Ruled out or parked

- Real time on this card: per-step math is about 10x over budget.
- Official engine's ROCm path: about 865 ms a step on a 7900 XTX (upstream PR #10).
- Cloud GPUs, a new card, training a smaller model: out of scope for this study.
- Gated DeltaNet on CPU: ruled out (low CPU use).

## Ideas, ranked (own profile plus blind Opus, Sonnet and Haiku lists, 7 Dec)

Gains are estimates unless marked measured.

| # | Idea | Gain | Where it came from |
|---|---|---|---|
| 1 | Overlap: send the next frame while the action plays, and drop the fixed 0.12 s settle sleep | up to ~0.3 s a step; decisions then use a frame one action old, as upstream's real-time client does | Opus; Sonnet had a clock-speed variant |
| 2 | Shorter history window | history costs up to ~300 ms a step when full (measured: 1289 → 1590 ms across a 24-frame window) | Opus, Sonnet |
| 3 | Adaptive repeat: hold two looks' worth only when the same keys come twice | 12–14% fewer looks on 2 of 3 replayed runs | Opus |
| 4 | Frames around 450p | vision attention shrinks quadratically; needs the agreement test | own |
| 5 | Quant with fewer q6_K tensors (Q4_K_S, IQ4_XS, Q4_0) | ~40 ms | own, Haiku, Sonnet |
| 6 | Cache decoded history images in llama-server (it re-decodes every image on each request, per Opus's read of the source) | part of #2's overhead | Opus |
| 7 | Vision attention kernel for head size 72 | ~100 ms | own profile |
| 8 | Pre-LLM token pruning or merging (VisionZip, DyCoke) | papers claim 30–45% of prefill | all three |
| 9 | Moonshots: image-token layer skipping (ShortV), a tiny fast policy with Lumine every 3–5 steps (HiRT), a 360p LoRA self-distill | 1.5–4x if quality holds | Opus |

Ruled out: Gated DeltaNet on CPU (0.3–0.44 cores busy), `-fa off`, ROCm, a bigger batch, capping thoughts (7–14 per ~300 steps), the GTX 1060 (weak FP16, serial loop), the official engine (FP8). Haiku's "the sawtooth re-reads the window" doesn't hold here: after a reset, steps drop back to ~1.2 s (measured).

Ideas 1, 2, 4 and 5 stacked: roughly 1.5 s a step, so 1/7 speed acting once and about 1/4 acting twice (rough).
