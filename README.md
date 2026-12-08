# lumine2-linux

An unofficial Linux client that runs the Lumine 2 game agent through llama.cpp and a headless gamescope, on a GPU too slow for real time.

[Lumine 2](https://github.com/LumineResearch/Lumine2) is an open AI model from Lumine Research that plays PC games the way a person does: it looks at a screenshot five times a second and answers with keyboard and mouse input. Its official engine needs a fast NVIDIA card. Upstream's README lists an RTX 40- or 50-series card or an H100, with at least 16 GB of video memory, to keep up with a new screenshot every 200 ms. Since 7 Dec 2026 the engine also has experimental support for AMD's newer RDNA 3 cards; its one reported run, on an RX 7900 XTX, peaked at 13.13 GiB.

This is a personal research project, not affiliated with Lumine Research, that runs Lumine 2 on an AMD Radeon RX 6700 XT (12 GB, RDNA2, 2021) instead. One look takes about 1.2 to 2.3 seconds there, depending on frame size and history, so the client pauses the game while the model thinks. It uses [llama.cpp](https://github.com/ggml-org/llama.cpp) to run the model and [gamescope](https://github.com/ValveSoftware/gamescope), Valve's compositor, to run the game off screen.

**[The case study](docs/case-study.md)** compares this card with what Lumine 2 was built for: step times, where the time goes, the hardware gap, and how it plays. It ends with a list of terms. The same numbers as charts are in [the HTML version](docs/case-study.html): download it and open it in a browser.

## How it differs from upstream's client

Upstream's client gained an experimental Linux mode on 7 Dec 2026. It captures the desktop and sends input through a virtual device, in real time. This client is built for a GPU that can't keep up:

- **Step mode.** The game is paused while the model thinks, then runs for one 200 ms action between frames, so Lumine acts on the frame in front of it. With `--overlap`, plain movement steps instead play while the model reads the next frame, so they act on a frame one action old. A game that steps its clock by wall time would jump ahead on each resume. A small preloaded shim (`shim/timeshim.c`, built with gcc on first use) hides the paused time from the game's clocks.
- **A headless gamescope.** The game renders off screen, and frames come from gamescope's PipeWire stream.
- **Fenced input.** XTest input goes only to the Xwayland display this client's own gamescope started. It refuses any display that existed before launch.
- **llama.cpp.** The model runs as a GGUF on `llama-server`, tested with the Vulkan build.

## Needs

- Linux with PipeWire, `gamescope`, GStreamer with the PipeWire plugin, and `pactl`
- Python 3 with Pillow; `python-evdev` for the Ctrl+F12 stop key
- `libX11` and `libXtst`, and gcc for the time shim
- A llama.cpp `llama-server` build with multimodal support
- A Lumine 2 GGUF and its `mmproj` file, for example from `mradermacher/Lumine2-EN-GGUF`

Tested on an RX 6700 XT 12 GB with a Ryzen 9 5900X, on Nobara 44 (Fedora-based) with KDE Plasma, llama.cpp at a105b1924 (Vulkan), and the Lumine2-EN i1-Q4_K_M GGUF.

## Install

The client runs from a clone; there's nothing to build except the time shim, which it compiles with gcc on first use. Get the packages above from your distribution (Pillow and python-evdev too, or from pip inside a virtual environment), build llama.cpp's `llama-server` yourself, then:

```bash
git clone https://github.com/CassieFox23/lumine2-linux
cd lumine2-linux
python3 -m lumine2_linux --help
```

## Use

From the clone:

```bash
python3 -m lumine2_linux \
  --game vampire_survivors_en \
  --cmd ./VampireSurvivors.exe --cwd "/path/to/Vampire Survivors" \
  --env SteamAppId=1794680 \
  --instruction "Start a new run from the main menu, then survive as long as possible" \
  --mode reasoning --max-steps 300 --overlap --repeat auto --force-thought --start-keys Space
```

`--game` names a prompt in `prompts/`. `--server-url` uses a llama-server that is already running; otherwise one is started with the `--server-bin`, `--model` and `--mmproj` paths. Each run is saved under `runs/` with every frame and a `steps.jsonl` of timings and actions.

Stop a run with Ctrl+F12 on any keyboard, Ctrl+C, or by creating `~/.cache/lumine2-linux/stop`.

## How it works

The terms used here are explained in the case study's [Terms](docs/case-study.md#terms) table.

- **Frames**: gamescope renders the game headless; GStreamer reads its PipeWire node and scales frames to `--frame-size` (default 960x540). The pointer is drawn onto each frame, since the stream leaves it out and the model trained with one.
- **Memory**: recent frames pile up to `--window`, then clear at once (a sawtooth), so llama-server can keep reusing its prompt cache. In reasoning mode, steps with a thought are kept as episodes.
- **Sound**: the game's own audio streams are muted unless `--no-mute` is given.
- **Game size**: the game renders at `--game-size` (default 1920x1080), as the model card asks.
- **Overlap** (`--overlap`): when an action is plain held movement, the game plays it while the model reads the next frame; clicks, presses and mouse moves stay one at a time. `--repeat auto` holds a repeated movement one more 200 ms slot during that wait.
- **Forced thoughts** (`--force-thought`): when the window fills without a thought, the next step must think, as upstream's SASH inference does. It's forced with a GBNF grammar on the first token, since llama-server's assistant prefill adds an empty think block. `--think-first` forces one on step 0; `--rounds` and `--rounds-drop-to` set how many thought rounds stay in context.
- **Start screens**: `--start-keys Space` presses keys once before step 1, for a start screen the model would wait on.
- **Server**: the client starts llama-server with MTP drafting and `--ctx-checkpoints 64`, and refuses a port something already answers on. If a `llama-swap` user service is running, the client stops it for the run so the two don't share the GPU, and starts it again afterwards; `--keep-llama-swap` leaves it running. `patches/llama-server-image-cache.patch` makes llama-server keep decoded, preprocessed and encoded frames between requests (same actions as stock in a seeded 150-step test on the fixed version). If the game closes mid-step, the run still cleans up.
- **Tools**: `tools/replay.py` replays a run's frames through a fresh server and times every step; `tools/agree.py` and `tools/keycount.py` compare the chosen inputs; `tools/runstats.py` and `tools/playsegs.py` summarise live runs; `tools/batch.sh` runs live A/B arms. Results are in `results/`; the 7 Dec notes are [`results/2026-12-07/RESULTS.md`](results/2026-12-07/RESULTS.md).

## Help

Open a GitHub issue. A security problem, such as input reaching anything but the client's own display, goes through [SECURITY.md](SECURITY.md) instead.

## Contributing

Issues and pull requests are welcome, results from other cards most of all. Claude, Anthropic's AI model, wrote nearly all of the code and docs here, working for the maintainer, who owns every change. [CONTRIBUTING.md](CONTRIBUTING.md) says how, [AI_POLICY.md](AI_POLICY.md) covers AI-assisted work, and everyone follows the [Code of Conduct](CODE_OF_CONDUCT.md). This is a personal research project kept by one person, so replies can take a while. [DISCLAIMER.md](DISCLAIMER.md) and [PRIVACY.md](PRIVACY.md) say what to watch for when you run it.

## Credits

- [Lumine 2](https://github.com/LumineResearch/Lumine2) by Lumine Research, Apache-2.0. `prompts/_header_en.txt` is the opening of its English Cyberpunk 2077 prompt, up to the game-specific part, and the two `_mode_*_en.txt` files are its English mode endings, unchanged. Its licence is in [`prompts/LICENSE-Apache-2.0`](prompts/LICENSE-Apache-2.0).
- [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT), which `patches/llama-server-image-cache.patch` applies to.
- [gamescope](https://github.com/ValveSoftware/gamescope), [PipeWire](https://pipewire.org/) and [GStreamer](https://gstreamer.freedesktop.org/), which the client calls but doesn't include.
- [Archify](https://github.com/tt-a1i/archify) (MIT) builds `docs/case-study.html`, which carries its viewer. Its licence is in [`docs/LICENSE-Archify-MIT`](docs/LICENSE-Archify-MIT).

## Licence

GPL-3.0, Cassie_Fox. See [LICENSE](LICENSE).
