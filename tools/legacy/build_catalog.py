# -*- coding: utf-8 -*-
"""构建日食目录（公元前 1000 年 – 公元 1000 年）：全球日食 + 指定地点可见性。"""
import csv
import math
import time
import cal
import ephem_tools as ET

JD_START = cal.jdn_julian(-1000, 1, 1) - 20
JD_END = cal.jdn_julian(1000, 1, 1) + 20

SITES = {
    "长安": {"lat": 34.30, "lon": 108.90},
    "洛阳": {"lat": 34.62, "lon": 112.45},
    "罗马": {"lat": 41.90, "lon": 12.50},
}


def main():
    t0 = time.time()
    nms = ET.new_moons_between(JD_START, JD_END)
    print("new moons:", len(nms))
    rows = []
    for k, nm in enumerate(nms):
        sep, rs, rm = ET.geo_solar(nm)
        if sep >= math.degrees(rs + rm) + 0.98:
            continue
        rec = {
            "jd_nm": nm,
            "jdn_local_cn": cal.local_day_jdn(nm, 112.45),
            "geo_sep_deg": sep,
            "geo_rsum_deg": math.degrees(rs + rm),
        }
        rec["julian"] = cal.julian_str(nm) if False else cal.julian_str(rec["jdn_local_cn"] + 0.0)
        for name, st in SITES.items():
            best = ET.local_solar_best(nm, st["lat"], st["lon"], half_window_h=4.0, step_min=10.0)
            rec[f"{name}_vis"] = int(best["visible"])
            rec[f"{name}_def"] = round(best["deficit"], 1)
            rec[f"{name}_t"] = best["t_best"]
            rec[f"{name}_alt"] = round(best["alt"], 1)
            rec[f"{name}_day"] = best["jdn_local"]
        rows.append(rec)
        if k % 4000 == 0:
            print(f"  {k}/{len(nms)} t={time.time()-t0:.1f}s ecl={len(rows)}")
    print("global eclipses:", len(rows), "elapsed %.1fs" % (time.time() - t0))
    path = "../out/catalog_solar.csv"
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print("saved", path)
    for name in SITES:
        print(name, "visible count:", sum(r[f"{name}_vis"] for r in rows))
    print("global (anywhere) count:", len(rows))


if __name__ == "__main__":
    main()
