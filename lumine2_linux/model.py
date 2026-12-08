"""Talk to a llama-server running a Lumine 2 GGUF, and keep its history.

llama-server reuses its cache only while the prompt grows at the end, so recent
frames work as a sawtooth: they pile up to the window size, then clear at once,
instead of sliding one frame at a time (which would re-read them all each step).
"""
import base64
import json
import re
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"
THOUGHT_START = "<|thought_start|>"
FORCE_GRAMMAR = "root ::= <|thought_start|> rest\nrest ::= !<|thought_start|>*"
ACTION_RE = re.compile(
    r"^(?:<\|thought_start\|>(?P<thought>.*?)<\|thought_end\|>)?"
    r"<\|action_start\|>(?P<dx>-?\d+) (?P<dy>-?\d+) (?P<wheel>-?\d+)"
    r"(?P<chunks>(?:<\|action_sep\|>[^<]*){6})<\|action_end\|>", re.S)


def build_system_prompt(game, mode, instruction, history_rounds=4):
    header = (PROMPTS / "_header_en.txt").read_text(encoding="utf-8").rstrip()
    body = (PROMPTS / f"{game}.txt").read_text(encoding="utf-8").strip()
    ending = (PROMPTS / f"_mode_{mode}_en.txt").read_text(encoding="utf-8").strip()
    text = header + "\n\n" + body + "\n\n" + ending
    return text.replace("<history_rounds>", str(history_rounds)).replace("<instruction>", instruction)


@dataclass
class Action:
    dx: int = 0
    dy: int = 0
    wheel: int = 0
    chunks: list = field(default_factory=lambda: [[] for _ in range(6)])
    thought: str = ""
    valid: bool = False


def parse_action(text):
    m = ACTION_RE.match(text.strip())
    if not m:
        return Action()
    chunks = [c.split() for c in m.group("chunks").split("<|action_sep|>")[1:]]
    return Action(int(m.group("dx")), int(m.group("dy")), int(m.group("wheel")), chunks,
                  (m.group("thought") or "").strip(), True)


class LumineClient:
    def __init__(self, url, system_prompt, mode="instant", window=24, history_rounds=4,
                 temperature=1.0, top_p=0.99, timeout=120, extra=None, force_thought=False, rounds_drop_to=None,
                 think_first=False):
        self.url = url.rstrip("/")
        self.system = {"role": "system", "content": system_prompt}
        self.mode, self.window, self.history_rounds = mode, window, history_rounds
        self.rounds_drop_to = history_rounds if rounds_drop_to is None else rounds_drop_to
        self.temperature, self.top_p, self.timeout = temperature, top_p, timeout
        self.extra = extra or {}
        self.force_thought = force_thought and mode == "reasoning"
        self.think_first = think_first and mode == "reasoning"
        self.steps = 0
        self.episodes = []     # reasoning rounds: [user, assistant] pairs
        self.recent = []       # sawtooth window of [user, assistant] pairs

    def _messages(self, user):
        msgs = [self.system]
        for pair in self.episodes + self.recent:
            msgs += pair
        return msgs + [user]

    def step(self, jpeg_bytes):
        user = {"role": "user", "content": [{"type": "image_url", "image_url": {
            "url": "data:image/jpeg;base64," + base64.b64encode(jpeg_bytes).decode()}}]}
        full = len(self.recent) >= self.window
        force = (full and self.force_thought) or (self.think_first and self.steps == 0)
        self.steps += 1
        if full and not force:
            self.recent = []
        req = {"messages": self._messages(user), "max_tokens": 512 if self.mode == "reasoning" else 64,
               "temperature": self.temperature, "top_p": self.top_p, "top_k": 0, "min_p": 0.0,
               "cache_prompt": True, "chat_template_kwargs": {"enable_thinking": False}, **self.extra}
        if force:
            req["grammar"] = FORCE_GRAMMAR
        t = time.perf_counter()
        r = urllib.request.urlopen(urllib.request.Request(
            self.url + "/v1/chat/completions", data=json.dumps(req).encode(),
            headers={"Content-Type": "application/json"}), timeout=self.timeout)
        reply = json.load(r)
        wall_ms = (time.perf_counter() - t) * 1000
        text = reply["choices"][0]["message"]["content"].removesuffix("<|im_end|>")
        if force and not text.startswith(THOUGHT_START):
            text = THOUGHT_START + text
        action = parse_action(text)
        pair = [user, {"role": "assistant", "content": text}]
        if action.thought and self.mode == "reasoning":
            self.episodes = self.episodes + [pair]
            if len(self.episodes) > self.history_rounds:
                self.episodes = self.episodes[-self.rounds_drop_to:]
            self.recent = []
        elif force:
            self.recent = [pair]
        else:
            self.recent.append(pair)
        tm = reply.get("timings", {})
        return action, text, {"forced": force, "wall_ms": round(wall_ms), "prompt_n": tm.get("prompt_n"),
                              "prompt_ms": round(tm.get("prompt_ms", 0)), "gen_n": tm.get("predicted_n"),
                              "gen_ms": round(tm.get("predicted_ms", 0)), "cache_n": tm.get("cache_n")}
