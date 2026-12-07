import base64, json, sys, time, urllib.request

URL = sys.argv[1]
MODEL = sys.argv[2]
frames = sys.argv[3:]


def img(path):
    b = base64.b64encode(open(path, "rb").read()).decode()
    return {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b}}


system = "You are a PC game agent. Reply with a short keyboard and mouse action."
msgs = [{"role": "system", "content": system}]
for i, f in enumerate(frames):
    msgs.append({"role": "user", "content": [img(f)]})
    body = {"model": MODEL, "messages": msgs, "max_tokens": 40, "temperature": 0,
            "cache_prompt": True}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t = time.perf_counter()
    r = json.load(urllib.request.urlopen(req, timeout=600))
    wall = (time.perf_counter() - t) * 1000
    tm = r.get("timings", {})
    text = r["choices"][0]["message"]["content"]
    print(json.dumps({"step": i, "wall_ms": round(wall), "prompt_n": tm.get("prompt_n"),
                      "cache_n": tm.get("cache_n"), "prompt_ms": round(tm.get("prompt_ms", 0)),
                      "pred_n": tm.get("predicted_n"), "pred_ms": round(tm.get("predicted_ms", 0)),
                      "pred_tps": round(tm.get("predicted_per_second", 0), 1)}))
    msgs.append({"role": "assistant", "content": text})
