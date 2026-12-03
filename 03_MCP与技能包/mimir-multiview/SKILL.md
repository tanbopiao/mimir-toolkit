---
name: mimir-multiview
description: 把一条自然语言编辑指令编译为头/左腕/右腕三视角提示词束（跨视角几何锚点+禁止项），并对生成图做确定性一致性打分。
---

# mimir-multiview · 多视角指令编译与一致性校验

> 复刻自 **Xiaomi-Robotics-U1**（魔搭日报 2026-12-02）｜复刻等级 **PART**｜锚定 Ω₀⊂⊙∞⊂Ω · DID-BR-000002

## 何时使用

需要同一角色/场景在多视角或多图之间保持形象、光照、色调、拓扑一致；短剧关键帧一致性管控。

## 调用

- MCP 工具：`multiview_compile(instruction, op, scene, subject)`、`multiview_score(image_paths)`
- 命令行：`python3 mimir_multiview.py '指令' --op replace --subject X` / `--score a.png b.png c.png`
- 启动 MCP（stdio）：`python3 mimir_multiview_mcp.py`

## 输入 / 输出

- 输入：自然语言指令 / 多张同场景图
- 输出：三视角 prompts + consistency_checks；0–1 一致性分 + 整改建议

## 边界（必须如实告知用户）

PART：编排与校验层完整，生成能力依赖下游生成器；遮挡自洽为人工项。

## 自测

`python3 mimir_multiview.py --selftest` → 返回 `ok:true` 与逐项 checks。
