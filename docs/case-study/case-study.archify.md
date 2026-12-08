# How far is a 12 GB RDNA2 card from what Lumine 2 was built for? {#lumine2-on-rdna2}

At the trained 720p with no history, one look takes **1,811 ms** on an RX 6700 XT: **9.1x** the 200 ms budget. Lumine 2 plays here only with the game paused between looks, at 1/5.6 to 1/7.1 speed in play.

- History in the prompt added about 389 ms a look on other frames, and live play at 540p had a median of 1,577 ms.
- 89% of the look is the prompt phase: preparing, encoding and reading in the image.
- No run put the same engine on both cards, so this can't split the gap into hardware and software.
- Faster steps took the walking slowdown from 10.6x to about 8.2x; deciding half as often took it to 4.5x, in one stretch of one run.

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

@metric label="RX 6700 XT, 720p look, no history" value=1811 limit=200 unit=ms note="median of 60 replayed frames; the budget is one frame every 200 ms"

```mermaid title="Time for one look (ms). Upstream rows from the report and PR #10; ours measured 7 Dec 2026"
xychart-beta horizontal
  x-axis ["5090 1K", "5090 123K", "H100 123K", "5090 BF16", "7900 XTX", "Ours 720p", "Ours stock", "Ours history", "Ours 540p", "Ours live"]
  y-axis "ms" 0 --> 2500
  bar "Step (ms)" [120, 156, 100, 745, 865, 1811, 1943, 2332, 1190, 1577]
```

| Bar | Setup |
| --- | --- |
| 5090 1K | RTX 5090 D v2, official engine (R3), 720p, 1K context, 20 tokens |
| 5090 123K | same, at 123K context |
| H100 123K | one H100 NVL, official engine (R3), 720p, 123K context |
| 5090 BF16 | RTX 5090 D v2, BF16 eager baseline (R0), 123K context |
| 7900 XTX | RX 7900 XTX, upstream engine on ROCm in WSL2, 720p, under 12K context: median of 10 turns, mean 966.1 ms |
| Ours 720p | RX 6700 XT, this setup, 720p, no history (about 2K context), 14 tokens |
| Ours stock | RX 6700 XT, stock server, 720p, no history, 12 Cyberpunk demo frames, 23 tokens |
| Ours history | same frames and server, with history building over the 12 steps |
| Ours 540p | same as Ours 720p, at 540p |
| Ours live | 540p live play, up to 17K context, median of 5 runs' medians |

Short context and no history flatter our rows. At similar short context the RTX 5090 D v2 is 15.1x faster.[](source:report)

## Where does one look's time go? {#where-time-goes}

@diagram waterfall id=step-waterfall source=step.waterfall.json title="One 720p look, ours against the RTX 5090 D v2"

@facts
| Vision encoder, one 540p frame | 317 ms of GPU time |
| LLM prefill, 510 image tokens | 517 ms of GPU time |
| Vision attention (head size 72) | 3.88 TFLOP/s, 15% of the FP16 vector peak |
| LLM prefill matmuls | 14.5 TFLOP/s, 55% of the FP16 vector peak |

The upstream split exists only at 123K context.[](source:report) The facts come from one Vulkan per-op capture of a 540p replay. The percentages assume FP16 maths; llama.cpp's Vulkan backend also has integer dot-product kernels, and which ran wasn't checked.

## Spec ratios beside the measured gap {#gap}

@chart type=bar data=gap.csv x=measure y=times title="How many times slower than the RTX 5090 D v2 official engine, measured"

| Ratio from vendor specs | Times |
| --- | --- |
| 5090 FP8 tensor (dense) / 6700 XT FP16 vector | 20.4 |
| 5090 BF16 tensor (dense) / 6700 XT FP16 vector | 10.2 |
| 5090 / 6700 XT memory bandwidth | 3.5 |
| 7900 XTX / 6700 XT FP16 vector, as AMD lists them | 2.3 |
| 7900 XTX / 6700 XT memory bandwidth | 2.5 |

@callout level=warning title="These can't split hardware from software"
| The two sides differ in card, engine, weight format, drafting and context. |
| No run put the same engine on both cards. Any match between the rows above and the measured gaps may be chance. |

## How do the cards compare on paper? {#hardware}

| Card | Half precision peak | FP8 or INT8 peak | Bandwidth | VRAM |
| --- | --- | --- | --- | --- |
| RX 6700 XT (ours) | 26.43 TFLOPS, FP16 vector | none listed {caution:No matrix peak listed} | 384 GB/s | 12 GB {caution:Under the 16 GB floor} |
| RX 7900 XTX | 123 TFLOPS, FP16 matrix | 123 TOPS, INT8 matrix | 960 GB/s | 24 GB |
| RTX 5090 D v2 | 269 TFLOPS, BF16 tensor, dense | 537.9 TFLOPS, FP8 tensor, dense {good:Real time} | 1,344 GB/s | 24 GB |
| H100 NVL | 1,671 TFLOPS, with sparsity | 3,341 TFLOPS, with sparsity | 3,900 GB/s | 94 GB |

Each peak is as its source lists it.[](source:amd6700)[](source:amd7900)[](source:nvh100) The 5090 D v2 figures come from the report's roofline appendix.[](source:report) Upstream asks for 16 GB of VRAM or more.[](source:readme)

## Why not run the official engine here? {#engine}

| | Official engine (SASH) | llama.cpp Vulkan, this card |
| --- | --- | --- |
| Weights | FP8; without FP8 matrix support PR #10 converts to BF16 for the maths {caution:BF16 is slow here} | Q4_K_M GGUF |
| Half precision speed, one PyTorch test | BF16: 5.89 TFLOP/s at best | FP16 matmuls through Vulkan |
| Kernels, same test | Triton failed to compile a matmul kernel {bad:Failed} | Built in |
| INT8 matmul, the 12 GB NVIDIA route | `torch._int_mm` stopped with a hipBLASLt error {bad:Failed} | Not needed |
| Memory | 13.13 GiB peak allocation on a 7900 XTX {caution:Over 12 GB} | 8,266 MiB, whole card, short-context replay |
| Step at 720p | 865 ms median on a 7900 XTX | 1,811 ms here |

The test ran PyTorch 2.15 with HIP 7.15 as gfx1030, through the usual override for this card. It shows what failed in that environment, not what upstream's kernels would do. Upstream merged experimental ROCm support for RDNA 3 on 7 Dec 2026, and it wasn't tried here.[](source:pr10)

A 12 GB NVIDIA port allocates 7.17 GB with W4A16 weights, with no step time posted yet.[](source:pr24) The INT8 matmul and Triton it relies on both failed in the test above.

## What did software win back? {#ladder}

@chart type=bar data=ladder.csv x=stage y=slowdown title="How many times slower than real time, from the in-game timer (one stretch of one run each)"

| Stage | Slowdown | Looks per game second | Timer error |
| --- | --- | --- | --- |
| Morning baseline: step mode and time shim | 10.6x | 5 | ±7% |
| Same code, afternoon control | 11.8x | 4.7 | ±17% |
| Overlap, adaptive repeat, image cache; clicking | 7.5x | 4 | ±17% |
| Same run (165341); walking | 4.5x | 2.75 | ±8% |

Most of the walking gain is deciding half as often: at one look per 200 ms that stretch would be 8.2x slower than real time. Overlap decides from a frame one action old. The run behind the last two rows used the first version of the image cache, which could feed a wrong frame on some re-read steps.

## How does it play at a fraction of real time? {#play}

| | Report (H100 inference) | This card |
| --- | --- | --- |
| Model | Lumine2 | Lumine2-EN, not through the report's full evaluation[](source:modelcard) |
| Weights and KV cache | FP8 weights, BF16 KV cache | Q4_K_M weights |
| Action sampling | top-p 0.99 | top-p 0.95 |
| Recent frames kept | 120 | 24 |
| Frame size | 720p | 540p |
| Game clock | Real time | Paused between looks |
| Vampire Survivors | About 5 minutes {good:Novice level} | Best lives 125 s and 95 s, both cut off by the step cap |

The columns differ in too many ways to compare play directly.[](source:report) In these runs, 56% of steps fell outside play in the runs that reached it, and 74% counting the ones that never did. On one recorded level-up, replayed 12 times, Lumine never pressed Enter.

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
