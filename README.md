# lumine2-linux

Run the Lumine 2 game agent on Linux with an AMD GPU, through llama.cpp and a hidden gamescope.

[Lumine 2](https://github.com/LumineResearch/Lumine2) watches a game's screen and plays with keyboard and mouse. Its official client is Windows-only and its engine targets RTX 5090 and H100 cards. This client runs a Lumine 2 GGUF on `llama-server` (tested with the Vulkan build), runs the game inside a headless gamescope, reads frames from gamescope's PipeWire stream and sends input with XTest to that gamescope's own X display only.

On a GPU too slow for the model's 200 ms step, step mode freezes the game while the model thinks and lets it run for one 200 ms action between frames, so the game plays in slow motion instead of the agent acting on stale frames. A game that steps its clock by wall time would jump ahead on each resume (Vampire Survivors advanced about 0.57 s of game time per step instead of 0.2 s), so a small preloaded shim (`shim/timeshim.c`, built with gcc on first use) subtracts the frozen time from the game's monotonic clocks.

## Requirements

- Linux with PipeWire, `gamescope`, GStreamer with the PipeWire plugin, `pactl`
- Python 3 with Pillow; `python-evdev` for the Ctrl+F12 stop key
- `libX11` and `libXtst`
- A llama.cpp `llama-server` build with multimodal support
- A Lumine 2 GGUF and its `mmproj` file, for example from `mradermacher/Lumine2-EN-GGUF`

## Usage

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

- **Frames**: gamescope renders the game headless; GStreamer reads its PipeWire node and scales frames to `--frame-size` (default 960x540).
- **Input**: XTest events go only to the Xwayland display that this gamescope started. The client refuses any display that existed before launch.
- **Memory**: recent frames pile up to `--window`, then clear at once (a sawtooth), so llama-server can keep reusing its prompt cache. In reasoning mode, steps with a thought are kept as episodes.
- **Sound**: the game's own audio streams are muted unless `--no-mute` is given.
- **Game size**: the game renders at `--game-size` (default 1920x1080), as the model card asks.
- **Overlap** (`--overlap`): when an action is plain held movement, the game plays it while the model reads the next frame; clicks, presses and mouse moves stay one at a time. `--repeat auto` holds a repeated movement one more 200 ms slot during that wait.
- **Forced thoughts** (`--force-thought`): when the window fills without a thought, the next step must think, as upstream's SASH inference does. It's forced with a GBNF grammar on the first token, since llama-server's assistant prefill adds an empty think block. `--think-first` forces one on step 0; `--rounds` and `--rounds-drop-to` set how many thought rounds stay in context.
- **Start screens**: `--start-keys Space` presses keys once before step 1, for a start screen the model would wait on.
- **Server**: the client starts llama-server with MTP drafting and `--ctx-checkpoints 64`, and refuses a port something already answers on. `patches/llama-server-image-cache.patch` makes llama-server keep decoded, preprocessed and encoded frames between requests (same actions as stock in a seeded test). If the game closes mid-step, the run still cleans up.
- **Tools**: `tools/replay.py` replays a run's frames through a fresh server and times every step; `tools/agree.py` and `tools/keycount.py` compare the chosen inputs; `tools/runstats.py` and `tools/playsegs.py` summarise live runs; `tools/batch.sh` runs live A/B arms. Results are in `results/`.

## Credits

- Lumine 2 by Lumine Research, Apache-2.0. The shared prompt header and the mode endings in `prompts/` come from its client.
- llama.cpp, gamescope, PipeWire and GStreamer.

## Licence

GPL-3.0, Cassie_Fox. See [LICENSE](LICENSE).
