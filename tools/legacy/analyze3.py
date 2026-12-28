# -*- coding: utf-8 -*-
"""第三步分析：地理位置作为变量。

A. 在正确年代 (Δy=0, x=0) 下，对 97 条能对扣上全球日食的记载，计算“日食在该地可见”的
   条数随经纬度的分布 → 位置指纹。
B. 对若干高分候选 (Δy, x)，允许地点自由选取（全球网格），看最高能到多少分。
"""
import csv
import math
import time
import ephem
import cal
import resolve

STEP_DEG = 5
LATS = list(range(-60, 76, STEP_DEG))
LONS = list(range(-180, 180, STEP_DEG))


def load_catalog():
    rows = []
    with open("../out/catalog_solar.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            rows.append(r)
    by_day = {int(r["jdn_local_cn"]): r for r in rows}
    return rows, by_day


def grid_visible_score(eclipse_jds, lats=LATS, lons=LONS, samples=(-3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0)):
    """对每个格点统计：在多少个日食事件中，该地能看到偏食（日月角距<半径和 且 太阳在地平线上）。"""
    nlat, nlon = len(lats), len(lons)
    score = [[0] * nlon for _ in range(nlat)]
    for la in range(nlat):
        lat = lats[la]
        obs = ephem.Observer()
        obs.lat = math.radians(lat)
        obs.pressure = 0
        obs.elevation = 0
        for lo in range(nlon):
            lon = lons[lo]
            obs.lon = math.radians(lon)
            c = 0
            for jd_nm in eclipse_jds:
                vis = 0
                for h in samples:
                    obs.date = ephem.Date(jd_nm + h / 24.0 - 2415020.0)
                    s = ephem.Sun(obs)
                    if s.alt < -0.01:
                        continue
                    m = ephem.Moon(obs)
                    if ephem.separation(s, m) < s.radius + m.radius:
                        vis = 1
                        break
                c += vis
            score[la][lo] = c
    return score


def main():
    t0 = time.time()
    rows, by_day = load_catalog()
    recs = resolve.resolve_all()
    # (0,0) 下能对扣上的记载
    matched = []
    for r in recs:
        rw = by_day.get(r["jdn"])
        if rw:
            matched.append((r, rw))
    print("matched records at (0,0):", len(matched))
    jds = [float(rw["jd_nm"]) for _, rw in matched]

    # ---- A. 位置指纹（正确年代）----
    score = grid_visible_score(jds)
    with open("../out/location_grid_0_0.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["lat"] + LONS)
        for la, lat in enumerate(LATS):
            w.writerow([lat] + score[la])
    best = max(((score[la][lo], LATS[la], LONS[lo]) for la in range(len(LATS)) for lo in range(len(LONS))))
    print("A. best grid cell:", best, " (out of", len(matched), "matched records)")
    # 指定城市得分
    def city_score(lat, lon, half=0.0):
        obs = ephem.Observer(); obs.lat = math.radians(lat); obs.lon = math.radians(lon); obs.pressure = 0
        c = 0
        for jd_nm in jds:
            for h in (-3, -2, -1, 0, 1, 2, 3):
                obs.date = ephem.Date(jd_nm + h / 24.0 - 2415020.0)
                s = ephem.Sun(obs)
                if s.alt < -0.01:
                    continue
                m = ephem.Moon(obs)
                if ephem.separation(s, m) < s.radius + m.radius:
                    c += 1
                    break
        return c
    for name, (lat, lon) in resolve.CITIES.items():
        print(f"   {name} ({lat},{lon}) -> {city_score(lat, lon)} / {len(matched)}")
    print("   elapsed %.1f s" % (time.time() - t0))

    # ---- B. 候选 (dy,x) 的最佳地点 ----
    scan = list(csv.DictReader(open("../out/fit_scan_solar.csv", encoding="utf-8-sig")))
    def key_global(d): return -int(d["global"])
    cands = {}
    for d in sorted(scan, key=key_global)[:8]:
        cands[(int(d["dy"]), int(d["x"]))] = ("global_top", d)
    for d in sorted(scan, key=lambda d: -int(d["cn_local"]))[:8]:
        cands[(int(d["dy"]), int(d["x"]))] = ("cn_top", d)
    cands[(0, 0)] = ("truth", [d for d in scan if d["dy"] == "0" and d["x"] == "0"][0])
    out = []
    for (dy, x), (tag, d) in sorted(cands.items(), key=lambda kv: -int(kv[1][1]["global"])):
        shift = round(365.2425 * dy) + x
        ej = []
        for r in recs:
            rw = by_day.get(r["jdn"] + shift)
            if rw:
                ej.append(float(rw["jd_nm"]))
        sc = grid_visible_score(ej, samples=(-3.0, -1.5, 0.0, 1.5, 3.0))
        b = max(((sc[la][lo], LATS[la], LONS[lo]) for la in range(len(LATS)) for lo in range(len(LONS))))
        out.append({"dy": dy, "x": x, "tag": tag, "global": int(d["global"]), "cn_local": int(d["cn_local"]),
                    "n_ecl": len(ej), "best_loc": b[0], "best_lat": b[1], "best_lon": b[2]})
        print(f"B. dy={dy:5d} x={x:3d} [{tag:10s}] global={d['global']:>3s} cn={d['cn_local']:>3s} "
              f"n_ecl={len(ej):3d}  best_location_score={b[0]:3d} @ ({b[1]},{b[2]})  t={time.time()-t0:.0f}s", flush=True)
    with open("../out/location_best_by_candidate.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader(); w.writerows(out)
    print("done %.1f s" % (time.time() - t0))


if __name__ == "__main__":
    main()
