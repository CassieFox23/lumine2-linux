# How far is a 12 GB RDNA2 card from what Lumine 2 was built for? {#lumine2-on-rdna2}

At the trained 720p, one look takes **1,811 ms** on an RX 6700 XT: **9.1x** the 200 ms budget. Lumine 2 plays here only with the game paused between looks, at 1/5.6 to 1/7.1 speed.

- Image encoding and prefill run 17.4x slower than on the RTX 5090 D v2, even though its figure is at 123K context.[](source:report)
- Here, LLM prefill matmuls already reach 55% of the card's FP16 vector peak. AMD lists no matrix or 8-bit peak for this card.[](source:amd6700)
- The official engine can't close the gap. Without FP8 it falls back to BF16, which ran at 5.89 TFLOP/s here, and it peaks at 13.13 GiB.[](source:pr10)
- Client-side work cut the slowdown from 10.6x to 4.5x while Lumine walks.

@answer scope="Lumine2-EN i1-Q4_K_M GGUF, llama.cpp Vulkan a105b1924, RX 6700 XT 12 GB, Ryzen 9 5900X, Linux. Our numbers measured 7 Dec 2026; upstream and vendor numbers are theirs, read 8 Dec 2026."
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

@metric label="RX 6700 XT, 720p look" value=1811 limit=200 unit=ms note="median of 60 replayed frames; the budget is one frame every 200 ms"

```mermaid title="Median time for one look (ms). Upstream rows from the report and PR #10; ours measured 7 Dec 2026"
xychart-beta horizontal
  x-axis ["5090 1K", "5090 123K", "H100 123K", "5090 BF16", "7900 XTX", "Ours 720p", "Ours 540p", "Ours live"]
  y-axis "ms" 0 --> 2000
  bar "Median step (ms)" [120, 156, 100, 745, 865, 1811, 1190, 1577]
```

| Bar | Setup |
| --- | --- |
| 5090 1K | RTX 5090 D v2, official engine (R3), 720p, 1K context, 20 tokens |
| 5090 123K | same, at 123K context |
| H100 123K | one H100 NVL, official engine (R3), 720p, 123K context |
| 5090 BF16 | RTX 5090 D v2, BF16 eager baseline (R0), 123K context |
| 7900 XTX | RX 7900 XTX, upstream engine on ROCm, 720p, under 12K context, 13 tokens |
| Ours 720p | RX 6700 XT, this client, 720p, about 2K context, 14 tokens |
| Ours 540p | same, 540p |
| Ours live | same, 540p in live play, up to 17K context, median of 5 runs |

Our rows run at far shorter context than upstream's 123K rows, which flatters us. At similar short context the RTX 5090 D v2 is 15.1x faster.[](source:report) The RX 7900 XTX row runs upstream's own engine through ROCm, 2.1x faster than ours.[](source:pr10)

## Where does one look's time go? {#where-time-goes}

@diagram waterfall id=step-waterfall source=step.waterfall.json title="One 720p look, ours against the RTX 5090 D v2"

@facts
| Vision encoder, one 540p frame | 317 ms of GPU time |
| LLM prefill, 510 image tokens | 517 ms of GPU time |
| Vision attention (head size 72) | 3.88 TFLOP/s, 15% of the FP16 vector peak |
| LLM prefill matmuls | 14.5 TFLOP/s, 55% of the FP16 vector peak |

The facts come from the Vulkan per-op timer on a 540p replay. Upstream's whole R3 turn reaches 71.7% of its roofline.[](source:report) That roofline measure differs from our share of a vendor peak.

## How much of the gap is the hardware? {#gap}

@chart type=bar data=gap.csv x=measure y=times title="How many times slower than the RTX 5090 D v2 official engine, measured"

| Ratio from vendor specs | Times |
| --- | --- |
| 5090 FP8 tensor (dense) / 6700 XT FP16 vector | 20.4 |
| 5090 BF16 tensor (dense) / 6700 XT FP16 vector | 10.2 |
| 5090 / 6700 XT memory bandwidth | 3.5 |
| 7900 XTX / 6700 XT FP16 vector | 2.3 |
| 7900 XTX / 6700 XT memory bandwidth | 2.5 |

@callout level=note title="An observation, not a proof"
| The prefill gap sits between the BF16 and FP8 compute ratios. The decode gap per token is near the bandwidth ratio. |
| These may be chance. Weight bits, accepted draft tokens and context all differ between the two setups. |

## How do the cards compare on paper? {#hardware}

| Card | Half precision peak | FP8 or INT8 peak | Bandwidth | VRAM |
| --- | --- | --- | --- | --- |
| RX 6700 XT (ours) | 26.43 TFLOPS, FP16 vector | none listed {bad:No matrix peak listed} | 384 GB/s | 12 GB {caution:Under the 16 GB floor} |
| RX 7900 XTX | 123 TFLOPS, FP16 matrix | 123 TOPS, INT8 matrix | 960 GB/s | 24 GB |
| RTX 5090 D v2 | 269 TFLOPS, BF16 tensor, dense | 537.9 TFLOPS, FP8 tensor, dense {good:Real time} | 1,344 GB/s | 24 GB |
| H100 NVL | 1,671 TFLOPS, with sparsity | 3,341 TFLOPS, with sparsity | 3,900 GB/s | 94 GB |

Each peak is on its own basis, as its source lists it.[](source:amd6700)[](source:amd7900)[](source:nvh100) The 5090 D v2 figures come from the report's roofline appendix.[](source:report) Upstream asks for 16 GB of VRAM or more.[](source:readme)

## Why not run the official engine here? {#engine}

| | Official engine (SASH) | llama.cpp Vulkan, this card |
| --- | --- | --- |
| Weights | FP8 {bad:Falls back to BF16} | Q4_K_M GGUF |
| Half precision speed | BF16: 5.89 TFLOP/s in PyTorch ROCm at best | FP16 matmuls through Vulkan |
| Kernels | Triton fails to compile for this card {bad:Fails} | Built in |
| INT8 matmul, the 12 GB NVIDIA route | `torch._int_mm` stops with a hipBLASLt error {bad:Fails} | not needed |
| Memory | 13.13 GiB peak on a 7900 XTX {caution:Over 12 GB} | 8,266 MiB, whole card in use |
| Step at 720p | 865 ms on a 7900 XTX | 1,811 ms here |

Upstream merged experimental ROCm support for RDNA 3 on 7 Dec 2026.[](source:pr10) It wasn't tried here with upstream's installer. The memory peak and the Triton failure rule it out on 12 GB.

A 12 GB NVIDIA port allocates 7.17 GB with W4A16 weights, with no step time posted yet.[](source:pr24) The INT8 matmul and Triton it relies on both failed here in a small test.

## What did software win back? {#ladder}

@chart type=bar data=ladder.csv x=stage y=slowdown title="How many times slower than real time, from the in-game timer"

| Stage | Slowdown | Looks per game second | Timer error |
| --- | --- | --- | --- |
| Morning baseline: step mode and time shim | 10.6x | 5 | ±7% |
| Same code, afternoon control | 11.8x | 4.7 | ±17% |
| Overlap, adaptive repeat, image cache; clicking | 7.5x | 4 | ±17% |
| Same build; walking | 4.5x | 2.75 | ±8% |

Part of the walking gain comes from looking less often. At the full look rate that stretch would run 7.7x slower than real time.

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

The two columns differ in too many ways to compare play directly.[](source:report) Here, 56% of steps fell outside play: menus, character select and death screens. On level-up screens Lumine pressed Enter in 0 of 12 probes.

## What isn't measured yet? {#open}

- Every step-time row from one session on one build.
- A run long enough to reach a level-up with forced thoughts on.
- Actions sampled at top-p 0.99, as the report does.
- The original Lumine2 with Chinese prompts.
- Faster Vulkan kernels for vision attention.
