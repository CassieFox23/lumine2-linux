# Contributing

This is a fun research project kept by one person, so issues and pull requests aren't expected, and replies can take a while. If you do send one, here's how.

## Issues

- **Results from your own hardware**: use the "Results on my hardware" template. Numbers from other cards, especially other AMD or 12 GB ones, are the most useful thing you can send.
- **A bug** (a crash, a run that won't start, input going somewhere it shouldn't): use the "Bug" template.
- **A security problem**, including input reaching anything but the client's own gamescope display: don't open an issue. See [SECURITY.md](SECURITY.md).

Don't attach frames from `runs/`: they can show your account name and anything else the game displays. Step logs (`steps.jsonl`) and replay JSONs are usually fine, but the model's thoughts in them describe what's on screen, so search them for your account name before you share one.

## Pull requests

Open an issue first for anything bigger than a small fix, so we can agree on the shape before you spend time on it.

A change is ready when:

- input still goes only to the Xwayland display the client's own gamescope started, and the client still refuses any display that existed before launch
- any AI help is named in the pull request, as [AI_POLICY.md](AI_POLICY.md) asks
- `python3 -m py_compile lumine2_linux/*.py tools/*.py docs/case-study/*.py` passes
- `python3 -m lumine2_linux --help` still prints the options
- if it touches the case study, `python3 docs/case-study/make_numbers.py && python3 docs/case-study/render.py` leaves `git status` clean, and every measured number comes from `make_numbers.py`
- a change to the run loop, the server flags or the patch says which card it was tested on, with a replay or a live run's numbers before and after

By contributing you agree your work is released under the GPL-3.0, the same as the rest of the project.

Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md).
