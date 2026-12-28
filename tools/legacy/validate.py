# -*- coding: utf-8 -*-
"""引擎校验：用几个有定论的日食检验 PyEphem/libastro 的朔望与地方可见性判断。"""
import math
import ephem
import cal
import ephem_tools as ET


def greg(jd):
    jdn = int(math.floor(jd + 0.5))
    y, m, d = cal.gregorian_from_jdn(jdn)
    frac = jd + 0.5 - jdn
    return f"{y:04d}-{m:02d}-{d:02d} {frac*24:05.2f}h"


def check_modern():
    out = []
    # 1) 2009-07-22 全食（长江流域）：朔 02:35 UT，洛阳可见大食分偏食，罗马不可见
    jd = cal.jdn_gregorian(2009, 7, 21) + 0.0
    nm = ET.prev_new_moon(jd + 1.0)
    out.append(("2009-07-22 全食 朔(UT)", greg(nm), "实际 02:34:59 UT"))
    for name, (lat, lon) in (("洛阳", (34.62, 112.45)), ("罗马", (41.9, 12.5))):
        b = ET.local_solar_best(nm, lat, lon, 4.0, 10.0)
        out.append((f"    {name}", f"deficit={b['deficit']:.0f}\" alt={b['alt']:.1f}° visible={b['visible']}", ""))
    # 2) 2024-04-08 全食（北美）：达拉斯全食，洛阳不可见
    nm = ET.prev_new_moon(cal.jdn_gregorian(2024, 4, 8) + 0.7)
    out.append(("2024-04-08 全食 朔(UT)", greg(nm), "实际 18:20:37 UT"))
    for name, (lat, lon) in (("达拉斯", (32.78, -96.8)), ("洛阳", (34.62, 112.45))):
        b = ET.local_solar_best(nm, lat, lon, 4.0, 10.0)
        out.append((f"    {name}", f"deficit={b['deficit']:.0f}\" alt={b['alt']:.1f}° visible={b['visible']}", ""))
    # 3) 763 BC 6月15日 亚述日食（Bur Sagale）——古代定年基石
    j = cal.jdn_julian(-762, 6, 15)
    nm = ET.prev_new_moon(j + 0.5)
    sep, rs, rm = ET.geo_solar(nm)
    out.append(("前763-06-15 亚述日食", cal.julian_str(nm) + f" sep={sep:.3f}°",
                f"与记载日相差 {nm - j:+.2f} 天"))
    # 4) 前585-05-28 泰勒斯日食
    j = cal.jdn_julian(-584, 5, 28)
    nm = ET.prev_new_moon(j + 0.5)
    sep, rs, rm = ET.geo_solar(nm)
    out.append(("前585-05-28 泰勒斯日食", cal.julian_str(nm) + f" sep={sep:.3f}°",
                f"与候选日相差 {nm - j:+.2f} 天"))
    return out


if __name__ == "__main__":
    for a, b, c in check_modern():
        print(f"{a:28s} {b:44s} {c}")
