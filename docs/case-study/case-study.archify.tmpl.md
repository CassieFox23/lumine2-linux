# How far is a 12 GB RDNA2 card from what Lumine 2 was built for? {#lumine2-on-rdna2}

At the trained 720p, one look takes **{{ours.720p_step_ms}} ms** on an RX 6700 XT: **{{gap.720p_vs_budget}}x** the 200 ms budget. Lumine 2 plays here only with the game paused between looks, at 1/{{ours.play_slowdown_min}} to 1/{{ours.play_slowdown_max}} speed.

- Image encoding and prefill run {{gap.prefill}}x slower than on the RTX 5090 D v2, even though its figure is at 123K context.[](source:report)
- Here, LLM prefill matmuls already reach {{ours.llm_prefill_pct_peak}}% of the card's FP16 vector peak. AMD lists no matrix or 8-bit peak for this card.[](source:amd6700)
- The official engine can't close the gap. Without FP8 it falls back to BF16, which ran at {{ours.torch_bf16_best_tflops}} TFLOP/s here, and it peaks at {{pr10.xtx_peak_vram_gib}} GiB.[](source:pr10)
- Client-side work cut the slowdown from {{ours.ladder_0_slowdown}}x to {{ours.ladder_3_slowdown}}x while Lumine walks.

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

@metric label="RX 6700 XT, 720p look" value={{ours.720p_step_ms:n}} limit=200 unit=ms note="median of 60 replayed frames; the budget is one frame every 200 ms"

```mermaid title="Median time for one look (ms). Upstream rows from the report and PR #10; ours measured 7 Dec 2026"
xychart-beta horizontal
  x-axis ["5090 1K", "5090 123K", "H100 123K", "5090 BF16", "7900 XTX", "Ours 720p", "Ours 540p", "Ours live"]
  y-axis "ms" 0 --> 2000
  bar "Median step (ms)" [{{their.r3_5090_1k_ms:n}}, {{their.r3_5090_123k_ms:n}}, {{their.r3_h100_123k_ms:n}}, {{their.r0_5090_123k_ms:n}}, {{pr10.xtx_720p_median_ms:n}}, {{ours.720p_step_ms:n}}, {{ours.540p_step_ms:n}}, {{ours.540p_live_median_ms:n}}]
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
| Ours live | same, 540p in live play, up to {{ours.540p_live_peak_ctx_k}}K context, median of {{ours.540p_live_runs}} runs |

Our rows run at far shorter context than upstream's 123K rows, which flatters us. At similar short context the RTX 5090 D v2 is {{gap.720p_vs_5090_1k}}x faster.[](source:report) The RX 7900 XTX row runs upstream's own engine through ROCm, {{gap.720p_vs_7900xtx}}x faster than ours.[](source:pr10)

## Where does one look's time go? {#where-time-goes}

@diagram waterfall id=step-waterfall source=step.waterfall.json title="One 720p look, ours against the RTX 5090 D v2"

@facts
| Vision encoder, one 540p frame | {{ours.540p_vision_ms}} ms of GPU time |
| LLM prefill, 510 image tokens | {{ours.540p_llm_prefill_ms}} ms of GPU time |
| Vision attention (head size 72) | {{ours.vision_attn_tflops}} TFLOP/s, {{ours.vision_attn_pct_peak}}% of the FP16 vector peak |
| LLM prefill matmuls | {{ours.llm_prefill_matmul_tflops}} TFLOP/s, {{ours.llm_prefill_pct_peak}}% of the FP16 vector peak |

The facts come from the Vulkan per-op timer on a 540p replay. Upstream's whole R3 turn reaches {{their.sol_e2e_pct}}% of its roofline.[](source:report) That roofline measure differs from our share of a vendor peak.

## How much of the gap is the hardware? {#gap}

@chart type=bar data=gap.csv x=measure y=times title="How many times slower than the RTX 5090 D v2 official engine, measured"

| Ratio from vendor specs | Times |
| --- | --- |
| 5090 FP8 tensor (dense) / 6700 XT FP16 vector | {{hw.fp8_5090_vs_fp16_ours}} |
| 5090 BF16 tensor (dense) / 6700 XT FP16 vector | {{hw.bf16_5090_vs_fp16_ours}} |
| 5090 / 6700 XT memory bandwidth | {{hw.bw_5090_vs_ours}} |
| 7900 XTX / 6700 XT FP16 vector | {{hw.fp16vec_7900_vs_ours}} |
| 7900 XTX / 6700 XT memory bandwidth | {{hw.bw_7900_vs_ours}} |

@callout level=note title="An observation, not a proof"
| The prefill gap sits between the BF16 and FP8 compute ratios. The decode gap per token is near the bandwidth ratio. |
| These may be chance. Weight bits, accepted draft tokens and context all differ between the two setups. |

## How do the cards compare on paper? {#hardware}

| Card | Half precision peak | FP8 or INT8 peak | Bandwidth | VRAM |
| --- | --- | --- | --- | --- |
| RX 6700 XT (ours) | {{hw.rx_6700_xt_ours.fp16_tflops}} TFLOPS, FP16 vector | none listed {bad:No matrix peak listed} | {{hw.rx_6700_xt_ours.bandwidth_gbs}} GB/s | {{hw.rx_6700_xt_ours.vram_gb}} GB {caution:Under the 16 GB floor} |
| RX 7900 XTX | {{hw.rx_7900_xtx.fp16_tflops}} TFLOPS, FP16 matrix | {{hw.rx_7900_xtx.fp8_tflops}} TOPS, INT8 matrix | {{hw.rx_7900_xtx.bandwidth_gbs}} GB/s | {{hw.rx_7900_xtx.vram_gb}} GB |
| RTX 5090 D v2 | {{hw.rtx_5090_d_v2.fp16_tflops}} TFLOPS, BF16 tensor, dense | {{hw.rtx_5090_d_v2.fp8_tflops}} TFLOPS, FP8 tensor, dense {good:Real time} | {{hw.rtx_5090_d_v2.bandwidth_gbs}} GB/s | {{hw.rtx_5090_d_v2.vram_gb}} GB |
| H100 NVL | {{hw.h100_nvl.fp16_tflops}} TFLOPS, with sparsity | {{hw.h100_nvl.fp8_tflops}} TFLOPS, with sparsity | {{hw.h100_nvl.bandwidth_gbs}} GB/s | {{hw.h100_nvl.vram_gb}} GB |

Each peak is on its own basis, as its source lists it.[](source:amd6700)[](source:amd7900)[](source:nvh100) The 5090 D v2 figures come from the report's roofline appendix.[](source:report) Upstream asks for 16 GB of VRAM or more.[](source:readme)

## Why not run the official engine here? {#engine}

| | Official engine (SASH) | llama.cpp Vulkan, this card |
| --- | --- | --- |
| Weights | FP8 {bad:Falls back to BF16} | Q4_K_M GGUF |
| Half precision speed | BF16: {{ours.torch_bf16_best_tflops}} TFLOP/s in PyTorch ROCm at best | FP16 matmuls through Vulkan |
| Kernels | Triton fails to compile for this card {bad:Fails} | Built in |
| INT8 matmul, the 12 GB NVIDIA route | `torch._int_mm` stops with a hipBLASLt error {bad:Fails} | not needed |
| Memory | {{pr10.xtx_peak_vram_gib}} GiB peak on a 7900 XTX {caution:Over 12 GB} | {{ours.vram_card_mib}} MiB, whole card in use |
| Step at 720p | {{pr10.xtx_720p_median_ms}} ms on a 7900 XTX | {{ours.720p_step_ms}} ms here |

Upstream merged experimental ROCm support for RDNA 3 on 7 Dec 2026.[](source:pr10) It wasn't tried here with upstream's installer. The memory peak and the Triton failure rule it out on 12 GB.

A 12 GB NVIDIA port allocates {{pr24.w4a16_alloc_gb}} GB with W4A16 weights, with no step time posted yet.[](source:pr24) The INT8 matmul and Triton it relies on both failed here in a small test.

## What did software win back? {#ladder}

@chart type=bar data=ladder.csv x=stage y=slowdown title="How many times slower than real time, from the in-game timer"

| Stage | Slowdown | Looks per game second | Timer error |
| --- | --- | --- | --- |
| Morning baseline: step mode and time shim | {{ours.ladder_0_slowdown}}x | {{ours.ladder_0_looks}} | ±{{ours.ladder_0_timer_err_pct}}% |
| Same code, afternoon control | {{ours.ladder_1_slowdown}}x | {{ours.ladder_1_looks}} | ±{{ours.ladder_1_timer_err_pct}}% |
| Overlap, adaptive repeat, image cache; clicking | {{ours.ladder_2_slowdown}}x | {{ours.ladder_2_looks}} | ±{{ours.ladder_2_timer_err_pct}}% |
| Same build; walking | {{ours.ladder_3_slowdown}}x | {{ours.ladder_3_looks}} | ±{{ours.ladder_3_timer_err_pct}}% |

Part of the walking gain comes from looking less often. At the full look rate that stretch would run {{ours.walk_full_look_rate_slowdown}}x slower than real time.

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

The two columns differ in too many ways to compare play directly.[](source:report) Here, {{ours.menu_share_pct}}% of steps fell outside play: menus, character select and death screens. On level-up screens Lumine pressed Enter in {{ours.levelup_enter}} of {{ours.levelup_probes}} probes.

## What isn't measured yet? {#open}

- Every step-time row from one session on one build.
- A run long enough to reach a level-up with forced thoughts on.
- Actions sampled at top-p 0.99, as the report does.
- The original Lumine2 with Chinese prompts.
- Faster Vulkan kernels for vision attention.
