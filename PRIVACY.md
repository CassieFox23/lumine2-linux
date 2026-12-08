# Privacy

lumine2-linux talks only to a llama-server: the one it starts on your own machine (`127.0.0.1`), or the one you name with `--server-url`. It sends nothing anywhere else. The game you run may talk to the internet on its own; that's between you and the game.

## What it keeps on your disk

- **`runs/<date-time>/`**: every frame the model saw, a `steps.jsonl` of timings, actions and the model's thoughts, `args.json`, and logs. Frames are screenshots of the game, so they can show your account name, friends list or anything else the game displays. The model's thoughts in `steps.jsonl` describe what it sees, so they can name those things too. `runs/` is in `.gitignore`; think before you share a frame.
- **`~/.cache/lumine2-linux/`**: the stop file and the time shim's record of how long the game has been paused.
- **`build/`** in the repo: the time shim, compiled on first use.

`args.json` and replay results write paths under your home folder as `~/...`, so a shared results file doesn't carry your user name.

If you point `--server-url` at a llama-server on another machine, frames go to that machine.
