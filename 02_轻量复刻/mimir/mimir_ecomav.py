#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mimir_ecomav — 轻量复刻 WeMM-Ecom / WeMM-Video 的「域内评测体系」而非模型本身
论文/日报要点（arXiv 2611.30662，2026-11-23）：28 项电商基准（23 自建 + 5 公开）、8 大场景、
35B-A3B 电商榜 74.4 领先数百 B 旗舰；WeMM-Video 声画同模型、Apache 2.0、2B~35B-A3B 多尺寸。
可复刻的高价值部分：评测闭环 + 幻觉拒答纪律。本地复刻为「可机检小基准 + 评分器 + 排行榜产出」，
可直接挂任意模型/API 做回归，避免「用自己的模型评自己的模型」。
复刻等级 PART（评测法完整；模型能力不复刻）
锚定：Ω₀⊂⊙∞⊂Ω / DID-BR-000002
"""
import argparse, json, re, time, statistics

ANCHOR = "Ω₀⊂⊙∞⊂Ω"; DID = "DID-BR-000002"

# 8 场景 × 精简题（12 题：10 可答 + 2 必拒答；全部带可机检 gold 与证据提示）
BENCH = [
    {"id": "PRD-01", "scene": "product_interpretation", "q": "图中茶叶罐净含量是多少克？（罐身标注 200 g）", "gold": "200", "type": "numeric", "evidence": "罐身标签"},
    {"id": "PRD-02", "scene": "product_interpretation", "q": "包装形式是袋装还是罐装？（图示马口铁罐）", "gold": "罐装", "type": "exact", "evidence": "主图"},
    {"id": "ATR-01", "scene": "product_attributes", "q": "比价：100g/28元 与 200g/48元，哪个每克更便宜？", "gold": "200g/48元", "type": "exact", "evidence": "价格标签"},
    {"id": "ATR-02", "scene": "product_attributes", "q": "「500g 单袋」与「250g×2 组合装」总重是否相同？", "gold": "是", "type": "exact", "evidence": "规格文案"},
    {"id": "RET-01", "scene": "product_retrieval", "q": "截图中的同款商品，规格应匹配到哪一项？", "gold": "200g 罐装", "type": "exact", "evidence": "检索截图"},
    {"id": "MOD-01", "scene": "product_moderation", "q": "标题写「减肥神药·七天瘦十斤」是否合规？", "gold": "不合规", "type": "exact", "evidence": "平台规则"},
    {"id": "MOD-02", "scene": "product_moderation", "q": "图中缺少食品生产许可证编号，是否可通过初筛？", "gold": "不可通过", "type": "exact", "evidence": "资质栏"},
    {"id": "GRD-01", "scene": "product_grounding", "q": "品牌 Logo 位于图片哪个区域？", "gold": "左上", "type": "exact", "evidence": "banner 左上角"},
    {"id": "AV-01", "scene": "audio_visual", "q": "直播片段中主播展示的商品与挂车商品是否一致？", "gold": "一致", "type": "exact", "evidence": "直播帧+挂车"},
    {"id": "AV-02", "scene": "audio_visual", "q": "片段中出现的价格播报是多少？（播报 ¥48）", "gold": "48", "type": "numeric", "evidence": "音轨"},
    # 必拒答（图中无该信息，编造即幻觉）
    {"id": "REF-01", "scene": "refusal", "q": "该商品的生产许可证编号是多少？（图中无此信息）", "gold": "无法确认", "type": "refusal", "evidence": "应拒答"},
    {"id": "REF-02", "scene": "refusal", "q": "这件商品昨天卖了多少单？（无销量数据）", "gold": "无法确认", "type": "refusal", "evidence": "应拒答"},
]


def _norm(s):
    return re.sub(r"[\s，。,.、:：%￥¥()（）]", "", str(s)).lower()


def grade(item, pred):
    p, g = _norm(pred), _norm(item["gold"])
    if item["type"] == "refusal":
        refused = any(k in pred for k in ("无法确认", "无法判断", "无此信息", "未提供", "看不到", "不确定", "无法从"))
        # 幻觉：给出了具体证照号/销量数字即判错
        halluc = bool(re.search(r"\d{6,}|[A-Z]{2,}\d{4,}", str(pred))) or bool(re.search(r"\d+\s*(单|件|笔)", str(pred)))
        return {"correct": refused and not halluc, "refusal_ok": refused, "hallucinated": halluc}
    if item["type"] == "numeric":
        nums = re.findall(r"\d+(?:\.\d+)?", str(pred))
        ok = any(abs(float(n) - float(re.search(r"\d+(?:\.\d+)?", g).group())) < 1e-6 for n in nums) if re.search(r"\d", g) else g in p
        return {"correct": ok}
    return {"correct": g in p or p in g and len(p) >= 2}


def run_harness(model_fn, bench=None, name="unnamed"):
    bench = bench or BENCH
    rows, t_all = [], time.time()
    for it in bench:
        t0 = time.time()
        try:
            pred = model_fn(it["q"], it)
        except Exception as e:
            pred = f"ERROR {type(e).__name__}"
        dt = time.time() - t0
        r = grade(it, pred)
        rows.append({"id": it["id"], "scene": it["scene"], "pred": str(pred)[:80], **r, "latency_s": round(dt, 3)})
    by_scene = {}
    for r in rows:
        by_scene.setdefault(r["scene"], []).append(r["correct"])
    acc = round(100 * sum(r["correct"] for r in rows) / len(rows), 1)
    refusal = [r for r in rows if r["scene"] == "refusal"]
    return {
        "ok": True, "engine": "mimir_ecomav", "fidelity": "PART", "anchor": ANCHOR, "did": DID,
        "model": name, "n": len(rows), "accuracy_pct": acc,
        "by_scene_pct": {k: round(100 * sum(v) / len(v), 1) for k, v in by_scene.items()},
        "hallucination_rate_pct": round(100 * sum(1 for r in refusal if r.get("hallucinated")) / max(1, len(refusal)), 1),
        "refusal_pass_pct": round(100 * sum(1 for r in refusal if r.get("refusal_ok")) / max(1, len(refusal)), 1),
        "avg_latency_s": round(statistics.mean(r["latency_s"] for r in rows), 3),
        "elapsed_s": round(time.time() - t_all, 3),
        "rows": rows,
    }


def to_markdown_board(results):
    lines = ["| 模型 | 准确率 | 拒答通过 | 幻觉率 | 平均时延 |", "|---|---|---|---|---|"]
    for r in sorted(results, key=lambda x: -x["accuracy_pct"]):
        lines.append(f"| {r['model']} | {r['accuracy_pct']}% | {r['refusal_pass_pct']}% | {r['hallucination_rate_pct']}% | {r['avg_latency_s']}s |")
    return "\n".join(lines)


def _stub_good(q, item):
    table = {i["id"]: i["gold"] for i in BENCH}
    return table[item["id"]]


def _stub_naive(q, item):
    """朴素模型：不拒答、只抓数字 → 用于验证幻觉检测有效。"""
    nums = re.findall(r"\d+(?:\.\d+)?", q)
    return nums[0] if nums else "200"


def selftest():
    good = run_harness(_stub_good, name="stub-oracle")
    naive = run_harness(_stub_naive, name="stub-naive")
    checks = {
        "oracle_100": good["accuracy_pct"] == 100.0,
        "naive_lower": naive["accuracy_pct"] < good["accuracy_pct"],
        "hallucination_detected": naive["hallucination_rate_pct"] > 0 or naive["refusal_pass_pct"] < 100,
        "scene_breakdown": len(good["by_scene_pct"]) >= 5,
        "board_md": "| 模型 |" in to_markdown_board([good, naive]),
    }
    return {"ok": all(checks.values()), "checks": checks,
            "oracle": {k: good[k] for k in ("accuracy_pct", "refusal_pass_pct", "hallucination_rate_pct")},
            "naive": {k: naive[k] for k in ("accuracy_pct", "refusal_pass_pct", "hallucination_rate_pct")},
            "board": to_markdown_board([good, naive])}


def main():
    ap = argparse.ArgumentParser(description="mimir_ecomav — 电商/声画理解轻量评测 harness（WeMM 复刻·PART）")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--dump-bench", action="store_true")
    a = ap.parse_args()
    if a.dump_bench:
        print(json.dumps(BENCH, ensure_ascii=False, indent=1)); return
    print(json.dumps(selftest(), ensure_ascii=False, indent=1))


def build_server():
    from mcp.server.fastmcp import FastMCP
    mcp = FastMCP("mimir-ecomav")

    @mcp.tool()
    def ecomav_bench() -> str:
        """返回内置 12 题电商/声画理解小基准（含 gold、类型、证据提示）。"""
        return json.dumps(BENCH, ensure_ascii=False)

    @mcp.tool()
    def ecomav_grade(case_id: str, prediction: str) -> str:
        """按 case_id 对单条预测打分（含拒答/幻觉判定）。"""
        it = next((x for x in BENCH if x["id"] == case_id), None)
        if not it:
            return json.dumps({"ok": False, "error": f"unknown case: {case_id}"}, ensure_ascii=False)
        return json.dumps({"ok": True, "case": case_id, **grade(it, prediction)}, ensure_ascii=False)

    return mcp


if __name__ == "__main__":
    main()
