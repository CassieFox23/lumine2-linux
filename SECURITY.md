# Security

## Reporting a problem

Use the private report form: this repository's **Security** tab, then **Report a vulnerability**. Only the maintainer can read it. Please don't open a public issue for a security problem.

What counts:

- keyboard or mouse input reaching anything but the Xwayland display the client's own gamescope started, such as your desktop session
- the client accepting a display that existed before it launched
- a game, a prompt file or a model reply making the client run a command or write outside `runs/` and `~/.cache/lumine2-linux/`
- the time shim (`shim/timeshim.c`) or the llama-server patch doing more than they say

A model that plays badly, or a game that crashes, isn't a vulnerability; open a normal issue for those.

## What to expect

This is a personal research project kept by one person. A first reply usually comes within a week. Only the latest commit on `master` is supported.
