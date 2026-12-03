# mimir-toolkit v1.0.0 · 轻量复刻工具包

一句话：把 2026-12-02 魔搭日报里四家大厂的四个能力，抽成**不依赖大算力**的本地可运行工具，接口统一为 MCP + CLI + 技能。

| 工具 | 复刻对象 | 等级 | 你能拿到什么 |
|---|---|---|---|
| mimir-docparse | Granite Docling V2 | PART | PDF/图片 → MD + 逐页 JSON（含 bbox 证据定位） |
| mimir-imgup | Kandinsky ImageSR 2.0 | PROXY | 原尺寸/2×/4× 放大 + 同尺度基线对比指标 |
| mimir-privgw | Ergo 零留存契约 | PART | 内容零落盘转发 + 可对外出示的审计收据 |
| mimir-multiview | Xiaomi-Robotics-U1 | PART | 单指令 → 三视角提示词束 + 一致性打分 |
| mimir-ecomav | WeMM-Ecom / WeMM-Video | PART | 12 题电商/声画小基准 + 幻觉率 + 排行榜 |

## 快速开始

```bash
cd 02_轻量复刻/mimir
python3 mimir_docparse.py 你的文件.pdf --out ./out --ocr
python3 mimir_imgup.py 图.png --scale 2
python3 mimir_multiview.py "把绿色茶叶罐换成红色，位置不变" --op replace --subject 茶叶罐
python3 mimir_ecomav.py --selftest
python3 mimir_privgw.py --prompt "..." --upstream https://your/v1/chat/completions --audit-dir ./audit
```

MCP（stdio）：`python3 mimir_<name>_mcp.py`；注册清单见 `03_MCP与技能包/mcp.json`。

## 验证

`04_验证/verification-results.json`：5/5 模块、24/24 检查项、5/5 MCP 握手全通过。

## 边界

未复刻模型权重（1.1T / 34B / 35B-A3B），本地无对应算力与权重源。复刻的是**契约、编排、评测、解码顺序思想**。
