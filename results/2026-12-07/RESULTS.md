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

## Ideas still open

- Vision attention kernel for head size 72 runs at a quarter of matmul speed: ~100 ms a frame if fixed (estimate).
- A quant with fewer q6_K tensors (Q4_K_S, IQ4_XS): maybe ~40 ms (estimate).
- About 450p frames: fewer patches, and attention shrinks quadratically. Needs the agreement test.
- After a thought the episodes are re-read (`cache_n` stays at the 1,122-token system prompt): a priming request could leave a checkpoint there.
- Level-up screens take the agent 25–100 steps.
