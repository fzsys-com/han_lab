# -*- coding: utf-8 -*-
"""生成报告用图：残差直方图、年代偏移扫描曲线、地点热力图。"""
import csv
import math
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib
import resolve

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
OUT = "../out/figures"
os.makedirs(OUT, exist_ok=True)


def load_catalog():
    rows = list(csv.DictReader(open("../out/catalog_solar.csv", encoding="utf-8-sig")))
    return {int(r["jdn_local_cn"]): r for r in rows}, rows


def fig_residuals():
    by_day, _ = load_catalog()
    recs = resolve.resolve_all()
    res = []
    for r in recs:
        best = None
        for d in range(-20, 21):
            if (r["jdn"] + d) in by_day and (best is None or abs(d) < abs(best)):
                best = d
        res.append(best)
    bins = list(range(-3, 4))
    counts = [sum(1 for x in res if x == b) for b in bins]
    none = sum(1 for x in res if x is None or abs(x) > 3)
    fig, ax = plt.subplots(figsize=(7.2, 3.8), dpi=150)
    labels = [str(b) for b in bins] + ["无±3日内\n日食"]
    vals = counts + [none]
    colors = ["#c0392b" if b == 0 else "#95a5a6" for b in bins] + ["#7f8c8d"]
    bars = ax.bar(range(len(vals)), vals, color=colors)
    for i, v in enumerate(vals):
        ax.text(i, v + 1.2, str(v), ha="center", fontsize=9)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels)
    ax.set_xlabel("残差 = 真实日食所在日（中国地方日） − 记载推得日（天）")
    ax.set_ylabel("记载条数")
    ax.set_title("图1  126条日食记载与真实日食的对扣残差（Δy=0）")
    ax.set_ylim(0, max(vals) * 1.15)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(f"{OUT}/fig1_residuals.png")
    plt.close(fig)
    return {"bins": bins, "counts": counts, "none": none}


def fig_scan():
    rows = list(csv.DictReader(open("../out/fit_scan_solar.csv", encoding="utf-8-sig")))
    dys = sorted({int(r["dy"]) for r in rows})
    gl, cn = [], []
    for dy in dys:
        sub = [r for r in rows if int(r["dy"]) == dy]
        gl.append(max(int(r["global"]) for r in sub))
        cn.append(max(int(r["cn_local"]) for r in sub))
    fig, axes = plt.subplots(3, 1, figsize=(8.4, 8.2), dpi=150,
                             gridspec_kw={"height_ratios": [0.8, 1, 1]})
    # (a) Δy=0 时 x 剖面
    x0 = [(int(r["x"]), int(r["global"]), int(r["cn_local"])) for r in rows if int(r["dy"]) == 0]
    xs = [t[0] for t in x0]
    axes[0].bar(xs, [t[1] for t in x0], color="#34495e", width=0.8)
    axes[0].set_xlim(-15.7, 15.7)
    axes[0].set_ylabel("命中条数（全球有食）")
    axes[0].set_title("图2  (a) 固定 Δy=0，逐日偏置 x 的命中剖面：只有 x=0 立得住", fontsize=10)
    axes[0].text(0.3, 92, "x=0: 97条", fontsize=9)
    axes[0].text(1.2, 12, "x=+1: 3条", fontsize=9)
    # (b) 全球判据的 Δy 扫描
    axes[1].plot(dys, gl, lw=0.8, color="#2c3e50")
    axes[1].set_ylabel("全局最优命中数")
    axes[1].set_title("(b) 逐 Δy 扫描（每个 Δy 取最优 x）—— 弱判据“全球某处有食”的伪峰（食周周期混叠）", fontsize=10)
    for dy_, v_, tx, ty in ((0, 97, 90, 78), (-195, 96, -560, 84), (354, 95, 420, 78)):
        axes[1].annotate(f"Δy={dy_}, {v_}条", xy=(dy_, v_), xytext=(tx, ty),
                         arrowprops=dict(arrowstyle="->", lw=0.8), fontsize=8)
    axes[1].set_ylim(68, 103)
    # (c) 都城可见判据
    axes[2].plot(dys, cn, lw=0.8, color="#c0392b")
    axes[2].set_ylabel("全局最优命中数")
    axes[2].set_xlabel("年份偏移 Δy（年）")
    axes[2].set_title("(c) 同一扫描，改用强判据“长安/洛阳当日可见”—— 唯一主峰在 Δy=0", fontsize=10)
    axes[2].annotate("Δy=0, 81条", xy=(0, 81), xytext=(70, 60),
                     arrowprops=dict(arrowstyle="->", lw=0.8), fontsize=8)
    axes[2].set_ylim(0, 92)
    for ax in axes:
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(alpha=0.25, lw=0.5)
    fig.tight_layout()
    fig.savefig(f"{OUT}/fig2_scan.png")
    plt.close(fig)


def fig_location():
    rows = list(csv.reader(open("../out/location_grid_0_0.csv", encoding="utf-8-sig")))
    lons = [int(float(x)) for x in rows[0][1:]]
    lats, grid = [], []
    for r in rows[1:]:
        lats.append(int(float(r[0])))
        grid.append([int(float(x)) for x in r[1:]])
    fig, ax = plt.subplots(figsize=(8.6, 4.4), dpi=150)
    im = ax.imshow(grid, origin="lower", extent=[lons[0] - 2.5, lons[-1] + 2.5, lats[0] - 2.5, lats[-1] + 2.5],
                   cmap="magma", aspect="auto", vmin=0, vmax=max(max(r) for r in grid))
    cb = fig.colorbar(im, ax=ax, shrink=0.9)
    cb.set_label("97条中该地可见日食的条数")
    marks = [("长安", 34.30, 108.90, "o"), ("洛阳", 34.62, 112.45, "o"), ("罗马", 41.90, 12.50, "X")]
    for name, lat, lon, mk in marks:
        ax.plot(lon, lat, mk, ms=8 if mk == "o" else 10, mfc="none", mec="cyan" if name != "罗马" else "lime",
                mew=1.8)
        ax.annotate(name, (lon, lat), xytext=(6, 4), textcoords="offset points", color="white", fontsize=10)
    ax.set_xlabel("东经（度）")
    ax.set_ylabel("北纬（度）")
    ax.set_title("图3  地点指纹：97条已对扣日食在各地的可见条数（Δy=0, x=0）")
    fig.tight_layout()
    fig.savefig(f"{OUT}/fig3_location.png")
    plt.close(fig)


if __name__ == "__main__":
    print(fig_residuals())
    fig_scan()
    fig_location()
    print("charts done")
