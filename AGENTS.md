# Working on lumine2-linux

Read this before changing anything; the README says what the client is, and `docs/case-study.md` what was measured.

## Layout

| Path | Holds |
|---|---|
| `lumine2_linux/run.py` | the command line, the run loop (step mode, overlap, repeat), starting and stopping llama-server, cleanup |
| `lumine2_linux/gamescope.py` | the headless gamescope, its Xwayland display and the ownership check, pausing and resuming the game |
| `lumine2_linux/capture.py` | frames from gamescope's PipeWire node through GStreamer |
| `lumine2_linux/xtest.py` | keyboard and mouse input through XTest, to the client's own display only |
| `lumine2_linux/model.py` | prompts, the request to llama-server, parsing replies, the history window and thought episodes |
| `shim/timeshim.c` | the preloaded shim that hides paused time from the game's clocks |
| `patches/llama-server-image-cache.patch` | the llama-server image cache |
| `prompts/` | the shared prompt header, mode endings (from Lumine 2, Apache-2.0) and per-game prompts |
| `tools/` | replay, comparison and run-summary scripts used for the results |
| `results/<date>/` | committed results: replay JSONs, step logs, profiles, and that day's `RESULTS.md` |
| `docs/case-study/` | `make_numbers.py` (every measured number and ratio in the case study), `render.py`, the templates, and the files they generate |

## Rules

1. **Input stays fenced.** Input goes only to the Xwayland display this client's own gamescope started. Never weaken the ownership check, and never send input to a display that existed before launch.
2. **No real-desktop runs.** Don't run the client or a replay unless the person you work for asks: both start llama-server on the GPU, and the client launches a game.
3. **Frames stay out of git.** `runs/` holds screenshots that can show account names. Commit step logs and JSON results only, never frames, and search a step log's thoughts for account names first: they describe what's on screen.
4. **Numbers come from files.** Every measured number and every ratio in the case study comes from `docs/case-study/make_numbers.py`, which reads committed results or names an outside source. Fixed facts (layer counts, frame sizes, versions) may be typed, with their source beside them. Edit the templates (`*.tmpl.md`), never the generated `docs/case-study.md` or `case-study.archify.md`, and rerun `make_numbers.py` then `render.py`.
5. **Say what was measured.** A claim names its run, file or source, and says when it rests on one run. A cause is stated as a cause only when it was measured.
6. **Style.** Match the files: plain Python, no new dependencies without a reason in the commit message. The why of a change goes in the commit message, not a comment.
7. **Commits.** One per piece of work, staged by named path, the message says what and why. Pushes follow the owner's own instructions to you.
8. **A human owner.** Every change belongs to a named person who answers for it ([AI_POLICY.md](AI_POLICY.md)). Leave the pull request template's "Human owner" part for them, and never tick it yourself.

## Checking your work

```sh
python3 -m py_compile lumine2_linux/*.py tools/*.py docs/case-study/*.py
python3 -m lumine2_linux --help > /dev/null
python3 docs/case-study/make_numbers.py && python3 docs/case-study/render.py && git status --porcelain docs/
```

The last line should print nothing unless you meant to change the case study.
