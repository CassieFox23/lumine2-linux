# How far is a 12 GB RDNA2 card from what Lumine 2 was built for? {#lumine2-on-rdna2}

At the trained 720p with no history, one look takes **{{ours.720p_step_ms}} ms** on an RX 6700 XT: **{{gap.720p_vs_budget}}x** the 200 ms budget. Lumine 2 plays here only with the game paused between looks, at 1/{{ours.play_slowdown_min}} to 1/{{ours.play_slowdown_max}} speed in play.

- History in the prompt added about {{ours.history_cost_ms}} ms a look on other frames, and live play at 540p had a median of {{ours.540p_live_median_ms}} ms.
- {{ours.720p_prompt_share_pct}}% of the look is the prompt phase: preparing, encoding and reading in the image.
- No run put the same engine on both cards, so this can't split the gap into hardware and software.
- Faster steps took the walking slowdown from {{ours.ladder_0_slowdown}}x to about {{ours.walk_full_look_rate_slowdown}}x; deciding half as often took it to {{ours.ladder_3_slowdown}}x, in one stretch of one run.

@answer scope="Lumine2-EN i1-Q4_K_M GGUF, llama.cpp Vulkan a105b1924, RX 6700 XT 12 GB, Ryzen 9 5900X, Linux. Our numbers measured 7 Dec 2026, mostly one run or replay each; upstream and vendor numbers are theirs, read 8 Dec 2026."
@meta locale=en style=clean
@source report title="Lumine 2 technical report, arXiv 2612.02332v1" url=https://arxiv.org/abs/2612.02332
@source readme title="LumineResearch/Lumine2 README at 9c0ab7e" url=https://github.com/LumineResearch/Lumine2/blob/9c0ab7ea833663fde46939a7f632b48f2326f7bd/README.md
@source pr10 title="Lumine2 PR #10: experimental AMD ROCm support (RX 7900 XTX), merged 7 Dec 2026" url=https://github.com/LumineResearch/Lumine2/pull/10
@source pr24 title="Lumine2 PR #24: Ampere INT8 and W4A16 backend for 12 GB cards, open" url=https://github.com/LumineResearch/Lumine2/pull/24
@source amd6700 title="AMD Radeon RX 6700 XT specifications" url=https://www.amd.com/en/products/graphics/desktops/radeon/6000-series/amd-radeon-rx-6700-xt.html
@source amd7900 title="AMD Radeon RX 7900 XTX specifications" url=https://www.amd.com/en/products/graphics/desktops/radeon/7000-series/amd-radeon-rx-7900xtx.html
@source nvh100 title="NVIDIA H100 specifications (H100 NVL column)" url=https://www.nvidia.com/en-us/data-center/h100/
@source modelcard title="Lumine2-EN model card on Hugging Face" url=https://huggingface.co/LumineResearch/Lumine2-EN

## How long does one look take? {#step-time}

@metric label="RX 6700 XT, 720p look, no history" value={{ours.720p_step_ms:n}} limit=200 unit=ms note="median of 60 replayed frames; the budget is one frame every 200 ms"

```mermaid title="Time for one look (ms). Upstream rows from the report and PR #10; ours measured 7 Dec 2026"
xychart-beta horizontal
  x-axis ["5090 1K", "5090 123K", "H100 123K", "5090 BF16", "7900 XTX", "Ours 720p", "Ours stock", "Ours history", "Ours 540p", "Ours live"]
  y-axis "ms" 0 --> 2500
  bar "Step (ms)" [{{their.r3_5090_1k_ms:n}}, {{their.r3_5090_123k_ms:n}}, {{their.r3_h100_123k_ms:n}}, {{their.r0_5090_123k_ms:n}}, {{pr10.xtx_720p_median_ms:n}}, {{ours.720p_step_ms:n}}, {{ours.720p_nohist_stock_ms:n}}, {{ours.720p_hist_stock_ms:n}}, {{ours.540p_step_ms:n}}, {{ours.540p_live_median_ms:n}}]
```

| Bar | Setup |
| --- | --- |
| 5090 1K | RTX 5090 D v2, official engine (R3), 720p, 1K context, 20 tokens |
| 5090 123K | same, at 123K context |
| H100 123K | one H100 NVL, official engine (R3), 720p, 123K context |
| 5090 BF16 | RTX 5090 D v2, BF16 eager baseline (R0), 123K context |
| 7900 XTX | RX 7900 XTX, upstream engine on ROCm in WSL2, 720p, under 12K context: median of {{pr10.xtx_turns}} turns, mean {{pr10.xtx_720p_mean_ms}} ms |
| Ours 720p | RX 6700 XT, this setup, 720p, no history (about 2K context), 14 tokens |
| Ours stock | RX 6700 XT, stock server, 720p, no history, 12 Cyberpunk demo frames, {{ours.720p_hist_gen_tokens}} tokens |
| Ours history | same frames and server, with history building over the 12 steps |
| Ours 540p | same as Ours 720p, at 540p |
| Ours live | 540p live play, up to {{ours.540p_live_peak_ctx_k}}K context, median of {{ours.540p_live_runs}} runs' medians |

Short context and no history flatter our rows. At similar short context the RTX 5090 D v2 is {{gap.720p_vs_5090_1k}}x faster.[](source:report)

## Where does one look's time go? {#where-time-goes}

@diagram waterfall id=step-waterfall source=step.waterfall.json title="One 720p look, ours against the RTX 5090 D v2"

@facts
| Vision encoder, one 540p frame | {{ours.540p_vision_ms}} ms of GPU time |
| LLM prefill, 510 image tokens | {{ours.540p_llm_prefill_ms}} ms of GPU time |
| Vision attention (head size 72) | {{ours.vision_attn_tflops}} TFLOP/s, {{ours.vision_attn_pct_peak}}% of the FP16 vector peak |
| LLM prefill matmuls | {{ours.llm_prefill_matmul_tflops}} TFLOP/s, {{ours.llm_prefill_pct_peak}}% of the FP16 vector peak |

The upstream split exists only at 123K context.[](source:report) The facts come from one Vulkan per-op capture of a 540p replay. The percentages assume FP16 maths; llama.cpp's Vulkan backend also has integer dot-product kernels, and which ran wasn't checked.

## Spec ratios beside the measured gap {#gap}

@chart type=bar data=gap.csv x=measure y=times title="How many times slower than the RTX 5090 D v2 official engine, measured"

| Ratio from vendor specs | Times |
| --- | --- |
| 5090 FP8 tensor (dense) / 6700 XT FP16 vector | {{hw.fp8_5090_vs_fp16_ours}} |
| 5090 BF16 tensor (dense) / 6700 XT FP16 vector | {{hw.bf16_5090_vs_fp16_ours}} |
| 5090 / 6700 XT memory bandwidth | {{hw.bw_5090_vs_ours}} |
| 7900 XTX / 6700 XT FP16 vector, as AMD lists them | {{hw.fp16vec_7900_vs_ours}} |
| 7900 XTX / 6700 XT memory bandwidth | {{hw.bw_7900_vs_ours}} |

@callout level=warning title="These can't split hardware from software"
| The two sides differ in card, engine, weight format, drafting and context. |
| No run put the same engine on both cards. Any match between the rows above and the measured gaps may be chance. |

## How do the cards compare on paper? {#hardware}

| Card | Half precision peak | FP8 or INT8 peak | Bandwidth | VRAM |
| --- | --- | --- | --- | --- |
| RX 6700 XT (ours) | {{hw.rx_6700_xt_ours.fp16_tflops}} TFLOPS, FP16 vector | none listed {caution:No matrix peak listed} | {{hw.rx_6700_xt_ours.bandwidth_gbs}} GB/s | {{hw.rx_6700_xt_ours.vram_gb}} GB {caution:Under the 16 GB floor} |
| RX 7900 XTX | {{hw.rx_7900_xtx.fp16_tflops}} TFLOPS, FP16 matrix | {{hw.rx_7900_xtx.fp8_tflops}} TOPS, INT8 matrix | {{hw.rx_7900_xtx.bandwidth_gbs}} GB/s | {{hw.rx_7900_xtx.vram_gb}} GB |
| RTX 5090 D v2 | {{hw.rtx_5090_d_v2.fp16_tflops}} TFLOPS, BF16 tensor, dense | {{hw.rtx_5090_d_v2.fp8_tflops}} TFLOPS, FP8 tensor, dense {good:Real time} | {{hw.rtx_5090_d_v2.bandwidth_gbs}} GB/s | {{hw.rtx_5090_d_v2.vram_gb}} GB |
| H100 NVL | {{hw.h100_nvl.fp16_tflops}} TFLOPS, with sparsity | {{hw.h100_nvl.fp8_tflops}} TFLOPS, with sparsity | {{hw.h100_nvl.bandwidth_gbs}} GB/s | {{hw.h100_nvl.vram_gb}} GB |

Each peak is as its source lists it.[](source:amd6700)[](source:amd7900)[](source:nvh100) The 5090 D v2 figures come from the report's roofline appendix.[](source:report) Upstream asks for 16 GB of VRAM or more.[](source:readme)

## Why not run the official engine here? {#engine}

| | Official engine (SASH) | llama.cpp Vulkan, this card |
| --- | --- | --- |
| Weights | FP8; without FP8 matrix support PR #10 converts to BF16 for the maths {caution:BF16 is slow here} | Q4_K_M GGUF |
| Half precision speed, one PyTorch test | BF16: {{ours.torch_bf16_best_tflops}} TFLOP/s at best | FP16 matmuls through Vulkan |
| Kernels, same test | Triton failed to compile a matmul kernel {bad:Failed} | Built in |
| INT8 matmul, the 12 GB NVIDIA route | `torch._int_mm` stopped with a hipBLASLt error {bad:Failed} | Not needed |
| Memory | {{pr10.xtx_peak_vram_gib}} GiB peak allocation on a 7900 XTX {caution:Over 12 GB} | {{ours.vram_card_mib}} MiB, whole card, short-context replay |
| Step at 720p | {{pr10.xtx_720p_median_ms}} ms median on a 7900 XTX | {{ours.720p_step_ms}} ms here |

The test ran PyTorch 2.15 with HIP 7.15 as gfx1030, through the usual override for this card. It shows what failed in that environment, not what upstream's kernels would do. Upstream merged experimental ROCm support for RDNA 3 on 7 Dec 2026, and it wasn't tried here.[](source:pr10)

A 12 GB NVIDIA port allocates {{pr24.w4a16_alloc_gb}} GB with W4A16 weights, with no step time posted yet.[](source:pr24) The INT8 matmul and Triton it relies on both failed in the test above.

## What did software win back? {#ladder}

@chart type=bar data=ladder.csv x=stage y=slowdown title="How many times slower than real time, from the in-game timer (one stretch of one run each)"

| Stage | Slowdown | Looks per game second | Timer error |
| --- | --- | --- | --- |
| Morning baseline: step mode and time shim | {{ours.ladder_0_slowdown}}x | {{ours.ladder_0_looks}} | ±{{ours.ladder_0_timer_err_pct}}% |
| Same code, afternoon control | {{ours.ladder_1_slowdown}}x | {{ours.ladder_1_looks}} | ±{{ours.ladder_1_timer_err_pct}}% |
| Overlap, adaptive repeat, image cache; clicking | {{ours.ladder_2_slowdown}}x | {{ours.ladder_2_looks}} | ±{{ours.ladder_2_timer_err_pct}}% |
| Same run (165341); walking | {{ours.ladder_3_slowdown}}x | {{ours.ladder_3_looks}} | ±{{ours.ladder_3_timer_err_pct}}% |

Most of the walking gain is deciding half as often: at one look per 200 ms that stretch would be {{ours.walk_full_look_rate_slowdown}}x slower than real time. Overlap decides from a frame one action old. The run behind the last two rows used the first version of the image cache, which could feed a wrong frame on some re-read steps.

## How does it play at a fraction of real time? {#play}

| | Report (H100 inference) | This card |
| --- | --- | --- |
| Model | Lumine2 | Lumine2-EN, not through the report's full evaluation[](source:modelcard) |
| Weights and KV cache | FP8 weights, BF16 KV cache | Q4_K_M weights |
| Action sampling | top-p 0.99 | top-p 0.95 |
| Recent frames kept | 120 | 24 |
| Frame size | 720p | 540p |
| Game clock | Real time | Paused between looks |
| Vampire Survivors | About {{their.vs_survive_min}} minutes {good:Novice level} | Best lives {{ours.best_life_s}} s and {{ours.best_forced_life_s}} s, both cut off by the step cap |

The columns differ in too many ways to compare play directly.[](source:report) In these runs, {{ours.menu_share_pct}}% of steps fell outside play in the runs that reached it, and {{ours.menu_share_all_pct}}% counting the ones that never did. On one recorded level-up, replayed {{ours.levelup_probes}} times, Lumine never pressed Enter.

## What isn't measured yet? {#open}

- The same engine on another card, the only way to split hardware from software.
- The Q4_K_M model's choices against the FP8 model's.
- Overlap, adaptive repeat and the image cache one at a time.
- Every step-time row from one session, with the slow steps shown.
- A run long enough to reach a level-up with forced thoughts on.
- Actions at top-p 0.99, and the original Lumine2 with Chinese prompts.

## What do the terms mean? {#terms}

@facts
| Look, step | One screenshot in, one 200 ms action out |
| Official engine, SASH | Upstream's own server for the model, and its memory layout |
| llama.cpp, GGUF | An open engine for running models on ordinary hardware, and its file format |
| Q4_K_M | A 4-bit-class quantization: under 5 bits per weight instead of 16 |
| FP16, BF16, FP8, INT8 | Number formats 16, 16, 8 and 8 bits wide |
| Vector peak, matrix peak | Top speed on plain arithmetic, against the dedicated matrix units |
| Prefill, decode | Reading the prompt in one pass, then writing the answer token by token |
| Vision encoder | The part that turns a screenshot into tokens |
| MTP drafting | A small head guesses the next tokens and the model checks them in one pass |
| Roofline | The fastest a piece of work could run, given memory and arithmetic speed |
| Step mode | Pausing the game while the model thinks |
