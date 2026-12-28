# -*- coding: utf-8 -*-
"""第一步分析：把 126 条记载与真实日食目录逐条匹配，看残差分布。"""
import csv
import math
import cal
import ephem_tools as ET
import resolve


def load_catalog():
    rows = []
    with open("../out/catalog_solar.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            rows.append(r)
    return rows


def main():
    cat = load_catalog()
    # 索引：以“中国地方日”为键
    idx_cn = {}
    for r in cat:
        idx_cn[int(r["jdn_local_cn"])] = r
    recs = resolve.resolve_all()
    out = []
    print(f"{'书':4s}{'序':>3s} {'儒略历日期':16s} {'干支':4s}{'相':6s} | 中国可见 | 全球 | 距最近中国日食(天)")
    for rec in recs:
        j = rec["jdn"]
        m_cn0 = idx_cn.get(j)
        m_cn1 = idx_cn.get(j + 1) or idx_cn.get(j - 1)
        # 最近全球日食（按中国地方日）
        best = None
        for dd in range(-40, 41):
            r = idx_cn.get(j + dd)
            if r:
                if best is None or abs(dd) < abs(best[0]):
                    best = (dd, r)
        # 记录显示的中国可见性：食分>0 且太阳在地平线上
        vis = None
        if m_cn0:
            vis = int(m_cn0["长安_vis"]) or int(m_cn0["洛阳_vis"])
        out.append({**rec, "match_cn_0": int(bool(m_cn0)), "match_cn_pm1": int(bool(m_cn0 or m_cn1)),
                    "nearest_delta": best[0] if best else None,
                    "nearest_vis_cn": (int(best[1]["洛阳_vis"]) or int(best[1]["长安_vis"])) if best else None})
        flag = "●" if m_cn0 else ("○" if m_cn1 else " ")
        print(f"{rec['book']:4s}{rec['seq']:3d} {rec['julian'][:16]:16s} {rec['ganzhi']:4s}{rec['daytype']:6s} "
              f"{flag}  {(str(best[0])+'天' if best else '-'):>6s}  长安={best[1]['长安_vis'] if best else '-'} 洛阳={best[1]['洛阳_vis'] if best else '-'}"
              if best else f"{rec['book']:4s}{rec['seq']:3d} {rec['julian'][:16]:16s} {rec['ganzhi']:4s}{rec['daytype']:6s} {flag}  -")
    with open("../out/records_vs_catalog.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader(); w.writerows(out)
    # 汇总
    for book in ("汉书", "后汉书"):
        sub = [o for o in out if o["book"] == book]
        n = len(sub)
        print(f"\n{book}: n={n}  中国日界0天吻合={sum(o['match_cn_0'] for o in sub)}  ±1天={sum(o['match_cn_pm1'] for o in sub)}")
        from collections import Counter
        c = Counter(o["nearest_delta"] for o in sub)
        print("   最近日食残差分布:", dict(sorted(c.items(), key=lambda kv: -kv[1])[:12]))


if __name__ == "__main__":
    main()
