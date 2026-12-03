---
name: mimir-imgup
description: 图像原尺寸修复或 2×/4× 超分，输出同尺度基线对比的清晰度指标与前后对比图。
---

# mimir-imgup · 图像修复与超分

> 复刻自 **Kandinsky ImageSR 2.0**（魔搭日报 2026-12-02）｜复刻等级 **PROXY**｜锚定 Ω₀⊂⊙∞⊂Ω · DID-BR-000002

## 何时使用

素材放大、关键帧修复、质检前后对比；**不得用于合同/票据/法证等证据类资产**。

## 调用

- MCP 工具：`imgup(input_path, out_dir, scale, sharpen)`
- 命令行：`python3 mimir_imgup.py <img> --scale 2|4 [--sharpen 1.0]`
- 启动 MCP（stdio）：`python3 mimir_imgup_mcp.py`

## 输入 / 输出

- 输入：PNG / JPG / WEBP
- 输出：`<stem>_x2.png`、`<stem>_compare.png` + 指标 JSON

## 边界（必须如实告知用户）

PROXY：确定性 LANCZOS+USM，非扩散超分，无生成式细节补全；指标须与同尺寸基线比较（见 R6）。

## 自测

`python3 mimir_imgup.py --selftest` → 返回 `ok:true` 与逐项 checks。
