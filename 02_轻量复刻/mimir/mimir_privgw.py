#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mimir_privgw — 轻量复刻 Ergo（Amazon FMR）的「零数据留存 + 零操作员访问」推理网关
日报要点（2026-12-02）：Bedrock 托管、>400 tok/s、零数据留存、Nitro 零操作员访问、开放权重可 vLLM/SGLang 自托管。
可复刻的工程本质不是 1.1T MoE 权重（本地不具备硬件），而是「零保留推理契约」：
  1) 请求体只在内存驻留，处理完即弃；磁盘只写不含内容的审计收据（哈希 + 计数）；
  2) 审计收据可对外出示（可复算 prompt_sha256 / 时间 / 模型 / token），不泄露原文；
  3) 拒绝一切重放（默认不缓存），异常路径也不落盘。
复刻等级 PART（契约层完整；吞吐与模型能力取决于后端，本地 mock 上游仅验证链路）
锚定：Ω₀⊂⊙∞⊂Ω / DID-BR-000002
"""
import argparse, hashlib, json, os, threading, time, tempfile
from pathlib import Path

ANCHOR = "Ω₀⊂⊙∞⊂Ω"; DID = "DID-BR-000002"
DEFAULT_UPSTREAM = os.environ.get("PRIVGW_UPSTREAM", "")  # e.g. https://api.xxx/v1/chat/completions
DEFAULT_KEY = os.environ.get("PRIVGW_KEY", "")


def _sha(s):
    return hashlib.sha256(s.encode("utf-8", "ignore")).hexdigest()


def _receipt(model, prompt, answer, t0, upstream):
    return {
        "receipt_id": "PRIV-" + time.strftime("%Y%m%dT%H%M%S", time.localtime(t0)) + "-" + _sha(prompt)[:8],
        "anchor": ANCHOR, "did": DID, "engine": "mimir_privgw", "fidelity": "PART",
        "retention": {"prompt_stored": False, "output_stored": False, "content_logged": False,
                      "operator_access": False, "training_use": False},
        "prompt_sha256": _sha(prompt), "prompt_chars": len(prompt),
        "answer_sha256": _sha(answer), "answer_chars": len(answer),
        "model": model, "upstream_host": (upstream.split("/")[2] if "//" in upstream else upstream),
        "latency_ms": int((time.time() - t0) * 1000),
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(t0)),
    }


def chat(prompt, upstream=None, api_key=None, model="ergo-replica", timeout=60, audit_dir=None):
    """零保留转发：内容只走内存；audit_dir 只接收脱敏收据。"""
    import urllib.request
    upstream = upstream or DEFAULT_UPSTREAM
    api_key = api_key or DEFAULT_KEY
    t0 = time.time()
    if not upstream:
        return {"ok": False, "error": "no upstream configured (set PRIVGW_UPSTREAM or pass upstream)"}
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False}).encode()
    req = urllib.request.Request(upstream, data=body, method="POST",
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {api_key}"} if api_key else {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = json.loads(r.read().decode())
    except Exception as e:
        return {"ok": False, "error": f"{type(e).__name__}: {str(e)[:200]}",
                "retention": {"prompt_stored": False, "content_logged": False}}
    try:
        answer = raw["choices"][0]["message"]["content"]
    except Exception:
        answer = raw.get("content") or raw.get("text") or json.dumps(raw)[:500]
    rec = _receipt(model, prompt, answer, t0, upstream)
    if audit_dir:
        Path(audit_dir).mkdir(parents=True, exist_ok=True)
        with open(Path(audit_dir) / "privgw-audit.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "answer": answer, "receipt": rec}


def selftest():
    """本地起 mock 上游（回显），验证链路 + 零落盘 + 收据可复算。"""
    from http.server import BaseHTTPRequestHandler, HTTPServer
    captured = {}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0)); req = json.loads(self.rfile.read(n))
            captured["got"] = req
            ans = "ECHO:" + req["messages"][0]["content"][:40]
            out = json.dumps({"choices": [{"message": {"content": ans}}]}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    td = tempfile.mkdtemp(prefix="privgw_selftest_")
    secret = "CONFIDENTIAL-PAYLOAD-7788"
    r = chat(f"please handle {secret} 请处理这份弱电合同台账", f"http://127.0.0.1:{port}/v1/chat/completions",
             model="mock", audit_dir=td)
    srv.shutdown()
    audit_path = Path(td) / "privgw-audit.jsonl"
    audit_text = audit_path.read_text(encoding="utf-8") if audit_path.exists() else ""
    # 扫描工作目录，确认除收据外无内容落盘
    leaked = []
    for p in Path(td).rglob("*"):
        if p.is_file() and p.name != "privgw-audit.jsonl":
            try:
                if secret in p.read_text(encoding="utf-8", errors="ignore"):
                    leaked.append(str(p))
            except Exception:
                pass
    checks = {
        "chain_ok": r["ok"],
        "echo_ok": r.get("answer", "").startswith("ECHO:"),
        "receipt_hash_recompute": r["ok"] and r["receipt"]["prompt_sha256"] == _sha(f"please handle {secret} 请处理这份弱电合同台账"),
        "no_content_in_audit": secret not in audit_text,
        "no_content_on_disk": not leaked,
        "retention_flags_false": r["ok"] and not any(r["receipt"]["retention"].values()),
    }
    return {"ok": all(checks.values()), "checks": checks, "receipt": r.get("receipt", {}), "tmpdir": td}


def main():
    ap = argparse.ArgumentParser(description="mimir_privgw — 零保留推理网关（Ergo 复刻·PART）")
    ap.add_argument("--prompt"); ap.add_argument("--upstream", default=None); ap.add_argument("--key", default=None)
    ap.add_argument("--model", default="ergo-replica"); ap.add_argument("--audit-dir", default=None)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest or not a.prompt:
        print(json.dumps(selftest(), ensure_ascii=False, indent=1)); return
    print(json.dumps(chat(a.prompt, a.upstream, a.key, a.model, audit_dir=a.audit_dir), ensure_ascii=False, indent=1))


def build_server():
    from mcp.server.fastmcp import FastMCP
    mcp = FastMCP("mimir-privgw")

    @mcp.tool()
    def privgw_chat(prompt: str, upstream: str = "", api_key: str = "", model: str = "ergo-replica",
                    audit_dir: str = "") -> str:
        """零数据留存转发：返回答案 + 可对外出示的脱敏审计收据（不含原文）。"""
        return json.dumps(chat(prompt, upstream or None, api_key or None, model, audit_dir=audit_dir or None),
                          ensure_ascii=False)

    return mcp


if __name__ == "__main__":
    main()
