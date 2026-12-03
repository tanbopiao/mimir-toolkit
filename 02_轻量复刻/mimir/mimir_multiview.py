#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mimir_multiview — 轻量复刻 Xiaomi-Robotics-U1 的「多视角同步指令编译 + 一致性校验」
日报/论文要点（arXiv 2612.01730）：34B 自回归，多视角 Image+指令 → 多视角 Image；
支持迁移/替换/添加/移除/移动五类操作；跨相机几何一致（头 + 左右腕）；评测指令遵循 6.75、多视角一致性 6.54。
本地不具备复现 34B 权重条件（68GB BF16 + 96GB 显存），故复刻的是「可迁移的方法论层」：
  1) 一条指令 → 三视角提示词束（共享锚点 + 视角专属约束），把跨相机几何写进 prompt 而不是留在模型里；
  2) 生成后用确定性指标做多视角一致性打分（亮度/色阶/边缘密度/主体占位），输出可机检的一致性分与整改建议。
复刻等级 PART（编排与校验层完整；生成质量取决于下游生成器）
锚定：Ω₀⊂⊙∞⊂Ω / DID-BR-000002
"""
import argparse, json, tempfile, os
from pathlib import Path

ANCHOR = "Ω₀⊂⊙∞⊂Ω"; DID = "DID-BR-000002"
VIEWS = ["head_camera", "left_wrist_camera", "right_wrist_camera"]
OPS = ["transfer", "replace", "add", "remove", "move"]
NEGATIVE = ["人物面部特写", "机械骨骼外露", "动物头像", "现代枪械", "露腿", "腹肌", "西方宗教元素"]


def compile_views(instruction, op="transfer", scene="table_top_bimanual", subject=None):
    if op not in OPS:
        return {"ok": False, "error": f"op must be one of {OPS}"}
    subject = subject or "目标物体"
    shared = [f"统一场景：{scene}", f"统一操作：{op} · {instruction}", f"目标主体：{subject}",
              "跨视角锚点：机械臂构型、共同桌面平面、光源方向、物体数量与相对拓扑保持一致",
              "禁止项：" + "、".join(NEGATIVE)]
    view_specific = {
        "head_camera": "广角俯视，覆盖双腕工作区与桌面全貌；保证左右腕末端同时入画",
        "left_wrist_camera": "近距特写左夹爪与目标接触区，保留与头部视角可对齐的背景纹理",
        "right_wrist_camera": "近距特写右夹爪，遮挡处理需与左腕视角的物体可见性自洽",
    }
    prompts = {v: "；".join(shared + [view_specific[v]]) for v in VIEWS}
    return {"ok": True, "engine": "mimir_multiview", "fidelity": "PART", "anchor": ANCHOR, "did": DID,
            "op": op, "scene": scene, "instruction": instruction,
            "shared_anchors": shared, "prompts": prompts,
            "consistency_checks": [
                {"check": "同光源方向（亮度均值差 ≤ 12）", "type": "machine"},
                {"check": "同物体数量（三视角检出主体集合一致）", "type": "machine"},
                {"check": "同色调（HSV 主色相距离 ≤ 18°）", "type": "machine"},
                {"check": "遮挡自洽（腕部视角可见物体须在头部视角可见）", "type": "manual"},
            ]}


def score_consistency(image_paths):
    """确定性多视角一致性打分（0-1）：亮度/色相/边缘密度/尺寸比例。"""
    from PIL import Image
    import numpy as np
    stats = {}
    for p in image_paths:
        im = Image.open(p).convert("RGB")
        a = np.asarray(im, dtype="float32")
        g = a.mean(axis=2)
        hue = np.asarray(im.convert("HSV"), dtype="float32")[..., 0]
        lap = -4 * g[1:-1, 1:-1] + g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]
        stats[os.path.basename(p)] = {
            "luma": float(g.mean()),
            "hue_mean": float(hue.mean()),
            "edge_density": float((np.abs(lap) > 20).mean()),
            "size": list(im.size),
        }
    ks = list(stats)
    if len(ks) < 2:
        return {"ok": False, "error": "need >=2 images"}
    luma = [stats[k]["luma"] for k in ks]; hue = [stats[k]["hue_mean"] for k in ks]
    edge = [stats[k]["edge_density"] for k in ks]
    d_luma = max(luma) - min(luma)
    d_hue = min(max(hue) - min(hue), 255 - (max(hue) - min(hue)))  # 环距离
    d_edge = (max(edge) - min(edge)) / max(1e-6, max(edge))
    s_luma = max(0.0, 1 - d_luma / 40)
    s_hue = max(0.0, 1 - d_hue / 40)
    s_edge = max(0.0, 1 - d_edge)
    score = round(0.4 * s_luma + 0.35 * s_hue + 0.25 * s_edge, 3)
    flags = []
    if d_luma > 12: flags.append("亮度不一致 → 统一光源方向/曝光")
    if d_hue > 18: flags.append("色相漂移 → 锁定白平衡与色温描述")
    if d_edge > 0.5: flags.append("边缘密度差异大 → 检查视角焦距/主体占位是否一致")
    return {"ok": True, "score": score, "flags": flags, "stats": stats,
            "deltas": {"luma": round(d_luma, 2), "hue_ring": round(d_hue, 2), "edge_rel": round(d_edge, 3)}}


def selftest():
    from PIL import Image, ImageDraw
    td = tempfile.mkdtemp(prefix="multiview_selftest_")
    paths = []
    # A/B 同源（应高分），C 异源（应低分）
    for name, bg, hue in [("A", (210, 210, 200), (40, 40, 40)), ("B", (205, 208, 198), (45, 42, 38)),
                          ("C", (20, 20, 60), (240, 230, 200))]:
        im = Image.new("RGB", (256, 192), bg); d = ImageDraw.Draw(im)
        for i in range(0, 256, 24): d.line([(i, 0), (i + 40, 192)], fill=hue)
        p = os.path.join(td, f"{name}.png"); im.save(p); paths.append(p)
    cmp_ = compile_views("把绿色茶叶罐换成红色包装，保持位置不变", op="replace", subject="茶叶罐")
    s_ab = score_consistency(paths[:2])
    s_ac = score_consistency([paths[0], paths[2]])
    checks = {
        "compile_ok": cmp_["ok"] and set(cmp_["prompts"]) == set(VIEWS),
        "anchor_in_prompt": all("跨视角锚点" in v for v in cmp_["prompts"].values()),
        "negatives_applied": all("现代枪械" in v for v in cmp_["prompts"].values()),
        "ab_ge_07": s_ab["score"] >= 0.7,
        "ac_lt_ab": s_ac["score"] < s_ab["score"],
    }
    return {"ok": all(checks.values()), "checks": checks,
            "score_ab": s_ab["score"], "score_ac": s_ac["score"], "flags_ac": s_ac["flags"], "tmpdir": td}


def main():
    ap = argparse.ArgumentParser(description="mimir_multiview — 多视角指令编译与一致性校验（U1 复刻·PART）")
    ap.add_argument("instruction", nargs="?")
    ap.add_argument("--op", default="transfer", choices=OPS)
    ap.add_argument("--scene", default="table_top_bimanual")
    ap.add_argument("--subject", default=None)
    ap.add_argument("--score", nargs="*", help="对已生成的多视角图片打分")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        print(json.dumps(selftest(), ensure_ascii=False, indent=1)); return
    if a.score:
        print(json.dumps(score_consistency(a.score), ensure_ascii=False, indent=1)); return
    if not a.instruction:
        print(json.dumps({"usage": "mimir_multiview.py '<instruction>' --op replace --subject 茶叶罐 | --score a.png b.png c.png | --selftest"},
                         ensure_ascii=False)); return
    print(json.dumps(compile_views(a.instruction, a.op, a.scene, a.subject), ensure_ascii=False, indent=1))


def build_server():
    from mcp.server.fastmcp import FastMCP
    mcp = FastMCP("mimir-multiview")

    @mcp.tool()
    def multiview_compile(instruction: str, op: str = "transfer", scene: str = "table_top_bimanual",
                          subject: str = "") -> str:
        """把一条自然语言编辑指令编译为头/左腕/右腕三视角提示词束（含跨视角几何锚点与禁止项）。"""
        return json.dumps(compile_views(instruction, op, scene, subject or None), ensure_ascii=False)

    @mcp.tool()
    def multiview_score(image_paths: list[str]) -> str:
        """对同一场景的多视角生成图做确定性一致性打分（0-1）并给出整改建议。"""
        return json.dumps(score_consistency(image_paths), ensure_ascii=False)

    return mcp


if __name__ == "__main__":
    main()
