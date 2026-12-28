# -*- coding: utf-8 -*-
"""把《汉书》《后汉书》日食记载解析为绝对日期（儒略日）。

规则：
  1. 年号纪年 → 天文纪年（年号元年表 + 在位年数）。
  2. 以【实际朔日】定该年该月的农历月区间：先以 (年, 月+1) 的近似位置找到所在朔望月，
     该月区间 = [朔日, 下一朔日)。
  3. 在该区间（外扩 ±2 天容差）内找与原文干支相符的日子；若不在区间内，退化为离月中最
     近的该干支日，并标记 inconsistent。
"""
import labdata as L
import cal
import ephem_tools as ET

CITIES = {
    "长安": (34.30, 108.90),   # 西汉都城
    "洛阳": (34.62, 112.45),   # 东汉都城
    "罗马": (41.90, 12.50),    # 假说地点
}
CAPITAL = {"汉书": "长安", "后汉书": "洛阳"}


def target_year(era, era_year):
    return L.ERA_START[era] + era_year - 1


# 各农历月所含"中气"的近似公历位置（月序 m → (相对年偏移, 公历月, 日)）
ZHONGQI = {1: (0, 2, 19), 2: (0, 3, 21), 3: (0, 4, 20), 4: (0, 5, 21), 5: (0, 6, 21), 6: (0, 7, 23),
           7: (0, 8, 23), 8: (0, 9, 23), 9: (0, 10, 23), 10: (0, 11, 22), 11: (0, 12, 22),
           12: (1, 1, 20)}


def approx_center(year, month):
    """该年该月所属朔望月的定位点：该月所含中气的大致日期。"""
    if month == 13:      # 閏月：无中气，取年中
        return cal.jdn_julian(year, 6, 20)
    dy, jm, jd = ZHONGQI[month]
    return cal.jdn_julian(year + dy, jm, jd)


def lunation_at(jd, lon):
    """返回包含 jd 的朔望月：(朔地方日, 下朔地方日, 朔JD, 下朔JD)。"""
    nm = ET.prev_new_moon(jd + 0.5)
    s = cal.local_day_jdn(nm, lon)
    if s > jd:                      # 该朔在 jd 之后 → 上一朔
        nm = ET.prev_new_moon(nm - 1.0)
        s = cal.local_day_jdn(nm, lon)
    nxt = ET.next_new_moon(nm + 1.0)
    e = cal.local_day_jdn(nxt, lon)
    return s, e, nm, nxt


# 中气 → 公历近似日（用于推算某朔望月属农历几月）
ZHONGQI_LIST = [(1, 2, 19), (2, 3, 21), (3, 4, 20), (4, 5, 21), (5, 6, 21), (6, 7, 23),
                (7, 8, 23), (8, 9, 23), (9, 10, 23), (10, 11, 22), (11, 12, 22), (12, 1, 20)]


def zhongqi_jdn(astro_year, zq):
    """第 zq 个中气（zq=1 雨水 … 12 大寒）在 astro_year 年（大寒在次年 1 月）的近似 JDN。"""
    if zq == 12:
        return cal.jdn_julian(astro_year + 1, 1, 20)
    m, d = ZHONGQI_LIST[zq - 1][1], ZHONGQI_LIST[zq - 1][2]
    return cal.jdn_julian(astro_year, m, d)


def lunar_month_label(s, e, astro_year):
    """由朔望月区间 [s, e) 反推农历月序（中气定月）；返回 (月序, 无中气则 None)。"""
    for zq in range(1, 13):
        for yy in (astro_year - 1, astro_year, astro_year + 1):
            j = zhongqi_jdn(yy, zq)
            if s <= j < e:
                return zq
    return None


def resolve_record(book, era, ey, month, gz, daytype, note, seq=0):
    gi = cal.gz_index(gz)
    y = target_year(era, ey)
    lon = CITIES[CAPITAL[book]][1]
    nominal = approx_center(y, month)          # 名义位置（用于在候选朔望月中消歧）
    # 枚举 y-1 .. y+1 三年内所有朔望月
    nm0 = ET.prev_new_moon(cal.jdn_julian(y - 1, 1, 1) - 40)
    luns = []
    cur = nm0
    while True:
        nxt = ET.next_new_moon(cur + 1.0)
        s = cal.local_day_jdn(cur, lon)
        e = cal.local_day_jdn(nxt, lon)
        if s > cal.jdn_julian(y + 2, 6, 1):
            break
        luns.append((s, e, cur, nxt))
        cur = nxt
    # 候选：满足干支 + 月相约束的日子
    cands = []
    for (s, e, s_jd, e_jd) in luns:
        if daytype == "朔":
            rng = range(s - 1, s + 2)
        elif daytype == "晦":
            rng = range(e - 2, e + 1)
        elif daytype == "先晦一日":
            rng = range(e - 3, e)
        elif daytype == "二日":
            rng = range(s + 1, s + 4)
        else:                                   # 只记"日"或缺失 → 整月
            rng = range(s, e)
        for j in rng:
            if cal.idx_of_jdn(j) == gi:
                cands.append((abs(s - nominal), j, s, e))
    if not cands:
        # 放宽：自身支日在三年窗口内取离名义日期最近者
        j = cal.jdn_from_idx_near(gi, nominal)
        s, e, _, _ = lunation_at(j, lon)
        if j >= e:                       # 落在朔日 → 归入下一月
            s, e, _, _ = lunation_at(j + 1, lon)
        cands = [(abs(s - nominal), j, s, e)]
        relaxed = True
    else:
        relaxed = False
    cands.sort(key=lambda t: t[0])
    _, jdn, s, e = cands[0]
    lax = sum(1 for c in cands if c[0] <= cands[0][0] + 35)   # 邻近候补数（诊断用）
    dom = jdn - s + 1
    to_next = e - jdn
    label = lunar_month_label(s, e, y)
    return {
        "book": book, "seq": seq, "era": era, "era_year": ey, "month": month,
        "ganzhi": gz, "gz_idx": gi, "daytype": daytype, "note": note,
        "jdn": jdn, "astroyear": y, "julian": cal.julian_str(jdn),
        "dom": dom, "to_next_nm": to_next, "month_label": label,
        "month_ok": (not relaxed) and (label == month or month == 13),
        "relaxed": relaxed, "n_cand": lax,
    }


def resolve_all():
    out = []
    for book, rows in (("汉书", L.HANSHU), ("后汉书", L.HOUSHANSHU)):
        for seq, (era, ey, month, gz, daytype, note) in enumerate(rows, 1):
            if cal.gz_index(gz) is None:
                raise ValueError(f"非法干支 {gz} @ {book}{seq}")
            out.append(resolve_record(book, era, ey, month, gz, daytype, note, seq))
    return out


def phase_consistent(r):
    dt = r["daytype"]
    if dt == "朔":
        return r["dom"] == 1
    if dt == "晦":
        return r["to_next_nm"] == 1
    if dt == "先晦一日":
        return r["to_next_nm"] == 2
    if dt == "二日":
        return r["dom"] == 2
    return True


if __name__ == "__main__":
    recs = resolve_all()
    bad_m = [r for r in recs if not r["month_ok"]]
    print(f"总 {len(recs)} 条；干支日不在所记月份内(即便放宽±2天) {len(bad_m)} 条")
    for r in bad_m:
        print("  ", r["book"], r["seq"], r["era"], r["era_year"], r["month"], r["ganzhi"], r["daytype"], r["julian"])
    bad_p = [r for r in recs if not phase_consistent(r)]
    print(f"月相标注与天文朔日不符 {len(bad_p)} 条")
    for r in bad_p:
        print(f"   {r['book']}{r['seq']:>3d} {r['era']}{r['era_year']}年{r['month']}月 {r['ganzhi']}{r['daytype']} {r['julian'][:12]} 日序={r['dom']} 距下朔={r['to_next_nm']}")
