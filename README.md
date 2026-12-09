# lumine2-linux

An unofficial Linux client that runs the Lumine 2 game agent through llama.cpp and a headless gamescope, on a GPU too slow for real time.

[Lumine 2](https://github.com/LumineResearch/Lumine2) is an open AI model from Lumine Research that plays PC games the way a person does: it looks at a screenshot five times a second and answers with keyboard and mouse input. Its official engine needs a fast NVIDIA card with at least 16 GB of video memory, and since 7 Dec 2026 has experimental support for AMD's newer RDNA 3 cards.

This client runs it on weaker hardware: an AMD Radeon RX 6700 XT (12 GB, RDNA2, 2021) under Linux. That card can't answer within the model's 200 ms budget, so the client pauses the game while the model thinks, then lets it run for one 200 ms action. Lumine still plays, just slower than real time. The model runs on [llama.cpp](https://github.com/ggml-org/llama.cpp), an open engine for running AI models on ordinary hardware, and the game runs off screen in [gamescope](https://github.com/ValveSoftware/gamescope), Valve's compositor.

It's for anyone with a Linux PC whose graphics card is below what Lumine 2 asks for, and who wants to watch it play anyway or measure how well it does. It's a personal research project, not affiliated with Lumine Research, and so far it has played one game (Vampire Survivors) on one machine. To try it, start at [Before you run it](#before-you-run-it).

| Compared | What Lumine 2 was built for | This client |
| --- | --- | --- |
| Card | RTX 5090 D v2, or a remote H100 | RX 6700 XT, 12 GB |
| Engine | the official one, with 8-bit (FP8) weights | llama.cpp with Vulkan, 4-bit weights in a GGUF file |
| One look | 120 to 156 ms | 1,811 ms at 720p and 1,190 ms at 540p, with no history; median 1,577 ms in live play at 540p |
| The game | runs in real time | paused between looks; 1/5.6 to 1/7.1 of real speed in play |

**[The case study](docs/case-study.md)** explains these numbers: where the time goes, the hardware gap, how much time the software changes saved, and how Lumine plays at a fraction of real time. The same numbers as charts are in [the HTML version](docs/case-study.html): download it and open it in a browser.

## Before you run it

> [!WARNING]
> Lumine 2 presses real keys and moves a real mouse. Unlike the official Windows client, this one sends input only to its own gamescope display, so it can't type into your desktop. Inside the game it can do anything a player can, like overwrite a save or change settings. Watch it while it runs, and stop it with Ctrl+C or Ctrl+F12. This limit on input is a safeguard, not a guarantee: see [DISCLAIMER.md](DISCLAIMER.md).
>
> Lumine Research made Lumine 2 for research, single-player play, game testing and interactive assistance. Don't use it to cheat, to gain an unfair advantage in online multiplayer, or against a game's terms of service.

- **It uses your GPU.** It starts its own `llama-server` with the model on the GPU, unless you point it at one with `--server-url`. If a `llama-swap` user service is running, the client stops it for the run so the two don't share the card, and starts it again afterwards (`--keep-llama-swap` leaves it alone).
- **It keeps every frame.** Each run saves every screenshot the model saw under `runs/`. Frames can show your account name, and the model's written thoughts can name what's on screen. [PRIVACY.md](PRIVACY.md) lists what's kept.
- **It mutes the game.** Only the game's own sound, not your PC's (`--no-mute` keeps it).

## Needs

- Linux with [PipeWire](https://pipewire.org/) and [gamescope](https://github.com/ValveSoftware/gamescope)
- [GStreamer](https://gstreamer.freedesktop.org/) with its PipeWire plugin, and `pactl` from [PulseAudio](https://www.freedesktop.org/wiki/Software/PulseAudio/)'s tools
- [Python](https://www.python.org/downloads/) 3 with [Pillow](https://python-pillow.github.io/), plus [python-evdev](https://python-evdev.readthedocs.io/) for the Ctrl+F12 stop key (from your distribution, or `pip install pillow evdev` in a virtual environment)
- [libX11](https://gitlab.freedesktop.org/xorg/lib/libx11), [libXtst](https://gitlab.freedesktop.org/xorg/lib/libxtst) and [gcc](https://gcc.gnu.org/)
- llama.cpp's `llama-server`, built with Vulkan ([build guide](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md#vulkan)), which takes git, cmake, a C++ compiler and the Vulkan development files
- a GPU with 12 GB of video memory (the only size tried)

On Fedora and Nobara, the test machine had these packages for the list above:

```text
gamescope pipewire-gstreamer gstreamer1-plugins-base pulseaudio-utils python3-pillow python3-evdev libX11 libXtst gcc
git cmake gcc-c++ vulkan-loader-devel spirv-headers-devel glslc
```

Tested on an RX 6700 XT with a Ryzen 9 5900X and 32 GB of RAM, on Nobara 44 (based on Fedora) with KDE Plasma, Python 3.14, gamescope 3.16.23 and llama.cpp at commit a105b1924. No other distribution has been tried.

## Install

1. **The client** runs from a clone, with no build step of its own. It compiles the small time shim it needs with gcc the first time it runs, so there's nothing to build by hand.

   ```bash
   git clone https://github.com/CassieFox23/lumine2-linux ~/lumine2-linux
   ```

2. **llama-server**, built with Vulkan. llama.cpp's [build guide](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md#vulkan) covers the Vulkan build on other distributions. This repo's image-cache patch is optional. It saves time on every look the model takes, and it applies cleanly at the tested commit.

   ```bash
   git clone https://github.com/ggml-org/llama.cpp ~/code/llama.cpp
   cd ~/code/llama.cpp
   git checkout a105b1924
   git apply ~/lumine2-linux/patches/llama-server-image-cache.patch   # optional
   cmake -B build -DGGML_VULKAN=ON
   cmake --build build --config Release
   ```

   Newer llama.cpp commits may work, but the client always starts the server with `--spec-type draft-mtp` (MTP drafting, explained under [How it works](#how-it-works)), so the build must have that option.

3. **The model**: two files from mradermacher's GGUF builds of [Lumine2-EN](https://huggingface.co/LumineResearch/Lumine2-EN), the English-leaning version of Lumine 2. The model file (5.8 GB) comes from the `Lumine2-EN-i1-GGUF` repo. The vision file (0.9 GB) comes from the `Lumine2-EN-GGUF` repo, the only one that has it.

   ```bash
   mkdir -p ~/models/lumine2
   cd ~/models/lumine2
   curl -LO https://huggingface.co/mradermacher/Lumine2-EN-i1-GGUF/resolve/main/Lumine2-EN.i1-Q4_K_M.gguf
   curl -LO https://huggingface.co/mradermacher/Lumine2-EN-GGUF/resolve/main/Lumine2-EN.mmproj-f16.gguf
   ```

The client looks for `~/code/llama.cpp/build/bin/llama-server` and the two files in `~/models/lumine2/` unless you pass `--server-bin`, `--model` and `--mmproj`.

## Use

Vampire Survivors from Steam. Steam's Linux version of the game is a native program, even though its file is named `VampireSurvivors.exe`. `--cmd` runs inside the `--cwd` folder, and the `--env` lines give the game its Steam app ID, as the tested runs did:

```bash
cd ~/lumine2-linux
python3 -m lumine2_linux \
  --game vampire_survivors_en \
  --cmd ./VampireSurvivors.exe \
  --cwd "$HOME/.local/share/Steam/steamapps/common/Vampire Survivors" \
  --env SteamAppId=1794680 --env SteamGameId=1794680 \
  --instruction "Start a new run from the main menu, then survive as long as possible. Weapons fire on their own, so never click to attack: keep walking with W A S D to stay away from enemies, and walk over the gems they drop. On a level-up screen, click one of the upgrade cards with LB." \
  --mode reasoning --max-steps 300 --overlap --repeat auto \
  --force-thought --think-first --start-keys Space \
  --server-bin ~/code/llama.cpp/build/bin/llama-server \
  --model ~/models/lumine2/Lumine2-EN.i1-Q4_K_M.gguf \
  --mmproj ~/models/lumine2/Lumine2-EN.mmproj-f16.gguf
```

The client starts llama-server, launches the game in gamescope, gives it 20 seconds to boot, presses Space once, then takes up to 300 looks. It prints one line a look: the step number; how it was played; how long the look took; the mouse move; the keys held in each of the action's six 33 ms slices; and the start of any thought. These lines are from run 223925's step log in `results/2026-12-07/runs/`:

```text
 152 bridge  3686 ms     +0    +0   |  |  |  |  | D  ~ I moved the mouse to attack and successfully killed some more bats. It seems tha
 153 pipe    4473 ms     +0    +0  D | D | D | D | D | D
 154 pipe    1420 ms     +0    +0  D | D | D | D | D | D
 158 pipe    1518 ms     +0    +0   |  |  |  | S | S
```

`seq` plays the last action, then looks. `pipe` plays plain movement while the model reads the next frame (`--overlap`). `bridge` is the step between the two. Step 152 wrote a thought, and step 153, the look after it, read 2,961 tokens of prompt against the usual 522 ([How it works](#how-it-works) says why).

The run is saved in `runs/<date-time>/`: every frame, a `steps.jsonl` of timings, actions and thoughts, `args.json`, and the logs.

### Stopping a run

Press Ctrl+C in its terminal or create `~/.cache/lumine2-linux/stop`. Ctrl+F12 on any keyboard also works, but only when python-evdev is installed and you can read `/dev/input` (usually by being in the `input` group); otherwise it does nothing. The client cleans up after itself, even if the game closes mid-step.

### Another game

`--game NAME` reads `prompts/NAME.txt` and places it after Lumine 2's shared opening text and before the ending text for the chosen mode. To add a game, copy `prompts/vampire_survivors_en.txt`: it holds the game's name and its controls, written in Lumine's key names (`LB` is the left mouse button). `--cmd` runs exactly as given inside gamescope. Only that one native Linux game has been tried; a Windows game under Proton hasn't.

### Options worth knowing

| Option | Default | What it does |
| --- | --- | --- |
| `--mode` | `instant` | `reasoning` lets the model stop and write a thought |
| `--instruction` | `Survive as long as possible` | the task, in plain words |
| `--max-steps` | `300` | looks before the run ends |
| `--frame-size` | `960x540` | the frames the model sees; it was trained on 720p |
| `--game-size` | `1920x1080` | the size the game renders at, as the model card asks |
| `--overlap` | off | plays plain held movement while the model reads the next frame |
| `--repeat` | `1` | 200 ms slots per look; `auto` adds a second slot when an overlapped movement repeats |
| `--force-thought` | off | when the window fills without a thought, the next look must think |
| `--think-first` | off | makes the first look think, to plan from the start |
| `--window` | `24` | recent frames kept in the prompt before they clear |
| `--rounds` | `4` | past thoughts kept in the prompt (the official engine keeps 15) |
| `--start-keys` | none | keys pressed once before the first look, like `Space` for a start screen |
| `--startup-wait` | `20` | seconds the game gets to boot |
| `--server-url` | none | use a llama-server that's already running |
| `--server-extra` | none | extra llama-server arguments |
| `--realtime` | off | never pause the game, for a card fast enough to play in real time |

`python3 -m lumine2_linux --help` lists them all.

## How it works

The case study's [Terms](docs/case-study.md#terms) table explains the words used here.

- **The game runs off screen.** gamescope, Valve's compositor, runs it headless. Its picture comes out as a PipeWire stream, which GStreamer reads and scales down for the model. The stream leaves out the mouse pointer, so the client draws it back on: the model was trained with one.
- **Input is fenced.** Keys and mouse go through XTest, an X extension for sending input, and only to the X display inside the client's own gamescope. The client refuses any display that existed before the client started.
- **The game waits for the model.** While the model reads a frame, the game is paused; then it runs for one 200 ms action. A small preloaded library (`shim/timeshim.c`) hides the paused time from the game's clocks, so it doesn't jump ahead when it resumes. With `--overlap`, plain movement keeps playing while the model reads, so the model acts on a frame one action old, as it would on a fast card.
- **Old frames clear in batches.** Recent frames pile up until there are `--window` of them, then all clear at once. Because of that, llama-server can reuse what it already read, instead of re-reading every frame on each step. In reasoning mode, each look that wrote a thought stays in the prompt, up to the newest `--rounds` of them. The recent frames clear after each thought. This is a smaller version of the official engine's memory.
- **The server is tuned for this.** The client starts llama-server with MTP drafting: a small extra part of the model guesses tokens ahead. The server also keeps 64 context checkpoints, which are saved points in the prompt it can go back to.
- **Kept thoughts cost a re-read once the list is full.** In run 223925, while the list of kept thoughts was still filling up to `--rounds`, the look after a new thought read only about 1,100 to 1,200 tokens. Once the list was full, each new thought pushed the oldest one out. That changes the prompt just after its fixed opening. So the look after each new thought re-read every kept thought: about 2,900 to 3,100 tokens. `--rounds-drop-to` drops several old thoughts at once, so that happens less often.
- **The server gets its own port and an optional patch.** If something already answers on its port (18095, set with `--port`), the client stops with an error rather than share it. The [image-cache patch](patches/llama-server-image-cache.patch) makes llama-server keep frames it has already processed. In a seeded 150-step test, it chose the same actions as the unpatched server.
- **Thoughts can be forced.** llama-server can't simply start the model's reply with a thought, so `--force-thought` uses a grammar that makes the first token open one.

### Against the official client

Lumine Research's own client gained an experimental Linux mode on 7 Dec 2026. The two differ like this:

| Part | The official client | This client |
| --- | --- | --- |
| The game | on your desktop, in real time | in its own headless gamescope, paused between looks |
| Frames | captured from the desktop | gamescope's PipeWire stream |
| Input | a virtual input device | XTest, to its own gamescope only |
| The model | the official engine | llama.cpp's `llama-server`, from a GGUF file |

## Results and tools

[`results/2026-12-07/RESULTS.md`](results/2026-12-07/RESULTS.md) holds the day's notes run by run. The case study recalculates the measured numbers from the committed files; where the two differ, trust the case study. The scripts in `tools/` produced those results:

| Script | What it does |
| --- | --- |
| `replay.py` | replays a run's saved frames through a fresh server and times every step |
| `agree.py`, `keycount.py` | compare the inputs two replays chose |
| `runstats.py`, `playsegs.py` | summarise live runs, and find which steps were in play |
| `batch.sh` | runs live A/B comparisons one after another |

The other scripts in `tools/` are small tests used while building the client.

## Help

Open a [GitHub issue](https://github.com/CassieFox23/lumine2-linux/issues). A security problem, such as input reaching anything but the client's own display, goes through [SECURITY.md](SECURITY.md) instead.

## Contributing

This is a fun research project kept by one person, so issues and pull requests aren't expected, and replies can take a while. If you do run it on your own card and want to share the numbers, the "Results on my hardware" issue form asks for what's useful. [CONTRIBUTING.md](CONTRIBUTING.md) says how to send anything, and everyone follows the [Code of Conduct](CODE_OF_CONDUCT.md).

Claude, Anthropic's AI model, wrote nearly all of the code and docs here, working for the maintainer, who owns every change. [AI_POLICY.md](AI_POLICY.md) covers AI-assisted work.

## Credits

- [Lumine 2](https://github.com/LumineResearch/Lumine2) by Lumine Research, Apache-2.0. `prompts/_header_en.txt` is the opening of its English Cyberpunk 2077 prompt, up to the game-specific part, and the two `_mode_*_en.txt` files are its English mode endings, unchanged. Its licence is in [`prompts/LICENSE-Apache-2.0`](prompts/LICENSE-Apache-2.0).
- The [Lumine2-EN](https://huggingface.co/LumineResearch/Lumine2-EN) model (Apache-2.0), in [mradermacher](https://huggingface.co/mradermacher)'s GGUF builds, which this repo doesn't include.
- [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT), which `patches/llama-server-image-cache.patch` applies to.
- [gamescope](https://github.com/ValveSoftware/gamescope), [PipeWire](https://pipewire.org/) and [GStreamer](https://gstreamer.freedesktop.org/), which the client calls but doesn't include.
- [Archify](https://github.com/tt-a1i/archify) (MIT) builds `docs/case-study.html`, which carries its viewer. Its licence is in [`docs/LICENSE-Archify-MIT`](docs/LICENSE-Archify-MIT).

## Licence

GPL-3.0, Cassie_Fox. See [LICENSE](LICENSE).
