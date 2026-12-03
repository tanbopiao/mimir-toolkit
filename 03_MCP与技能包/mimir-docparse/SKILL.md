---
name: mimir-docparse
description: 把 PDF/图片解析为 Markdown + 逐页 JSON（含 OCR 文本与词框 bbox），用于白皮书、合同、卷宗的本地结构化。
---

# mimir-docparse · 文档解析与转换

> 复刻自 **Granite Docling V2**（魔搭日报 2026-12-02）｜复刻等级 **PART**｜锚定 Ω₀⊂⊙∞⊂Ω · DID-BR-000002

## 何时使用

需要从 PDF/扫描件/截图提取可核对的文本与版面定位；批量转换卷宗；合同条款定位。

## 调用

- MCP 工具：`docparse(input_path, out_dir, ocr)`
- 命令行：`python3 mimir_docparse.py <file> --out <dir> [--ocr]`
- 启动 MCP（stdio）：`python3 mimir_docparse_mcp.py`

## 输入 / 输出

- 输入：PDF / PNG / JPG / WEBP / TIFF
- 输出：`<stem>.md`、`<stem>.json`（pages[].text、pages[].blocks[].bbox）

## 边界（必须如实告知用户）

原生文本层完整；表格/多栏结构弱于 Docling V2（未做 TableFormer 级表格重建）；手写弱。

## 自测

`python3 mimir_docparse.py --selftest` → 返回 `ok:true` 与逐项 checks。
