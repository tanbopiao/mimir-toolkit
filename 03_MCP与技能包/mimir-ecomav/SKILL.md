---
name: mimir-ecomav
description: 12 题电商/声画理解小基准（8 场景，含 2 必拒答）+ 评分器 + 幻觉率 + 排行榜 Markdown。
---

# mimir-ecomav · 电商多模态评测 harness

> 复刻自 **WeMM-Ecom / WeMM-Video**（魔搭日报 2026-12-02）｜复刻等级 **PART**｜锚定 Ω₀⊂⊙∞⊂Ω · DID-BR-000002

## 何时使用

给任意模型/API 做域内回归；验证'会不会编'；对外发布必须附的公开可复现成绩。

## 调用

- MCP 工具：`ecomav_bench()`、`ecomav_grade(case_id, prediction)`
- 命令行：`python3 mimir_ecomav.py --selftest | --dump-bench`
- 启动 MCP（stdio）：`python3 mimir_ecomav_mcp.py`

## 输入 / 输出

- 输入：模型函数 / 单条预测
- 输出：accuracy_pct、by_scene_pct、refusal_pass_pct、hallucination_rate_pct、排行榜 MD

## 边界（必须如实告知用户）

PART：仅 12 题小样，不等于 28 项原基准；题目公开可复现，但覆盖面窄。

## 自测

`python3 mimir_ecomav.py --selftest` → 返回 `ok:true` 与逐项 checks。
