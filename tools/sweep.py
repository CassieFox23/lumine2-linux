import base64, json, os, re, subprocess, sys, time, urllib.request
from pathlib import Path

HERE, VID, OUT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
SERVER = os.environ.get("LLAMA_SERVER", os.path.expanduser("~/code/llama.cpp/build/bin/llama-server"))
TAG = os.environ.get("TAG", "")
MODEL = os.path.expanduser("~/models/lumine2/Lumine2-EN.i1-Q4_K_M.gguf")
MMPROJ = os.path.expanduser("~/models/lumine2/Lumine2-EN.mmproj-f16.gguf")
PORT = 18095
BASE = [SERVER, "-m", MODEL, "--mmproj", MMPROJ, "-ngl", "99", "--host", "127.0.0.1", "--port", str(PORT),
        "--ctx-size", "32768", "--parallel", "1", "--special", "--reasoning-format", "none", "--no-webui"] + os.environ.get("EXTRA", "").split()
ACT = re.compile(r"<\|action_start\|>(-?\d+) (-?\d+) (-?\d+)((?:<\|action_sep\|>[^<]*){6})<\|action_end\|>")
body = (HERE / "client_prompts_games_cyberpunk_2077_en.txt").read_text(encoding="utf-8-sig").rstrip()
ending = (HERE / "m_instant.en.txt").read_text(encoding="utf-8-sig").strip()
SYS = (body + "\n\n" + ending).replace("<instruction>", "Progress through the main storyline")


def post(path, req):
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=json.dumps(req).encode(),
                               headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=600))


def img(p):
    return {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(p.read_bytes()).decode()}}


def cpu_secs(pid):
    f = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()
    return (int(f[11]) + int(f[12])) / os.sysconf("SC_CLK_TCK")


def parse(txt):
    m = ACT.search(txt)
    if not m:
        return None
    return {"mouse": tuple(int(x) for x in m.group(1, 2, 3)),
            "keys": [c.strip() for c in m.group(4).split("<|action_sep|>")[1:]]}


def run_config(name, extra, prefix, history=True, n=12):
    name = TAG + name
    proc = subprocess.Popen(BASE + extra, stdout=open(OUT / f"{name}.log", "w"), stderr=subprocess.STDOUT)
    try:
        for _ in range(180):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2)
                break
            except Exception:
                if proc.poll() is not None:
                    return {"name": name, "error": "server exited, see log"}
                time.sleep(1)
        vram = int(open("/sys/class/drm/card1/device/mem_info_vram_used").read()) // 2**20
        frames = sorted(VID.glob(f"{prefix}_*.jpg"))[:n]
        msgs = [{"role": "system", "content": SYS}]
        rows, acts = [], []
        c0, t0 = cpu_secs(proc.pid), time.perf_counter()
        for f in frames:
            user = {"role": "user", "content": [img(f)]}
            m = msgs + [user] if history else [msgs[0], user]
            req = {"messages": m, "max_tokens": 128, "temperature": 0.0, "cache_prompt": True,
                   "chat_template_kwargs": {"enable_thinking": False}}
            t = time.perf_counter()
            r = post("/v1/chat/completions", req)
            wall = (time.perf_counter() - t) * 1000
            txt = r["choices"][0]["message"]["content"]
            tm = r.get("timings", {})
            rows.append({"wall": wall, "pp_n": tm.get("prompt_n"), "pp_ms": tm.get("prompt_ms"),
                         "tg_n": tm.get("predicted_n"), "tg_ms": tm.get("predicted_ms"),
                         "draft_n": tm.get("draft_n"), "draft_acc": tm.get("draft_n_accepted")})
            acts.append(parse(txt))
            if history:
                msgs += [user, {"role": "assistant", "content": txt.removesuffix("<|im_end|>")}]
        cpu = (cpu_secs(proc.pid) - c0) / (time.perf_counter() - t0)
        text_pp = None
        if name.startswith((TAG + "A_", TAG + "B_")):
            filler = " ".join(["neon street rain"] * 290)
            r = post("/v1/chat/completions", {"messages": [{"role": "user", "content": filler}], "max_tokens": 1,
                                              "temperature": 0.0, "cache_prompt": False,
                                              "chat_template_kwargs": {"enable_thinking": False}})
            text_pp = {"n": r["timings"]["prompt_n"], "ms": round(r["timings"]["prompt_ms"])}
        steady = rows[1:]
        med = lambda xs: sorted(xs)[len(xs) // 2]
        res = {"name": name, "vram_mib": vram, "cpu_cores_busy": round(cpu, 2), "steps": len(rows),
               "first_wall_ms": round(rows[0]["wall"]),
               "median_wall_ms": round(med([x["wall"] for x in steady])),
               "median_pp_ms": round(med([x["pp_ms"] for x in steady])),
               "median_pp_tokens": med([x["pp_n"] for x in steady]),
               "median_tg_ms": round(med([x["tg_ms"] for x in steady])),
               "median_tg_tokens": med([x["tg_n"] for x in steady]),
               "draft": [(x["draft_n"], x["draft_acc"]) for x in rows if x["draft_n"]][:4],
               "text_pp": text_pp, "valid": sum(a is not None for a in acts)}
        json.dump({"res": res, "acts": acts}, open(OUT / f"{name}.json", "w"))
        print(json.dumps(res), flush=True)
        return res
    finally:
        proc.terminate()
        try:
            proc.wait(15)
        except subprocess.TimeoutExpired:
            proc.kill()
        time.sleep(2)


which = sys.argv[4:] or ["A", "B", "C", "R"]
if "A" in which:
    run_config("A_ub512", [], "f")
if "B" in which:
    run_config("B_ub2048", ["-b", "2048", "-ub", "2048"], "f")
if "C" in which:
    run_config("C_ub2048_mtp", ["-b", "2048", "-ub", "2048", "--spec-type", "draft-mtp"], "f")
if "R" in which:
    for prefix in ("f", "r540", "r360"):
        run_config(f"R_{prefix}_nohist", ["-b", "2048", "-ub", "2048"], prefix, history=False)
if "S" in which:
    run_config("S_r540_nohist_ub512", [], "r540", history=False)
