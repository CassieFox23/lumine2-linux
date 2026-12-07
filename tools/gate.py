import base64, io, json, re, sys, time, urllib.request
from pathlib import Path
from PIL import Image

HERE = Path(sys.argv[1])
URL = "http://127.0.0.1:18095"
FRAMES = sys.argv[2:]

ACTION_RE = re.compile(
    r"^(?:<\|thought_start\|>(?P<thought>.+?)<\|thought_end\|>)?"
    r"<\|action_start\|>(?P<dx>-?\d+) (?P<dy>-?\d+) (?P<wheel>-?\d+)"
    r"(?P<chunks>(?:<\|action_sep\|>[^<]*){6})<\|action_end\|>(?:<\|im_end\|>)?\s*$",
    re.S)


def frame_b64(path):
    im = Image.open(path).convert("RGB").resize((1280, 720), Image.BILINEAR)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=95)
    return base64.b64encode(buf.getvalue()).decode()


def user(path):
    return {"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + frame_b64(path)}}]}


def post(path, body):
    req = urllib.request.Request(URL + path, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=600))


def system(mode):
    body = (HERE / "client_prompts_games_cyberpunk_2077_en.txt").read_text(encoding="utf-8-sig").rstrip()
    ending = (HERE / f"m_{mode}.en.txt").read_text(encoding="utf-8-sig").strip()
    return (body + "\n\n" + ending).replace("<history_rounds>", "15").replace(
        "<instruction>", "Progress through the main storyline")


KW = {"enable_thinking": False}


def step(msgs, label):
    body = {"messages": msgs, "max_tokens": 512, "temperature": 1.0, "top_p": 0.99,
            "top_k": 0, "min_p": 0.0, "cache_prompt": True, "chat_template_kwargs": KW}
    t = time.perf_counter()
    r = post("/v1/chat/completions", body)
    wall = (time.perf_counter() - t) * 1000
    text = r["choices"][0]["message"]["content"]
    tm = r.get("timings", {})
    m = ACTION_RE.match(text)
    print(json.dumps({"step": label, "valid": bool(m), "thought": bool(m and m.group("thought")),
                      "wall_ms": round(wall), "prompt_n": tm.get("prompt_n"), "cache_n": tm.get("cache_n"),
                      "prompt_ms": round(tm.get("prompt_ms", 0)), "pred_n": tm.get("predicted_n"),
                      "pred_ms": round(tm.get("predicted_ms", 0))}))
    print("   reply:", repr(text[:400]))
    return text


# 0. rendered prompt ends with a bare assistant header, no <think>
sysmsg = {"role": "system", "content": system("instant")}
rendered = post("/apply-template", {"messages": [sysmsg, user(FRAMES[0])], "chat_template_kwargs": KW})["prompt"]
print("template tail:", repr(rendered[-120:]))
print("has <think>:", "<think>" in rendered)

# 1. instant mode, growing context
msgs = [sysmsg]
for i, f in enumerate(FRAMES + FRAMES[:1]):
    msgs.append(user(f))
    reply = step(msgs, f"instant-{i}")
    msgs.append({"role": "assistant", "content": reply.removesuffix("<|im_end|>")})

# 2. cache check: drop the tail (sawtooth-style reset), keep system + first pair, add a new frame
cut = msgs[:3] + [user(FRAMES[1])]
step(cut, "instant-cut")

# 3. adaptive thinking mode, growing context
msgs = [{"role": "system", "content": system("reasoning")}]
for i, f in enumerate(FRAMES):
    msgs.append(user(f))
    reply = step(msgs, f"adaptive-{i}")
    msgs.append({"role": "assistant", "content": reply.removesuffix("<|im_end|>")})
