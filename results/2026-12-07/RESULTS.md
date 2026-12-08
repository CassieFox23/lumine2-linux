# Results, 7 Dec 2026

Lumine2-EN on an RX 6700 XT (12 GB, RDNA2), Ryzen 9 5900X, llama.cpp Vulkan build a105b1924.
Model: mradermacher `Lumine2-EN.i1-Q4_K_M.gguf` with `Lumine2-EN.mmproj-f16.gguf`.

**Note, 8 Dec 2026.** The [case study](../../docs/case-study.md) recomputes every measured number it uses from the committed files (`docs/case-study/make_numbers.py`). Two differ from this file:
- Steps outside play: 1351 of 2400 from `phase2b/playsegs.jsonl`, where "Time outside play" below says 1345. Both round to 56%.
- LLM prefill matmuls: 14.5 TFLOP/s, 55% of the FP16 vector peak, weighted by time from `profile/perf.txt`. "Step time" below gives text prefill as a whole at about 13.9 TFLOP/s (53%), a different measure.

Where the case study reads a result differently from this notebook (after a blind review on 8 Dec), the case study is the corrected reading.

Rechecked on 8 Dec: upstream merged experimental ROCm support for RDNA 3 (PR #10) and an experimental Linux client on 7 Dec. The "nobody else has published" line below still held then, searched by repo and model name: GitHub repo search and Hugging Face model search for "lumine2", upstream's issues and PRs for GGUF, llama.cpp, Vulkan and RDNA2, and reddit. None showed an RDNA2 run or a llama.cpp GGUF run that played.

## The day in one screen

The detail is in the sections below, in the order it happened.

- **Speed.** ~1.4–1.6 s a look at 540p, against 136 ms on an RTX 5090 (their number). Game speed in play is ~1/5 to 1/7 at 540p, from overlap, `--repeat auto`, the image-cache patch and `--ctx-checkpoints 64`; the baseline that morning was 1/10.6. Porting the official engine gains nothing on RDNA2, and the remaining software ideas come to roughly 0.8–0.9 s a look (estimate).
- **Play.** The best lives were 2:05 (182139, no forced thoughts) and 1:35 (230104, forced), both still alive when the run ended. The report has Lumine at about 5 minutes in this game in real time, close to a novice human, picking its own upgrades. The spelled-out instruction cut the clicking to "attack" (none in 180112, though forced run 203359 still clicked LB on 18 play steps).
- **Kept defaults** (chosen, not proven best). 540p over 450p: 450p reached play in 2 of 6 runs, 540p under the same flags in 4 of 5, and time alive didn't separate them. Q4_K_M over the other 4-bit quants. A 24-frame window with 4 thought rounds (15 rounds cost ~110 ms a step and showed nothing in one run). `--ctx-checkpoints 64` and the image-cache patch are measured exact or better (150 of 150 seeded steps for the patch).
- **What's unsettled.** Whether forced thoughts help play (two good forced runs, but the best run had none), and what `--think-first` does to play (every night run had it). The original Lumine2 died at 0:47 in one run, mixing languages mid-word with English prompts; Chinese prompts are untested.
- **Menus are the big loss.** 56% of steps were outside play. Lumine waits on start screens unless it thinks (forced thoughts or `--start-keys Space` fix that), can't be prompted to press Enter on a level-up (0 of 12), and once set out to quit the game after a death.
- **Not tried yet.** Action sampling at top-p 0.99 as upstream does (we use 0.95 for the whole reasoning-mode reply), and a run long enough to reach a level-up with forced thoughts on.
- **Nobody else has published** Lumine 2 on an RDNA2 card or a llama.cpp GGUF run that played (GitHub, Hugging Face, Reddit and web searched at 10:30 PM; Chinese forums and Discord not searched). The public reports are an RX 7900 XTX on the official engine (~865 ms, PR #10) and an RTX 3080 Ti 12 GB fork (issue #18, PR #24).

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

## Phase 1, the free speed batch (7 Dec afternoon, `phase1/`)

### What changed in the client

- **Settle on the frame stream** (f4aa766). `tools/settleprobe.py`, 20 pause cycles: gamescope streams 60 fps while the game runs, and after SIGSTOP only 1-2 more frames arrive, all within 22 ms. The fixed 0.12 s sleep became "no frame for 35 ms", about 50 ms in practice.
- **`--overlap`** (020a0e3, e1fbe1a, 8041b49). The model request runs in a worker thread. When the decided action is plain held movement (no mouse, no wheel, only W A S D and arrows), the next frame is captured first and the action plays while the model reads it (pipe). Anything else plays first, as before (seq). A bridge step joins the two without sending a duplicate frame.
- **`--repeat auto`**: on pipe steps, an action whose last keys repeat the previous action's holds a second 200 ms slot, hidden behind the model's time.

### Window size, stock server (`window_*_stock.json`, data only)

| Window | Median step | Overhead outside prefill and decode |
|---|---|---|
| 24 | 1535 ms | 100 / 181 / 255 / 334 ms with 0-5 / 6-11 / 12-17 / 18-23 frames of history |
| 12 | 1426 ms | 81 / 150 ms |
| 8 | 1394 ms | 86 / 124 ms |

The window stays 24. Upstream keeps 120 frames.

### llama-server image cache (`patches/llama-server-image-cache.patch`, 89b06f9)

llama-server hashes, decodes and preprocesses every image of every request (`tools/mtmd/mtmd-helper.cpp:440-470`), and re-runs the vision encoder on images past the cached prompt. The patch keeps decoded frames, preprocessed patches and encoder output in three 64-entry caches keyed by the image's sha256. It was built as a separate llama.cpp copy at the same commit.

| | Stock | Patched |
|---|---|---|
| Overhead with 0-5 / 6-11 / 12-17 / 18-23 history frames | 100 / 181 / 255 / 334 ms | 58 / 102 / 157 / 205 ms |
| Median step, window 24 | 1535 ms | 1489 ms |
| Temperature-0 actions, 60 steps with history (no thoughts) | | identical to stock on all 60; `cache_n` identical |
| Seeded run with thoughts (temperature 1, seed 7, frames 0-149, `seeded_*.json`) | median step 1469 ms | 1360 ms; all 150 actions and the 3 thoughts identical to stock |
| Prefill on the six re-read steps of that run, same prompt sizes | 1017-4249 ms | 330-906 ms less (e.g. 3139 -> 2491 ms with 2 episodes, 4249 -> 3343 ms with 3) |

A first version of the patch (89b06f9) keyed the encoder cache for llama-server's merged image batches on the first image only, so a batch [A,B] and a later [A,C] could share an entry. Fixed in c4905ef. Batch runs 164212 and 165341 ran on the first version and may have had wrong frames at some re-read steps; their logs can't show it. Their speed numbers stand.

The overhead still grows about 8 ms per history frame. One piece of that is measured: the client spends 21 ms JSON-encoding a full-window request (7.5 MB). The rest is unknown, because two `perf` attempts hit the wrong process.

### Quants (`quant_*.json`, no history, temperature 0, 80 gameplay frames, patched server)

| Quant | Median step | Keys per chunk vs Q4_K_M | Exact action | Mouse direction |
|---|---|---|---|---|
| Q4_K_M (twice) | 1179 / 1180 ms | 1.000 | 1.000 | 1.000 |
| Q4_K_S | 1166 ms | 0.975 | 0.912 | 0.950 |
| IQ4_XS | 1201 ms | 0.912 | 0.475 | 0.537 |
| Q4_0 | 1155 ms | 0.912 | 0.825 | 0.900 |

None is 3% faster, so Q4_K_M stays.

### Engine-port speed test (`torchbench.json`, PyTorch 2.15 + ROCm 7.15)

| Shape | PyTorch | llama.cpp Vulkan |
|---|---|---|
| LLM GEMMs, FP16 | 9.4-17.9 TFLOP/s | q4_K ~16, q6_K ~11 |
| Any GEMM, BF16 | ~5.7 | |
| int8 GEMM | not available (hipBLASLt error) | |
| Triton kernels | fail to compile for gfx1030 | |
| Vision matmuls, FP16 | 17.3-19.2 | ~15.7, FFN down 9.6 |
| Vision attention, FP16 | 5.7 as matmul+softmax, 1.8 as SDPA | 3.9 |

FP16 weights for the 9B LLM are ~18 GB, so a PyTorch port can't fit it on this card, and without BF16, int8 or Triton it would be slower. The headroom is in llama.cpp's own vision kernels.

### Live runs, llama-swap paused (except the baseline)

Compared on gameplay stretches, with game time read off the in-game timer (+/- 1 s). Real time includes thought steps.

| Run | Setup | Stretch | Real per step (median without thoughts) | Looks per game second | Game speed |
|---|---|---|---|---|---|
| 141849 | baseline, old code, `--keep-llama-swap` | steps 125-200, 1 thought | 2.12 s (1.93) | 5.0 | 1/10.6 |
| 163554 | control: old code 1c3a775, stock server | steps 121-149, 1 thought | 2.53 s (2.13) | 4.7 | 1/11.8 |
| 164212 | batch: overlap, repeat auto, patched server (first version) | steps 150-190, Lumine clicking | 1.99 s (1.89) | 4.4 | 1/8.8 |
| 165341 | batch, second run | steps 146-170, Lumine clicking, 1 thought | 1.87 s (1.70) | 4.0 | 1/7.5 |
| 165341 | batch, second run | steps 296-329, Lumine walking, all pipe | 1.64 s (1.53) | 2.75 | 1/4.5 |

The walking stretch's 1/4.5 has two parts:
- At one look per 200 ms its 1.53 s step would give about 1/7.7. That part is overlap, settle and patch.
- The rest is `--repeat auto`: 2.75 looks per game second there, against 5, which is close to `--repeat 2`'s 2.5. The one earlier `--repeat 2` run died at 0:56.

Other notes:
- Logged slots in that stretch (56, 11.2 s) match the timer (12 +/- 1 s), so the time shim holds under overlap.
- Whole runs, median real step without thoughts: control 1.97 s, batch 1.47 s and 1.44 s.

Play:
- Steps from launch to the timer moving: control about 120, batch runs 148 and 144.
- In all three afternoon runs Lumine said it had to hold the mouse to attack, and clicked LB instead of walking for long stretches. The control had 30 gameplay steps and ended at 0:08. Both batch runs died at 0:13 in their first game.
- The morning runs walked about half the time. The cause is unknown: it shows in the control too, but one run each can't separate it from the new loop.

### Research notes (upstream at 7132939)

- **SASH.** Every thought clears the action frames by restoring a recurrent-state checkpoint taken after up to 15 thought rounds. A thought is forced after 119 frames without one. Sliding the window is only a fallback.
- **Ideas for later, one line each:**
  - Force a thought when our window fills.
  - Keep more thought rounds.
  - Add a checkpoint after the episodes, which is Phase 2's 1-token request.
  - Use a GBNF action grammar.
  - Pin threads to one CCD.
- **Their server can't run on this card:** it needs NVIDIA or RDNA3, FP8 and 16 GB or more. The 7900 XTX number (865 ms) is from PR #10.
- **Consecutive frames (run 141849):** menus change 0-8% of the 510 image tokens per step; moving play changes ~100% (the camera scrolls); 28 of 329 pairs are identical.

## Phase 2, first pass (7 Dec evening, `phase2/` and `phase1/seeded_*`)

### The re-read after every thought (cb901cb)

Trace logs (`-lv 4`, seeded replay) show the cause:
- llama-server saves the hybrid model's recurrent state (55.5 MiB a time, host RAM) at each request's last user message. After a thought or a reset, that point is the end of the episodes.
- Each step adds two such checkpoints. Once the default 32 are full, llama-server first erases checkpoints within 8192 tokens of an earlier one, and the episode-boundary checkpoint goes first.
- The next reset or thought then falls back to the system prompt (`cache_n` 1122) and re-reads every episode.

`--ctx-checkpoints 64` (now the default, up to 3.5 GB RAM) keeps the boundary for a whole window. Same seeded replay:

| | 32 checkpoints | 64 checkpoints |
|---|---|---|
| Second thought's re-read | 1744 tokens, 2491 ms | 1151 tokens from `cache_n` 1715, 1782 ms |
| Later thoughts | grows to 2340 tokens, 3343 ms with 3 episodes | ~1100 tokens, the new episode only |
| Window reset | every episode again (2.5 s with 2, ~4 s with 4) | one frame, ~1.08 s |

The sampled actions drift from step 57 on, because a restore changes how the batches split (63% exact after that). All 150 stay valid.

### Frame size (`phase2/res_*.json`, fad6fb6)

60 gameplay frames from a 720p run, scaled down, no history, temperature 0:

| Size | Median step | Same keys as 720p | Moving steps |
|---|---|---|---|
| 720p (twice) | 1811 ms | 1.000 | 3 |
| 540p | 1190 ms | 0.683 | 17 |
| 450p | 909 ms | 0.789 | 12 |

Frame size changes the choice on 20-30% of steps. 450p is no further from 720p than the 540p we use, and 24% faster. Which plays better needs a live A/B, so 540p stays.

### Play: the instruction and the game size (0893a0b)

The instruction now spells out the game: "...survive as long as possible. Weapons fire on their own, so never click to attack: keep walking with W A S D to stay away from enemies, and walk over the gems they drop. On a level-up screen, click one of the upgrade cards with LB."

| Run | Game size | In play | Moving | LB clicks | End |
|---|---|---|---|---|---|
| 164212, 165341, 174312 (old instruction) | 720p | 45-50 steps each | 0-29 | many | died at 0:13 |
| 180112 (new instruction) | 720p | 234 steps, ~1/4.7 speed | 183 of 210 | 0 | alive at 1:27 |
| 181136 (new instruction) | 1080p | 84 steps, ~1/5.5 speed | 60 of 84 | 0 | alive at 0:29 (idled 144 steps on the warning screen first) |

- **Instruction.** One run each, but the change from the old instruction is large.
- **Game size.** The game now renders at 1080p by default, as the model card asks (`--game-size 1920x1080`). At 720p the HUD layout differs from training, and each mouse count crosses 1.5x as much of the screen.
- **Mouse.** XTest moves land 1:1 in pixels in gamescope's Xwayland (probed), so there is no pointer acceleration to correct.
- **Keyboard.** Enter confirmed the character pick in run 181136's frames. No run has reached a level-up yet.

### First level-up (run 182139, 650 steps, 1080p, new instruction)

- Play began at step 216 (timer 0:02), and Lumine was alive at 2:05 when the run ended. That's 123 s of game in 800 s, about 1/6.5 overall, counting 5 thoughts and the level-up screen, where the game timer stops.
- It walked on 264 of 434 play steps.
- **The level-up** came at 1:08 (step 418). Lumine took about 50 steps on that screen, mostly small mouse moves toward a card, then clicked Magic Wand at step 467. The goal is under 15.
- The game highlights the first card when the screen opens, so Enter may take it at once. That's unverified.

## Phase 2, second pass (7 Dec night, `phase2b/`)

### Forcing a thought (00f736c)

Upstream forces a thought after 119 frames without one, and every thought clears the frames. `--force-thought` does the same when our 24-frame window fills, instead of the silent reset.
- **How it's forced.** llama-server's assistant prefill puts an empty `<think>\n\n</think>\n\n` before the prefix (its auto-parser builds the continuation itself), which Lumine never saw in training. So the forced request is a normal request plus a GBNF grammar whose first token must be `<|thought_start|>`. The prompt is the same as any step's.
- **Check** (seeded, window 3, 9 steps): both forced thoughts were valid, with a thought and an action. The step after each re-read only the new round (`cache_n` 1109 then 1730), the same as after a natural thought.
- `--think-first` forces a thought on step 0 the same way.

### More thought rounds (`rounds15_*.json`, seeded, window 6, forced thoughts, 140 frames)

| Rule | Re-read after a thought, under the cap | Past the cap | Mean step |
|---|---|---|---|
| 15 rounds, drop the oldest (upstream) | ~1.1K tokens, 2.0–2.4 s | ~10K tokens, 13–15 s, every thought | 2335 ms |
| 15 rounds, drop back to 8 | same | one 5.6K-token re-read (8.2 s) per 8 thoughts | 1963 ms |

Dropping the oldest round changes the prompt's start, so llama-server re-reads every round left. Upstream's engine doesn't: it cuts the round out of the attention cache, shifts the positions back, and keeps the GDN recurrent state as it is, with no re-read (`evict_turn_span`, `server/sash/engine.py:1813`). That is an approximation llama-server has no way to make. Peak context was 14.5K here; live with window 24 it reached 23,754 tokens of 32,768 (run 211039). The live arm uses `--rounds 15 --rounds-drop-to 8`.

### Start screens and level-ups: instruction probes (`*hist_*.json`)

Replays of real frames with history, three seeds each, where the frames don't react to the actions:

| Probe | Result |
|---|---|
| Photosensitivity screen, 61 frames, old vs new instruction | Space pressed in 1 of 3 seeds, the same seed for both instructions: the one where Lumine thought on step 0 |
| Same, with `--think-first` | Space in 2 of 3; the third thought "I plan to wait for a new prompt" |
| Level-up, 23 frames after it opens; 4 instructions (click with LB; press Enter; "don't use the mouse: press Enter at once"; "press Enter right away… never move the mouse") | **Enter 0 of 12.** Lumine moves the mouse toward the cards; one thought: "I want to look at them all before deciding, so I plan to first move the mouse over the Magic Wand option" |
| Both screens with no history (single frames) | no input at all on any frame |

- **Start screens.** The instruction changes nothing; a thought does. Lumine leaves a start screen when it plans and idles when it doesn't. `--think-first` is on for every live run below.
- **Level-ups.** No wording got Enter. Lumine reads the cards with the mouse first, as a person would. The instruction stays "click one of the upgrade cards with LB".

### Live runs, second pass (10 runs, 400 steps each, `--overlap --repeat auto --think-first`, patched server)

Same instruction as 180112 and 182139. Play stretches are found from the frames (`tools/playsegs.py`: the in-play HUD has a gold XP-bar border on the top row), and game times are read off the timer at each stretch's first and last frame.

| Run | Arm | Reached play | Game time | Moving, play steps | Median step in play | Game speed in play |
|---|---|---|---|---|---|---|
| 202154 | control | step 67 | died 0:17; 2nd game 0:31, alive at end | 44% of 183 | 1589 ms | 1/7.0 |
| 210326 | control | never: 400 steps on the photosensitivity screen | | | | |
| 213729 | control + `--start-keys Space` | step 91 | died 0:38 | 63% of 125 | 1498 ms | 1/5.6 |
| 203359 | `--force-thought` | step 141 | **1:15, alive at end** | 53% of 259 | 1577 ms | 1/6.6 |
| 211039 | `--force-thought --rounds 15 --rounds-drop-to 8` | step 191 | **1:13, alive at end** | 90% of 209 | 1723 ms | 1/5.3 |
| 205252 | original Lumine2, English prompts | step 136 | died 0:47 | 46% of 169 | 1518 ms | 1/5.6 |
| 204624, 212205 | 450p | never: 400 steps each on the photosensitivity screen | | | | |
| 212824 | 450p + Space | step 98 | died 0:24, then 150+ steps on character select | 48% of 104 | 1175 ms | 1/6.0 |
| 214756 | 450p + Space | never: 390 steps on the main menu, 28 clicks that missed START | | | | |

No run reached a level-up.

- **Forced thought.** Both forced runs were alive past 1:13 when they ended, and tonight's lives without it all ended by 0:47 (four deaths, plus one second game cut off at 0:31). But run 182139 earlier the same evening had the same instruction, no forced thought, and was alive at 2:05; 180112 (720p game) was alive at 1:27. So play quality is unsettled. Every run tonight also had `--think-first`, and its effect on play is untested. What forced thoughts did show: both forced runs left the warning screen on their own, on the forced thought at step 75.
- **15 rounds.** No difference from 4 rounds visible in one run each (1:13 vs 1:15). Steps were slower: median 1688 vs 1577 ms from step 141 on. The context was larger (median 13.6K vs 9.5K tokens, peak 23.8K), which added ~44 ms of prompt time; the rest is probably the per-image request overhead (Phase 3), unverified.
- **450p: no answer yet.** Four runs, one reached play (died at 0:24). Two sat on the warning screen, which also took a 540p control (the first thought said "I have officially entered the game" and waited), and one missed START 28 times. Steps in play were 22–26% faster (1175 ms). Whether the menu misses come from 450p is unverified. 540p stays until a rerun with forced thoughts and Space at start.
- **Original Lumine2.** Died at 0:47, inside the EN model's range. With English prompts its thoughts switch language mid-sentence, with broken words: "I will move鼠标 to the center of下方 the screen", "reachedLOORed to5 character selectio0n". All 8 thoughts had Chinese in them. One run.
- **Start screens.** Of the 5 runs with neither forced thoughts nor Space at start, 3 never left the photosensitivity screen. `--think-first` alone wasn't enough: the thought read the warning screen as one to wait on. Forced thoughts (every 25 steps) and `--start-keys Space` both got past it every time.

### Time outside play (frame reuse sizing)

Across the six runs that played, 1345 of 2400 steps (56%) were outside play: menus, character select, death screens. 435 of those repeated the previous frame byte for byte, which the image cache already reuses. The other 910 are where near-identical reuse (Eventful-style) could act. If it skipped the whole vision encoder on each (~317 ms at 540p, measured 7 Dec), it would save ~288 s of these runs' 3947 s, about 7% (an upper bound, estimate). The bigger cost is Lumine spending half its steps in menus at all.

### 450p rerun (7 Dec, 10:29–11:13 PM, all with `--force-thought --think-first --start-keys Space`)

Four runs, interleaved 450p / 540p. Caveat: 225107 and 230104 ran on 223925's leftover llama-server, because their own couldn't bind the port ("couldn't bind HTTP server socket" in their logs). Same binary, model and flags, so their numbers should be comparable, but they aren't clean starts.

| Run | Frames | Reached play | Game time | Moving, play steps | Median step in play | Game speed in play |
|---|---|---|---|---|---|---|
| 222917 | 450p | step 140 | died 0:32 | 31% of 195 | 1184 ms | 1/9.1 |
| 225107 | 450p | never: 396 steps through the menus (character select, the EULA, the main menu), in play only at the last step | | | | |
| 223925 | 540p | step 81 | died 0:29 | 40% of 114 | 1553 ms | 1/7.1 |
| 230104 | 540p | step 64 | **1:35, alive at end** | 62% of 336 | 1583 ms | 1/6.4 |

**Verdict: 540p stays.** Across both passes, 450p reached play in 2 of 6 runs; 540p under the same flags did in 4 of 5 (202154, 210326, 213729, 223925, 230104). Time alive doesn't separate them: the 450p lives ended at 0:24 and 0:32, the matched 540p lives at 0:17, 0:29 and 0:38, with one alive at 1:35. Steps in play were 24% faster at 450p. The menu count is the only clear difference, on few runs. Why 450p is worse at menus is unverified; mouse targets are smaller in the frame, which is one guess.

**New failure after a death (223925).** After GAME OVER, Lumine decided the task was to quit: "I had planned to move the mouse over the QUIT button and click to quit the game". It pressed Esc for a while, then clicked QUIT on the results screen and later on the main menu, and the game closed at step 352 (the client exits with code 1 when the game is gone).
