# -*- coding: utf-8 -*-
"""第二步分析：年代指纹扫描。

假设 H(Δy, x)：记载的绝对年代整体偏移 Δy 年（Δy 可为负），且干支日相对真实日期再偏 x 天。
对每个 (Δy, x)，统计 126 条日食记载中有多少条能与真实日食对扣上：
  - global: 该日（中国地方日）地球上有日食（不限可见地）
  - 长安 / 洛阳 / 罗马: 该日该地可见偏食
"""
import csv
import json
import cal
import resolve

XMAX = 15
DYMAX = 700


def load_catalog():
    glob, vis = set(), {}
    for city in ("长安", "洛阳", "罗马"):
        vis[city] = set()
    rows = []
    with open("../out/catalog_solar.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            rows.append(r)
            d_cn = int(r["jdn_local_cn"])
            glob.add(d_cn)
            for city in ("长安", "洛阳", "罗马"):
                if int(r[f"{city}_vis"]):
                    vis[city].add(int(r[f"{city}_day"]))
    return rows, glob, vis


def scan(recs, glob, vis):
    """返回 {dy: {key: [counts for x=-XMAX..XMAX]}}，键含总量与分书。"""
    keys = ("global", "cn_local", "长安", "洛阳", "罗马",
            "global_h", "global_hs", "cn_local_h", "cn_local_hs")
    XR = list(range(-XMAX, XMAX + 1))
    sh = [round(365.2425 * dy) for dy in range(-DYMAX, DYMAX + 1)]
    res = {dy: {k: [0] * len(XR) for k in keys} for dy in range(-DYMAX, DYMAX + 1)}
    for r in recs:
        base0 = r["jdn"]
        is_h = r["book"] == "汉书"
        for i, dy in enumerate(range(-DYMAX, DYMAX + 1)):
            base = base0 + sh[i]
            R = res[dy]
            for k, x in enumerate(XR):
                d = base + x
                if d in glob:
                    R["global"][k] += 1
                    if is_h:
                        R["global_h"][k] += 1
                    else:
                        R["global_hs"][k] += 1
                if d in vis["长安"] or d in vis["洛阳"]:
                    R["cn_local"][k] += 1
                    if is_h:
                        R["cn_local_h"][k] += 1
                    else:
                        R["cn_local_hs"][k] += 1
                if d in vis["长安"]:
                    R["长安"][k] += 1
                if d in vis["洛阳"]:
                    R["洛阳"][k] += 1
                if d in vis["罗马"]:
                    R["罗马"][k] += 1
    return res


def main():
    rows, glob, vis = load_catalog()
    recs = resolve.resolve_all()
    recs_h = [r for r in recs if r["book"] == "汉书"]
    recs_hs = [r for r in recs if r["book"] == "后汉书"]
    all_res = scan(recs, glob, vis)

    out = []
    for dy in sorted(all_res):
        for k, x in enumerate(range(-XMAX, XMAX + 1)):
            out.append({"dy": dy, "x": x,
                        "global": all_res[dy]["global"][k],
                        "cn_local": all_res[dy]["cn_local"][k],
                        "changan": all_res[dy]["长安"][k],
                        "luoyang": all_res[dy]["洛阳"][k],
                        "rome": all_res[dy]["罗马"][k],
                        "global_hanshu": all_res[dy]["global_h"][k],
                        "global_houshanshu": all_res[dy]["global_hs"][k],
                        "cn_local_hanshu": all_res[dy]["cn_local_h"][k],
                        "cn_local_houshanshu": all_res[dy]["cn_local_hs"][k]})
    with open("../out/fit_scan_solar.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader(); w.writerows(out)

    # 结果摘要
    def top(key, m=8):
        s = sorted(out, key=lambda d: -d[key])[:m]
        return [(d["dy"], d["x"], d[key]) for d in s]
    print("=== 全局日食判据 ===")
    print("top global:", top("global"))
    print("top cn_local:", top("cn_local"))
    print("top rome:", top("rome"))
    print("=== 仅看 Δy=0 的 x 剖面 ===")
    for key in ("global", "cn_local", "changan", "luoyang", "rome"):
        prof = [(d["x"], d[key]) for d in out if d["dy"] == 0]
        print(key, prof)
    print("Δy=0,x=0 明细: ", [d for d in out if d["dy"] == 0 and d["x"] == 0])
    # 每个 Δy 的最优 x（按 global）
    print("=== 每个 Δy 的 global 最优 ===")
    best = {}
    for d in out:
        c = best.get(d["dy"])
        if c is None or d["global"] > c[1]:
            best[d["dy"]] = (d["x"], d["global"])
    dist = {}
    for dy, (x, v) in best.items():
        dist.setdefault(v, []).append(dy)
    for v in sorted(dist, reverse=True)[:12]:
        print("  hits=%d  Δy=%s" % (v, dist[v][:12]), "..." if len(dist[v]) > 12 else "")
    # 存储摘要 JSON
    json.dump({"top_global": top("global"), "top_cn_local": top("cn_local"), "top_rome": top("rome")},
              open("../out/scan_summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
