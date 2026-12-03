#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mimir_docparse — 轻量复刻 Granite Docling V2（文档解析与格式转换）
复刻要点（来自 2026-12-02 魔搭日报）：拖拽 PDF/图片 → 逐页文本/标记 → 多种格式导出。
本地实现路径：pdftotext（原生文本层）+ pdftoppm + tesseract（扫描件 OCR，chi_sim+eng），
不依赖重型视觉模型，单机 < 2s/页，输出 Markdown + 逐页 JSON（含 bbox 标记）。
锚定：Ω₀⊂⊙∞⊂Ω / DID-BR-000002 / 复刻等级 PART（原生文本层完整，版面表格结构弱于 Docling V2）
"""
import argparse, json, os, subprocess, tempfile, hashlib, time
from pathlib import Path

DID = "DID-BR-000002"
ANCHOR = "Ω₀⊂⊙∞⊂Ω"


def _run(cmd, timeout=120):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def ocr_image(img_path, lang="chi_sim+eng"):
    """tesseract → 文本 + TSV 词框（标记层）"""
    code, txt, err = _run(["tesseract", img_path, "stdout", "-l", lang])
    if code != 0:
        return {"text": "", "blocks": [], "error": err.strip()[:200]}
    blocks = []
    code, tsv, _ = _run(["tesseract", img_path, "stdout", "-l", lang, "tsv"])
    if code == 0:
        for line in tsv.splitlines()[1:]:
            c = line.split("\t")
            if len(c) >= 12 and c[11].strip():
                blocks.append({"text": c[11], "bbox": [int(c[6]), int(c[7]), int(c[8]), int(c[9])],
                               "conf": float(c[10])})
    return {"text": txt.strip(), "blocks": blocks}


def pdf_pages(pdf_path, dpi=150):
    code, out, err = _run(["pdfinfo", pdf_path])
    npages = 1
    if code == 0:
        for line in out.splitlines():
            if line.startswith("Pages:"):
                npages = int(line.split(":")[1].strip())
    pages = []
    with tempfile.TemporaryDirectory() as td:
        for i in range(1, npages + 1):
            code, txt, _ = _run(["pdftotext", "-layout", "-f", str(i), "-l", str(i), pdf_path, "-"])
            pages.append({"page": i, "text": txt.strip() if code == 0 else "", "blocks": [], "source": "text_layer"})
    return pages


def pdf_pages_ocr(pdf_path, dpi=150, lang="chi_sim+eng", threshold=20):
    """文本层稀疏的页（<threshold 字符）回退 OCR"""
    pages = pdf_pages(pdf_path)
    with tempfile.TemporaryDirectory() as td:
        for p in pages:
            if len(p["text"]) >= threshold:
                continue
            prefix = os.path.join(td, "p")
            code, _, err = _run(["pdftoppm", "-r", str(dpi), "-f", str(p["page"]), "-l", str(p["page"]),
                                 "-png", "-singlefile", pdf_path, prefix])
            if code != 0:
                p["error"] = err.strip()[:150]
                continue
            res = ocr_image(prefix + ".png", lang)
            p["text"], p["blocks"], p["source"] = res["text"], res["blocks"], "ocr"
            p.pop("error", None)
    return pages


def to_markdown(doc):
    lines = [f"<!-- source: {doc['source_file']} | pages: {doc['page_count']} | anchor: {ANCHOR} -->", ""]
    for p in doc["pages"]:
        lines.append(f"<!-- page {p['page']} · {p['source']} · chars {len(p['text'])} -->")
        lines.append(p["text"] or "_(空白页)_")
        lines.append("")
    return "\n".join(lines)


def parse(input_path, out_dir=None, ocr=False, lang="chi_sim+eng"):
    t0 = time.time()
    src = Path(input_path).expanduser().resolve()
    if not src.exists():
        return {"ok": False, "error": f"not found: {src}"}
    suffix = src.suffix.lower()
    if suffix == ".pdf":
        pages = pdf_pages_ocr(str(src), lang=lang) if ocr else pdf_pages(str(src))
    elif suffix in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"):
        res = ocr_image(str(src), lang)
        pages = [{"page": 1, "text": res["text"], "blocks": res["blocks"], "source": "ocr"}]
    else:
        return {"ok": False, "error": f"unsupported type: {suffix}"}

    doc = {
        "engine": "mimir_docparse", "anchor": ANCHOR, "did": DID,
        "fidelity": "PART", "source_file": src.name, "source_sha256": _sha(src),
        "page_count": len(pages), "elapsed_s": round(time.time() - t0, 3),
        "pages": pages,
        "char_total": sum(len(p["text"]) for p in pages),
        "block_total": sum(len(p["blocks"]) for p in pages),
    }
    if out_dir:
        od = Path(out_dir); od.mkdir(parents=True, exist_ok=True)
        base = od / src.stem
        Path(str(base) + ".md").write_text(to_markdown(doc), encoding="utf-8")
        Path(str(base) + ".json").write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        doc["outputs"] = [str(base) + ".md", str(base) + ".json"]
    doc["ok"] = True
    return doc


def selftest(tmpdir=None):
    from PIL import Image, ImageDraw
    td = tmpdir or tempfile.mkdtemp(prefix="docparse_selftest_")
    img = Image.new("RGB", (900, 320), "white")
    d = ImageDraw.Draw(img)
    d.text((40, 40), "MIMIR DOCPARSE SELFTEST", fill="black")
    d.text((40, 110), "Invoice No. 20261203  Amount 1234.56", fill="black")
    d.text((40, 180), "anchor O0 subset O-infinity", fill="black")
    p = os.path.join(td, "selftest.png")
    img.save(p)
    res = parse(p, out_dir=td)
    txt = res["pages"][0]["text"].upper()
    checks = {
        "engine_ok": res["ok"],
        "text_extracted": "INVOICE" in txt or "20261203" in txt,
        "blocks_ge_1": res["block_total"] >= 1,
        "outputs_written": all(os.path.exists(x) for x in res.get("outputs", [])),
    }
    return {"ok": all(checks.values()), "checks": checks, "sample_text": res["pages"][0]["text"][:160],
            "elapsed_s": res["elapsed_s"], "tmpdir": td}


def main():
    ap = argparse.ArgumentParser(description="mimir_docparse — 轻量文档解析（Granite Docling V2 复刻）")
    ap.add_argument("input", nargs="?", help="PDF 或图片路径")
    ap.add_argument("--out", default=None)
    ap.add_argument("--ocr", action="store_true", help="强制/回退 OCR")
    ap.add_argument("--lang", default="chi_sim+eng")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest or not a.input:
        print(json.dumps(selftest(), ensure_ascii=False, indent=1)); return
    r = parse(a.input, a.out, a.ocr, a.lang)
    print(json.dumps({k: r[k] for k in ("ok", "page_count", "char_total", "block_total", "elapsed_s", "outputs") if k in r},
                     ensure_ascii=False, indent=1))


# ---------- MCP ----------
def build_server():
    from mcp.server.fastmcp import FastMCP
    mcp = FastMCP("mimir-docparse")

    @mcp.tool()
    def docparse(input_path: str, out_dir: str = "", ocr: bool = False) -> str:
        """解析 PDF/图片为 Markdown + 逐页 JSON（含 OCR 文本与词框标记）。"""
        r = parse(input_path, out_dir or None, ocr)
        return json.dumps({k: r.get(k) for k in ("ok", "page_count", "char_total", "block_total", "outputs", "error")},
                          ensure_ascii=False)

    return mcp


if __name__ == "__main__":
    main()
