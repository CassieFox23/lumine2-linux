"""Could a PyTorch/ROCm engine beat llama.cpp's Vulkan kernels on this card?

Times Lumine 2's real matmul and attention shapes (from the GGUF metadata, 7 Dec) in
PyTorch: FP16 and BF16 GEMMs, int8 GEMMs if ROCm offers them, the vision encoder's
attention, and a Triton FP16 matmul. Prints TFLOP/s next to llama.cpp's measured
per-op numbers. Run in its own venv with HSA_OVERRIDE_GFX_VERSION=10.3.0.
"""
import json
import sys
import time

import torch

LLAMA_CPP = {"q4_K matmul (LLM)": 16.0, "q6_K matmul (LLM)": 11.0, "vision attention": 3.9,
             "vision FFN down": 9.6, "other vision matmuls": 15.7}

LLM_M = 520     # image tokens per 540p frame plus a few text tokens
VIS_M = 2040    # vision patches per 540p frame
GEMMS = {
    "LLM ffn up/gate, qkv_gate (4096->12288)": (LLM_M, 4096, 12288),
    "LLM ffn down (12288->4096)": (LLM_M, 12288, 4096),
    "LLM attn q (4096->8192)": (LLM_M, 4096, 8192),
    "LLM out (4096->4096)": (LLM_M, 4096, 4096),
    "vision qkv (1152->3456)": (VIS_M, 1152, 3456),
    "vision ffn up (1152->4304)": (VIS_M, 1152, 4304),
    "vision ffn down (4304->1152)": (VIS_M, 4304, 1152),
    "vision out (1152->1152)": (VIS_M, 1152, 1152),
}


def timeit(fn, flops, reps=30):
    for _ in range(5):
        fn()
    torch.cuda.synchronize()
    t = time.perf_counter()
    for _ in range(reps):
        fn()
    torch.cuda.synchronize()
    dt = (time.perf_counter() - t) / reps
    return {"ms": round(dt * 1000, 3), "tflops": round(flops / dt / 1e12, 2)}


def main():
    dev = torch.device("cuda")
    out = {"torch": torch.__version__, "hip": torch.version.hip, "device": torch.cuda.get_device_name(0),
           "llama_cpp_measured_tflops": LLAMA_CPP, "gemm": {}, "attention": {}, "int8": {}, "triton": {}}
    for name, (m, k, n) in GEMMS.items():
        row = {}
        for dt_name, dt in (("fp16", torch.float16), ("bf16", torch.bfloat16)):
            a = torch.randn(m, k, device=dev, dtype=dt)
            b = torch.randn(k, n, device=dev, dtype=dt)
            row[dt_name] = timeit(lambda: a @ b, 2 * m * k * n)
        out["gemm"][name] = row
        print(name, row, flush=True)

    for dt_name, dt in (("fp16", torch.float16), ("bf16", torch.bfloat16)):
        q = torch.randn(1, 16, VIS_M, 72, device=dev, dtype=dt)
        flops = 4 * 16 * VIS_M * VIS_M * 72
        try:
            out["attention"][f"sdpa {dt_name}"] = timeit(
                lambda: torch.nn.functional.scaled_dot_product_attention(q, q, q), flops)
        except Exception as e:
            out["attention"][f"sdpa {dt_name}"] = {"error": f"{type(e).__name__}: {e}"[:200]}
        qs = q[0]
        out["attention"][f"matmul+softmax {dt_name}"] = timeit(
            lambda: torch.softmax(qs @ qs.transpose(1, 2) * 72 ** -0.5, dim=-1) @ qs, flops)
    print("attention", out["attention"], flush=True)

    try:
        a = torch.randint(-127, 127, (LLM_M, 4096), device=dev, dtype=torch.int8)
        b = torch.randint(-127, 127, (4096, 12288), device=dev, dtype=torch.int8)
        out["int8"]["_int_mm 4096->12288"] = timeit(lambda: torch._int_mm(a, b), 2 * LLM_M * 4096 * 12288)
    except Exception as e:
        out["int8"]["_int_mm"] = {"error": f"{type(e).__name__}: {e}"[:200]}
    print("int8", out["int8"], flush=True)

    try:
        import triton
        import triton.language as tl

        @triton.jit
        def mm(a_ptr, b_ptr, c_ptr, M, N, K, sam, sak, sbk, sbn, scm, scn,
               BM: tl.constexpr, BN: tl.constexpr, BK: tl.constexpr):
            pid_m = tl.program_id(0)
            pid_n = tl.program_id(1)
            rm = pid_m * BM + tl.arange(0, BM)
            rn = pid_n * BN + tl.arange(0, BN)
            rk = tl.arange(0, BK)
            acc = tl.zeros((BM, BN), dtype=tl.float32)
            for k in range(0, K, BK):
                a = tl.load(a_ptr + rm[:, None] * sam + (k + rk)[None, :] * sak,
                            mask=(rm[:, None] < M) & ((k + rk)[None, :] < K), other=0.0)
                b = tl.load(b_ptr + (k + rk)[:, None] * sbk + rn[None, :] * sbn,
                            mask=((k + rk)[:, None] < K) & (rn[None, :] < N), other=0.0)
                acc += tl.dot(a, b)
            tl.store(c_ptr + rm[:, None] * scm + rn[None, :] * scn, acc.to(tl.float16),
                     mask=(rm[:, None] < M) & (rn[None, :] < N))

        m, k, n = GEMMS["LLM ffn up/gate, qkv_gate (4096->12288)"]
        a = torch.randn(m, k, device=dev, dtype=torch.float16)
        b = torch.randn(k, n, device=dev, dtype=torch.float16)
        c = torch.empty(m, n, device=dev, dtype=torch.float16)
        best = None
        for bm, bn, bk in ((64, 64, 32), (128, 64, 32), (64, 128, 32), (128, 128, 32)):
            grid = (triton.cdiv(m, bm), triton.cdiv(n, bn))
            run = lambda: mm[grid](a, b, c, m, n, k, a.stride(0), a.stride(1), b.stride(0), b.stride(1),
                                   c.stride(0), c.stride(1), BM=bm, BN=bn, BK=bk)
            try:
                r = timeit(run, 2 * m * k * n, reps=20)
                r["block"] = [bm, bn, bk]
                if best is None or r["tflops"] > best["tflops"]:
                    best = r
            except Exception as e:
                out["triton"][f"block {bm}x{bn}x{bk}"] = {"error": f"{type(e).__name__}: {e}"[:200]}
        ref = (a.float() @ b.float()).half()
        out["triton"]["runs"] = best is not None
        out["triton"]["best_fp16_matmul_4096->12288"] = best
        out["triton"]["max_abs_err_vs_torch"] = round(float((c.float() - ref.float()).abs().max()), 3) if best else None
        out["triton"]["version"] = triton.__version__
    except Exception as e:
        out["triton"]["error"] = f"{type(e).__name__}: {e}"[:300]
    print("triton", out["triton"], flush=True)

    if len(sys.argv) > 1:
        open(sys.argv[1], "w").write(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
