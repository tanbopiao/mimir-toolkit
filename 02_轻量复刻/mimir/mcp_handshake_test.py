#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对每个 MCP server 做真实 JSON-RPC 握手：initialize → tools/list，校验工具名。"""
import json, subprocess, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
EXPECT = {"docparse": ["docparse"], "imgup": ["imgup"], "privgw": ["privgw_chat"],
          "multiview": ["multiview_compile", "multiview_score"], "ecomav": ["ecomav_bench", "ecomav_grade"]}
def probe(name):
    p = subprocess.Popen([sys.executable, os.path.join(HERE, f"mimir_{name}_mcp.py")],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
    def send(obj):
        p.stdin.write(json.dumps(obj) + "\n"); p.stdin.flush()
    send({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"zr-test","version":"1.0"}}})
    init = json.loads(p.stdout.readline())
    send({"jsonrpc":"2.0","method":"notifications/initialized","params":{}})
    send({"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}})
    tools = json.loads(p.stdout.readline())
    p.terminate()
    names = [t["name"] for t in tools.get("result",{}).get("tools",[])]
    return {"server": name, "init_ok": "result" in init, "server_name": init.get("result",{}).get("serverInfo",{}).get("name"),
            "tools": names, "expected": EXPECT[name], "pass": "result" in init and set(EXPECT[name]).issubset(set(names))}
if __name__ == "__main__":
    res = [probe(n) for n in EXPECT]
    print(json.dumps(res, ensure_ascii=False, indent=1))
    print("ALL_PASS" if all(r["pass"] for r in res) else "SOME_FAIL")
