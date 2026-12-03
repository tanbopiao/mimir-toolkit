#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mimir_imgup — 轻量复刻 Kandinsky ImageSR 2.0（原尺寸修复 / 2× / 4× 超分 + 前后对比）
复刻等级 PROXY：日报主体是单步扩散超分，本地无权重与海外权重源（HF 不可达），
故以「确定性重采样 + USM 锐化 + 画质指标」实现同接口的轻量替身；
真实扩散超分落位时只需替换 _enhance_core()，CLI / MCP 契约不变。
锚定：Ω₀⊂⊙∞⊂Ω / DID-BR-000002
"""
import argparse, json, os, tempfile, hashlib, time
from pathlib import Path

ANCHOR = "Ω₀⊂⊙∞⊂Ω"; DID = "DID-BR-000002"


def _metrics(img):
    import numpy as np
    g = np.asarray(img.convert("L"), dtype="float32")
    # 拉普拉斯方差（清晰度）
    lap = (-4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:])
    return {"sharpness_lapvar": round(float(lap.var()), 2),
            "mean_luma": round(float(g.mean()), 2),
            "size": list(img.size)}


def _enhance_core(img, scale, sharpen):
    """可替换核：当前为确定性重采样 + USM。"""
    from PIL import Image, ImageFilter
    w, h = img.size
    if scale != 1:
        img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
    if sharpen > 0:
        img = img.filter(ImageFilter.UnsharpMask(radius=1.6, percent=int(80 * sharpen), threshold=3))
    return img


def upscale(input_path, out_dir=None, scale=2, sharpen=1.0, compare=True):
    from PIL import Image
    t0 = time.time()
    src = Path(input_path).expanduser().resolve()
    if not src.exists():
        return {"ok": False, "error": f"not found: {src}"}
    img = Image.open(src).convert("RGB")
    out = _enhance_core(img, scale, sharpen)
    baseline = _enhance_core(img, scale, 0.0)   # 同尺寸纯重采样基线，用于剥离尺度效应
    m_before, m_after, m_base = _metrics(img), _metrics(out), _metrics(baseline)
    od = Path(out_dir) if out_dir else src.parent
    od.mkdir(parents=True, exist_ok=True)
    outp = od / f"{src.stem}_x{scale}{'_s' if sharpen > 0 else ''}.png"
    out.save(outp)
    res = {"ok": True, "engine": "mimir_imgup", "fidelity": "PROXY", "anchor": ANCHOR, "did": DID,
           "input": str(src), "input_sha256": hashlib.sha256(src.read_bytes()).hexdigest(),
           "output": str(outp), "scale": scale, "before": m_before, "after": m_after,
           "sharpness_gain": round(m_after["sharpness_lapvar"] - m_before["sharpness_lapvar"], 2),
           "sharpness_gain_vs_resize_baseline": round(m_after["sharpness_lapvar"] - m_base["sharpness_lapvar"], 2),
           "elapsed_s": round(time.time() - t0, 3)}
    if compare:
        from PIL import Image as I
        h = 360
        a = img.resize((int(img.width * h / img.height), h)); b = out.resize((int(out.width * h / out.height), h))
        canvas = I.new("RGB", (a.width + b.width + 8, h), "white")
        canvas.paste(a, (0, 0)); canvas.paste(b, (a.width + 8, 0))
        cp = od / f"{src.stem}_compare.png"; canvas.save(cp); res["compare"] = str(cp)
    return res


def selftest():
    from PIL import Image, ImageDraw
    td = tempfile.mkdtemp(prefix="imgup_selftest_")
    img = Image.new("RGB", (320, 200), "white"); d = ImageDraw.Draw(img)
    for i in range(0, 320, 20):
        d.line([(i, 0), (i, 200)], fill=(30, 30, 30))
    d.text((20, 90), "KANDINSKY SR REPLICA", fill="black")
    p = os.path.join(td, "in.png"); img.save(p)
    r2 = upscale(p, td, 2); r4 = upscale(p, td, 4)
    checks = {"x2_ok": r2["ok"] and r2["after"]["size"] == [640, 400],
              "x4_ok": r4["ok"] and r4["after"]["size"] == [1280, 800],
              "sharpness_up_vs_resize": r2["sharpness_gain_vs_resize_baseline"] > 0,
              "compare_written": os.path.exists(r2.get("compare", ""))}
    return {"ok": all(checks.values()), "checks": checks, "x2": {k: r2[k] for k in ("after", "sharpness_gain", "sharpness_gain_vs_resize_baseline")},
            "x4_size": r4["after"]["size"], "tmpdir": td}


def main():
    ap = argparse.ArgumentParser(description="mimir_imgup — 轻量超分/修复（Kandinsky ImageSR 2.0 复刻·PROXY）")
    ap.add_argument("input", nargs="?")
    ap.add_argument("--out", default=None)
    ap.add_argument("--scale", type=int, default=2, choices=[1, 2, 4])
    ap.add_argument("--sharpen", type=float, default=1.0)
    ap.add_argument("--no-compare", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest or not a.input:
        print(json.dumps(selftest(), ensure_ascii=False, indent=1)); return
    print(json.dumps(upscale(a.input, a.out, a.scale, a.sharpen, not a.no_compare), ensure_ascii=False, indent=1))


def build_server():
    from mcp.server.fastmcp import FastMCP
    mcp = FastMCP("mimir-imgup")

    @mcp.tool()
    def imgup(input_path: str, out_dir: str = "", scale: int = 2, sharpen: float = 1.0) -> str:
        """图像修复/放大：原尺寸(scale=1)或 2×/4× 超分，返回画质指标与前后对比图路径。"""
        return json.dumps(upscale(input_path, out_dir or None, scale, sharpen), ensure_ascii=False)

    return mcp


if __name__ == "__main__":
    main()
