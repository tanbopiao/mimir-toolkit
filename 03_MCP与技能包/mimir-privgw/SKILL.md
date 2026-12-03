---
name: mimir-privgw
description: 内容只在内存流转、磁盘只留脱敏审计收据的推理转发；收据可对外出示而不泄露原文。
---

# mimir-privgw · 零保留推理网关

> 复刻自 **Amazon Ergo（零数据留存契约）**（魔搭日报 2026-12-02）｜复刻等级 **PART**｜锚定 Ω₀⊂⊙∞⊂Ω · DID-BR-000002

## 何时使用

处理客户敏感数据（合同台账、经营数据）；需要向客户举证'不落盘、不训练、不人工查看'。

## 调用

- MCP 工具：`privgw_chat(prompt, upstream, api_key, model, audit_dir)`
- 命令行：`python3 mimir_privgw.py --prompt '...' --upstream URL --audit-dir D`
- 启动 MCP（stdio）：`python3 mimir_privgw_mcp.py`

## 输入 / 输出

- 输入：prompt + OpenAI 兼容上游地址
- 输出：answer + receipt（prompt_sha256 / 计数 / 时延 / retention 全 false）

## 边界（必须如实告知用户）

PART：契约层完整，不含模型能力；上游的零留存取决于上游厂商，需另签 DPA。

## 自测

`python3 mimir_privgw.py --selftest` → 返回 `ok:true` 与逐项 checks。
