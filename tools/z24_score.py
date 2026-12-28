# -*- coding: utf-8 -*-
"""二十四史天象记录：天文核验 → 匹配指标 → 去重与互证 → 大表数据。

流程（与“年代指纹”同源）：
  1. 每条记录由年号状态机给出“原文自述年份”Y（年号纪年 + 年数）；
  2. 日食/月食：对候选年份 y（自 Y 起，|y−Y| 由小到大）用天文引擎求该年该月的朔望月，
     检验“干支 + 朔/晦”能否落在该朔望月上，再到食目录中查是否有食、都城是否可见；
     其余天象：按干支/月/年与天象条件（如荧惑守心、五星聚、流星、彗星）给出
     完美匹配（是/否）与偏差天数（候选日与推算天象日的差），无星历可比者留空；
  3. 月相：原文月相（朔/晦/弦/望…）与天文推算月相对照，给出 月相匹配（是/否）与月相偏差；
  4. 去重与互证（dedupe_records）：同一事件多书并见时，按“可靠性（状态）→ 成书先后 →
     体裁（本纪/表/世家/志）→ 卷次 → 位置”选主记录，其余并入互证字段
     （corr = 另见书数，corr_books = 另见书名）。

输出：data/output/records_scored.json / .csv / .js
"""
import os, sys, csv, json, collections, math, bisect, re
import ephem
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cal, ephem_tools as ET, z24, emperors, ephem_ext

RAW = os.path.join(z24.OUT, 'records_raw.json')
CAT = os.path.join(z24.DATA, 'catalog_solar.csv')
CAT_LUNAR = os.path.join(z24.DATA, 'catalog_lunar.csv')
OUTJ = os.path.join(z24.OUT, 'records_scored.json')
OUTC = os.path.join(z24.OUT, 'records_scored.csv')

DRIFT_MAX = 60
CODE_LON = {v: z24.CITIES[k][1] for k, v in z24.CITY_CODE.items()}
CATALOG = []
BYDAY = collections.defaultdict(list)
CAT_L = []
BYDAY_L = collections.defaultdict(list)
EPHEM_TYPES = ('日食', '月食')
# 非食类中可做星历复核的类型（五星/月犯星/五星聚/星见）；其余无可用星历
EXT_TYPES = ('五星', '月犯星', '五星聚', '星见')

# 北方边境都城（仅此三城可见时判为「边境报告」）
BORDER_CITIES = {'大同', '上京', '会宁'}
# 标志性外国城市：保留在目录与 vis_cities 中，供未来时空偏置分析；不参与地点 place 判定
FOREIGN_CITIES = {'罗马', '马德里', '华盛顿', '贝尔格莱德'}


def place_of(row, cap):
    """由食目录行在各城的可见性判定地点类别，返回 (place, vis_cities 列表)。

    都城可见：都城可见（不论他城）；边境报告：都城不可见、可见城全部为边境城；
    多地可见：都城不可见、≥2 他城可见；某城报告：都城不可见、仅 1 他城可见；
    都城不可见：无城可见。注：目录 vis 为“任何遮掩”（deficit>0），故多城同见常见。
    """
    vis = [cn for cn, code in z24.CITY_CODE.items() if row[code].get('vis')]
    # place 按中国城市判定；外国标志城市保留在 vis_cities 供未来时空偏置分析
    cn_vis = [c for c in vis if c not in FOREIGN_CITIES]
    if cap in cn_vis:
        return '都城可见', vis
    if cn_vis and all(c in BORDER_CITIES for c in cn_vis):
        return '边境报告', vis
    if len(cn_vis) >= 2:
        return '多地可见', vis
    if cn_vis:
        return '某城报告', vis
    return '都城不可见', vis


def load_catalog():
    if CATALOG:
        return
    CATALOG.clear()
    BYDAY.clear()
    with open(CAT, encoding='utf-8-sig') as f:
        for i, row in enumerate(csv.DictReader(f)):
            r = {'idx': i, 'jd_nm': float(row['jd_nm']), 'julian': row['julian'],
                 'geo_sep': float(row['geo_sep_deg'])}
            for cname, code in z24.CITY_CODE.items():
                alt = row[code + '_alt']
                r[code] = dict(vis=int(row[code + '_vis']), df=float(row[code + '_def']),
                               alt=(float(alt) if alt not in ('', 'None') else None),
                               day=int(row[code + '_day']))
            CATALOG.append(r)
    for r in CATALOG:
        for cname, code in z24.CITY_CODE.items():
            BYDAY[(code, r[code]['day'])].append(r['idx'])


def load_lunar():
    if CAT_L:
        return
    CAT_L.clear()
    BYDAY_L.clear()
    with open(CAT_LUNAR, encoding='utf-8-sig') as f:
        for i, row in enumerate(csv.DictReader(f)):
            r = {'idx': i, 'jd_nm': float(row['jd_opp']), 'julian': row['julian'],
                 'umbral': int(row['umbral']), 'umag': float(row['umag']), 'pmag': float(row['pmag']),
                 'geo_sep': float(row['geo_sep_deg'])}
            for cname, code in z24.CITY_CODE.items():
                r[code] = dict(vis=int(row[code + '_vis']), df=0.0,
                               alt=float(row[code + '_alt']), day=int(row[code + '_day']))
            CAT_L.append(r)
    for r in CAT_L:
        for cname, code in z24.CITY_CODE.items():
            BYDAY_L[(code, r[code]['day'])].append(r['idx'])


# ------------------------------------------------------------------ 朔望月
LUN_CACHE = {}


def luns_for(y, code, lon):
    key = (y, code)
    res = LUN_CACHE.get(key)
    if res is not None:
        return res
    t0 = cal.jdn_julian(y, 1, 1) - 45
    t1 = cal.jdn_julian(y + 1, 3, 1)
    nm = ET.prev_new_moon(t0 + 0.5)
    luns = []
    cur = nm
    while True:
        nxt = ET.next_new_moon(cur + 1.0)
        s = cal.local_day_jdn(cur, lon)
        e = cal.local_day_jdn(nxt, lon)
        if s > t1:
            break
        luns.append((s, e, cur, nxt))
        cur = nxt
    LUN_CACHE[key] = luns
    return luns


def nominal_jdn(y, month, leap):
    if leap or not month:
        return cal.jdn_julian(y, 6, 20)
    if month == 12:
        return cal.jdn_julian(y + 1, 1, 20)
    return cal.jdn_julian(y, month + 1, 20)


def phase_range(phase, s, e):
    """候选日范围。汉代“晦”常落在天文朔日 e 上，故晦的范围含 e（与 han_lab 口径一致）。"""
    if phase == '朔':
        return range(s - 1, s + 2)
    if phase == '晦':
        return range(e - 2, e + 1)
    if phase == '先晦一日':
        return range(e - 3, e)
    if phase == '先晦二日':
        return range(e - 4, e - 1)
    if phase == '二日':
        return range(s + 1, s + 4)
    if phase == '三日':
        return range(s + 2, s + 5)
    return range(s, e)


# 中气 → 公历近似日（用于由朔望月区间反推农历月序）
_ZHONGQI = [(1, 2, 19), (2, 3, 21), (3, 4, 20), (4, 5, 21), (5, 6, 21), (6, 7, 23),
            (7, 8, 23), (8, 9, 23), (9, 10, 23), (10, 11, 22), (11, 12, 22), (12, 1, 20)]


def month_label(s, e, astro_year):
    """由朔望月区间 [s, e) 反推农历月序（中气定月）；无中气（闰月）返回 None。"""
    try:
        for zq in range(1, 13):
            for yy in (astro_year - 1, astro_year, astro_year + 1):
                m, d = _ZHONGQI[zq - 1][1], _ZHONGQI[zq - 1][2]
                j = cal.jdn_julian(yy + 1 if zq == 12 else yy, m, d)
                if s <= j < e:
                    return zq
    except Exception:
        return None
    return None


# ------------------------------------------------------------------ 历日见证与日食匹配
def year_witnesses(rec, code, lon, y):
    """年份 y 中与 (月, 干支, 朔/晦) 自洽的候选日：[(jdn, s, e), …]"""
    leap = bool(rec.get('leap'))
    month = rec.get('month')
    gi = rec['gz']
    phase = rec['phase'] if rec['phase'] not in (None, 'none') else 'none'
    out = []
    luns = luns_for(y, code, lon)
    if leap:
        # 闰月 = 无中气之月（中气近似日定月，与 han_lab 口径一致）；若近似法未给出无中气月则退回全年窗口
        luns = [l for l in luns if cal.jdn_julian(y, 1, 15) <= l[0] <= cal.jdn_julian(y + 1, 2, 15)]
        nz = [l for l in luns if month_label(l[0], l[1], y) is None]
        if nz:
            luns = nz
    for (s, e, sjd, ejd) in luns:
        if not leap:
            nom = nominal_jdn(y, month, False)
            if not (nom - 45 <= s <= nom + 45):
                continue
        for j in phase_range(phase, s, e):
            if cal.idx_of_jdn(j) == gi:
                out.append((j, s, e))
    return out


def eclipse_at(code, j):
    """在目录中找与地方日 j 对应的日食。

    同时考虑两种“地方日”口径：朔时(合朔时刻)的地方日 与 地方食甚时刻的地方日，
    两者相差一天时仍视为同日。
    """
    lon = CODE_LON[code]
    cand = []
    for d in (0, -1, 1):
        for idx in BYDAY.get((code, j + d), []):
            cand.append((d, CATALOG[idx]))
    if not cand:
        return None
    # 取所有候选中日期口径最贴近者，其次可见、亏分大
    def sc(t):
        d, row = t
        dc = cal.local_day_jdn(row['jd_nm'], lon)
        c = row[code]
        off = 0 if (c['day'] == j or dc == j) else abs(d if abs(d) == 1 else 2)
        return (abs(off) if off else 0, 0 if c['vis'] else 1, -c['df'])
    cand.sort(key=sc)
    d, row = cand[0]
    c = row[code]
    dc = cal.local_day_jdn(row['jd_nm'], lon)
    same_day = (c['day'] == j or dc == j)
    if same_day and c['vis']:
        st, astro = 'local', 70
    elif same_day:
        st, astro = 'same_day_invisible', 40
    elif c['vis']:
        st, astro = 'adjacent_visible', 36
    else:
        st, astro = 'adjacent', 20
    return dict(day_delta=(0 if same_day else (c['day'] - j)), row=row, status=st, astro=astro)


def eclipse_lunar_at(code, j):
    """在月食目录中找与地方日 j 对应的月食（望时月食）。半影食难以目验，天文分降档。"""
    cand = []
    for d in (0, -1, 1):
        for idx in BYDAY_L.get((code, j + d), []):
            cand.append((d, CAT_L[idx]))
    if not cand:
        return None

    def sc(t):
        d, row = t
        c = row[code]
        off = 0 if c['day'] == j else abs(d)
        return (off, 0 if c['vis'] else 1, 0 if row['umbral'] else 1, -row['umag'])
    cand.sort(key=sc)
    d, row = cand[0]
    c = row[code]
    same_day = (c['day'] == j)
    if not same_day and c['day'] == j + 1:
        # 月食发生于后半夜（地方时 0–9 时）时，史书常把这一“夜”系于前一日，按同一夜同日处理
        lon = CODE_LON.get(code, 110.0)
        frac = (row['jd_nm'] + lon / 360.0 + 0.5) % 1.0
        if frac * 24.0 < 9.0:
            same_day = True
    if same_day and c['vis']:
        st, astro = 'local', 70
    elif same_day:
        st, astro = 'same_day_invisible', 40
    elif c['vis']:
        st, astro = 'adjacent_visible', 36
    else:
        st, astro = 'adjacent', 20
    if not row['umbral']:
        astro = max(12, astro - 18)      # 半影食：难以目验
    return dict(day_delta=(0 if same_day else (c['day'] - j)), row=row, status=st, astro=astro)


def lunar_witnesses(rec, code, lon, y):
    """年份 y 中与 (月, 干支日) 自洽、且落在望（满月）前后的候选日：[(jdn, s, e), …]"""
    gi = rec.get('gz')
    if gi is None:
        return []
    month = rec.get('month')
    leap = bool(rec.get('leap'))
    use_month = bool(month) and not leap
    nom = nominal_jdn(y, month, False) if use_month else None
    out = []
    for (s, e, sjd, ejd) in luns_for(y, code, lon):
        if use_month and not (nom - 45 <= s <= nom + 45):
            continue
        f = cal.local_day_jdn(ET.next_full_moon(sjd + 1.0), lon)
        for j in range(f - 2, f + 3):
            if cal.idx_of_jdn(j) == gi:
                out.append((j, s, e))
    return out


_DAY_CACHE = {}


def eclipse_days(code, t):
    """该都城目录中全部食日（排序）：日食/月食分开缓存。"""
    key = (code, t)
    if key not in _DAY_CACHE:
        by = BYDAY_L if t == '月食' else BYDAY
        ds = sorted({day for (c, day) in by if c == code})
        _DAY_CACHE[key] = ds
    return _DAY_CACHE[key]


def nearest_eclipse_gap(rec, code, lon, t):
    """无匹配（no_match）记录：先由干支+月相/月定出候选日 j（自述年 ±2 年），
    再在同类型目录中找离 j 最近的一次日食/月食。
    返回 dict(gap=食日−j, j, s, e) 或 None（连候选日都定不出）。"""
    days = eclipse_days(code, t)
    Y = rec.get('year')
    if not days or Y is None:
        return None
    wfn = lunar_witnesses if t == '月食' else year_witnesses
    best = None
    seen = set()
    for dlt in (0, 1, -1, 2, -2):
        for w in wfn(rec, code, lon, Y + dlt):
            j, s, e = w
            if j in seen:
                continue
            seen.add(j)
            k = bisect.bisect_left(days, j)
            for kk in (k - 1, k):
                if 0 <= kk < len(days):
                    gap = days[kk] - j
                    cand = (abs(gap), abs(dlt), gap, j, s, e)
                    if best is None or cand[:2] < best[:2]:
                        best = cand
    if best is None:
        return None
    return dict(gap=best[2], j=best[3], s=best[4], e=best[5])


def locate_generic(rec, code, lon, wfn, mfn):
    """自述年份 Y 出发寻找最佳天象匹配（通用：日食/月食各传自己的 witness/match 函数）。"""
    Y = rec['year']
    if Y is None:
        return None
    near = []
    for dlt in (0, 1, -1, 2, -2):
        for w in wfn(rec, code, lon, Y + dlt):
            m = mfn(code, w[0])
            if m:
                near.append((dlt, w, m))
    if near:
        near.sort(key=lambda t: (-t[2]['astro'], abs(t[2]['day_delta']), abs(t[0]), -t[2]['row'][code]['df']))
        dlt, w, m = near[0]
        return dict(year=Y + dlt, witness=w, match=m, drift=dlt)
    for ad in range(3, 11):
        hit = []
        for dlt in (ad, -ad):
            for w in wfn(rec, code, lon, Y + dlt):
                m = mfn(code, w[0])
                if m and m['day_delta'] == 0 and m['status'] in ('local', 'same_day_invisible'):
                    hit.append((dlt, w, m))
        if hit:
            hit.sort(key=lambda t: (-t[2]['astro'], -t[2]['row'][code]['df']))
            dlt, w, m = hit[0]
            return dict(year=Y + dlt, witness=w, match=m, drift=dlt, repaired=True)
    return None


def locate(rec, code, lon):
    """日食定年（第一轮 |Δ|≤2 年；第二轮 |Δ|∈[3,10] 年强匹配视为天象反推校正）。"""
    return locate_generic(rec, code, lon, year_witnesses, eclipse_at)


def calendar_locate(rec, code, lon):
    """非星历类天象（彗星/客星/流星/五星）：若记有月份+干支日，用历日指纹定到具体日期。"""
    Y = rec.get('year')
    if Y is None:
        return None
    gi = rec.get('gz')
    month = rec.get('month')
    if gi is None or not month or rec.get('leap'):
        return dict(year=Y, witness=None, drift=None)
    for dlt in (0, 1, -1, 2, -2):
        ws = year_witnesses(rec, code, lon, Y + dlt)
        if ws:
            ws.sort(key=lambda w: (0 if month_label(w[1], w[2], Y + dlt) == month else 1, abs(dlt)))
            j, s, e = ws[0]
            return dict(year=Y + dlt, witness=(j, s, e), drift=dlt)
    return dict(year=Y, witness=None, drift=None)


# ------------------------------------------------------------------ 判定（不再计算置信度分数）
def evaluate_ecl(rec, code, loc):
    """日食/月食：由定位结果判定状态与历日自洽指标。返回 (status, extra)。"""
    if loc is None:
        return ('undated' if rec.get('year') is None else 'no_match'), {}
    j, s, e = loc['witness']
    m = loc['match']
    drift = loc['drift']
    dom = j - s + 1
    to_next = e - j
    phase = rec['phase'] if rec['phase'] not in (None, 'none') else None
    phase_ok = True
    if phase == '朔':
        phase_ok = (dom == 1)
    elif phase == '晦':
        phase_ok = (dom >= 29 or to_next <= 1)
    elif phase == '先晦一日':
        phase_ok = (to_next in (1, 2, 3))
    elif phase == '先晦二日':
        phase_ok = (to_next in (2, 3, 4))
    elif phase == '二日':
        phase_ok = (dom in (2, 3))
    elif phase == '三日':
        phase_ok = (dom in (3, 4))
    label = None if rec.get('leap') else month_label(s, e, loc['year'])
    month_ok = None
    if not rec.get('leap') and rec.get('month'):
        month_ok = (label == rec['month'])
    extra = dict(jdn=j, dom=dom, to_next=to_next, phase_ok=phase_ok, month_ok=month_ok,
                 month_label=label, astro_year=loc['year'], drift=drift)
    st = 'repaired' if loc.get('repaired') else m['status']
    return st, extra


def evaluate_calendar(rec, loc):
    """非星历类天象（彗星/客星/流星/五星）：判定状态与历日自洽指标。返回 (status, extra)。"""
    if loc is None:
        return ('undated' if rec.get('year') is None else 'no_ephem'), {}
    j, s, e = loc['witness']
    drift = loc.get('drift') or 0
    dom = j - s + 1
    to_next = e - j
    phase = rec['phase'] if rec.get('phase') not in (None, 'none') else None
    phase_ok = True
    if phase == '朔':
        phase_ok = (dom == 1)
    elif phase == '晦':
        phase_ok = (dom >= 29 or to_next <= 1)
    label = None if rec.get('leap') else month_label(s, e, loc['year'])
    month_ok = None
    if not rec.get('leap') and rec.get('month'):
        month_ok = (label == rec['month'])
    extra = dict(jdn=j, dom=dom, to_next=to_next, phase_ok=phase_ok, month_ok=month_ok,
                 month_label=label, astro_year=loc['year'], drift=drift)
    return 'dated', extra


def nearest_full_moon_day(j, lon):
    f1 = ET.prev_full_moon(j + 0.5)
    f2 = ET.next_full_moon(j + 0.5)
    d1 = cal.local_day_jdn(f1, lon)
    d2 = cal.local_day_jdn(f2, lon)
    return d1 if abs(d1 - j) <= abs(d2 - j) else d2


def phase_dev_of(r, code):
    """月相偏差（天）：记载日期 − 记载月相所对应的推算日。
    朔→推算朔日(s)；晦→朔前一日(e−1)；先晦一日→e−2；先晦二日→e−3；二日→s+1；三日→s+2；望→推算望日（满月地方日）。
    0 = 完全吻合，负数 = 记载早于推算，正数 = 晚于推算。"""
    ph = r.get('phase_text')
    j = r.get('jdn')
    if j is None or not ph:
        return None
    dom, tn = r.get('dom'), r.get('to_next')
    if ph == '朔':
        return dom - 1 if dom is not None else None
    if ph == '晦':
        return 1 - tn if tn is not None else None
    if ph == '先晦一日':
        return 2 - tn if tn is not None else None
    if ph == '先晦二日':
        return 3 - tn if tn is not None else None
    if ph == '二日':
        return dom - 2 if dom is not None else None
    if ph == '三日':
        return dom - 3 if dom is not None else None
    if ph == '望':
        lon = CODE_LON.get(code)
        if lon is None:
            return None
        return j - nearest_full_moon_day(j, lon)
    return None


STATUS_CN = {
    'local': '都城可见', 'same_day_invisible': '同日有食·都城不可见', 'adjacent_visible': '邻日有食·可见',
    'adjacent': '邻日有食', 'repaired': '天象反推校正', 'no_match': '无对应天象', 'undated': '无法定年',
    'dated': '历日可定·无星历比对', 'no_ephem': '无星历可比·仅纪年', 'ancient': '上古·待推算',
}


def cn_num(n):
    """1 -> 元, 2 -> 二, …, 12 -> 十二, 21 -> 二十一（年号纪年用）"""
    if n is None:
        return ''
    if n == 1:
        return '元'
    d = '零一二三四五六七八九'
    if n < 10:
        return d[n]
    if n == 10:
        return '十'
    if n < 20:
        return '十' + d[n % 10]
    t = n // 10
    if n % 10 == 0:
        return d[t] + '十'
    return d[t] + '十' + d[n % 10]


GZ_NAMES = [z24.norm(x) for x in cal.GZ]


def ganzhi_year(y):
    return GZ_NAMES[(int(y) - 4) % 60]


def sun_lon(jdn):
    d = ET.ephem_date(float(jdn))
    s = ephem.Sun(d)
    return math.degrees(float(ephem.Ecliptic(s, epoch=d).lon)) % 360.0


def ganzhi_month(jdn):
    """按节气太阳黄经定月支（立春起寅月），五虎遁定月干。"""
    lam = sun_lon(jdn)
    off = int(((lam - 315.0) % 360.0) // 30.0)      # 0=寅 … 11=丑
    y, m, d = cal.julian_from_jdn(jdn)
    gy = y - 1 if off == 11 else y                  # 丑月立春前仍属上一年干支
    year_stem = ((gy - 4) % 60) % 10
    start_stem = (2 + 2 * (year_stem % 5)) % 10     # 甲己之年丙作首
    mstem = (start_stem + off) % 10
    mbranch = (2 + off) % 12
    return cal.STEMS[mstem] + cal.BRANCHES[mbranch]


def calc_phase(dom, to_next):
    if dom is None:
        return None
    if dom == 1:
        return '朔'
    if to_next is not None and to_next <= 0:
        return '晦'
    if dom in (7, 8):
        return '上弦'
    if dom in (15, 16):
        return '望'
    if dom in (22, 23):
        return '下弦'
    return '其他'


# ---------------------------------------------------------------- 同一天象跨史书去重 / 互证
# 同一事件会被多部史书追述（如《春秋》日食见于《汉书·五行志》《元史·历志》《宋史·律历志》《隋书·律历志》；
# 唐、五代、南北朝事迹亦常见于旧/新唐书、南/北史、宋书/晋书等）。只保留“最早 / 最可靠”的一条为主记录：
# 先按匹配状态（都城可见 > … > 天象反推校正 > 无对应天象），再按成书先后（史记→…→明史），同书取本纪先于志表；
# 其余各书的书名并入最末「互证」字段。判定同一事件：日食/月食按定位日 jdn（无 jdn 时按年+月+干支）；
# 其余按 类型+朝代+年+月+干支 分组，再用现象词的目标（行星/星宿/方位/类别）做相容性校验，避免把同月同日
# 的不同天象误并（如“月掩毕”与“月入壁中”、“荧惑守羽林”与“荧惑犯填星”）。
BOOK_RANK = {b['key']: i for i, b in enumerate(z24.BOOKS)}
KIND_RANK = {'本纪': 0, '表': 1, '世家': 2, '志': 3, '载记': 4}
STATUS_PRIO = {'local': 0, 'same_day_invisible': 1, 'adjacent_visible': 2, 'adjacent': 3,
               'repaired': 4, 'dated': 0, 'no_ephem': 1, 'ancient': 0, 'undated': 2, 'no_match': 5,
               'ephem': 0, 'ephem_no': 1}
_TOK_PLANETS = [('太白', ('太白',)), ('熒惑', ('熒惑', '荧惑')), ('歲星', ('歲星', '歳星', '岁星')),
                ('填星', ('填星', '鎮星', '镇星')), ('辰星', ('辰星',))]
_TOK_DIR = re.compile('東北|東南|西北|西南|東方|西方|南方|北方|東|西|南|北')
_TOK_STAR = re.compile(r'(?:角|亢|氐|房|心|尾|箕|斗|牛|女|虛|虚|危|室|壁|奎|婁|娄|胃|昴|畢|毕|觜|參|参|井|鬼|柳|星|張|张|翼|軫|轸'
                       r'|大角|南斗|牽牛|牵牛|織女|织女|天市|太微|紫微|軒轅|轩辕|建星|天弁|河鼓|左旗|右旗|天田|離宮|离宫|羽林|壘壁|垒壁|天街|天關|天关'
                       r'|五車|五车|文昌|北斗|北極|北极|北辰|招搖|招摇|攝提|摄提|貫索|贯索|七公|帝座|天庭|天紀|天纪|天江|天龠|天籥|天溷|天潢|天苑|天園|天园'
                       r'|天倉|天仓|天囷|天廩|天廪|天節|天节|九斿|天壘城|天垒城|天錢|天钱|天網|天网|天雞|天鸡|外屏|芻藁|刍藁|天船|天讒|天谗|積尸|积尸'
                       r'|質星|质星|鉞星|钺星|距星|附耳|天狼|弧矢|天社|天稷|天門|天门|天梁|天柱|天床|天闕|天阙|天牢|心大星|心距星|軒轅大星|大火)')


def _phen_tokens(r):
    """返回 (类别集合, 目标集合)，用于同组内判断两条记载是否描述同一事件。"""
    p = (r.get('phenomenon') or '').replace('荧', '熒').replace('岁', '歲').replace('镇', '鎮').replace('鉄', '鐵')
    t = r.get('obs_type')
    cat, loc = set(), set()
    for name, vars in _TOK_PLANETS:
        if any(v in p for v in vars):
            loc.add(name)
    loc.update(_TOK_STAR.findall(p))
    loc.update(_TOK_DIR.findall(p))
    if re.search('彗|孛|長星|蓬星|蚩尤旗', p):
        cat.add('彗')
    if re.search('流星|星流|星隕|隕星|星墜|星如雨|隕石|石隕|星散', p):
        cat.add('流')
    if '客星' in p:
        cat.add('客')
    if re.search('景星|瑞星|德星|含譽|含誉|周伯', p) or t == '瑞星':
        cat.add('瑞')
    if re.search('天狗|枉矢', p) or t == '妖星':
        cat.add('妖')
    if re.search('白虹|虹蜺|虹霓|虹', p):
        cat.add('虹')
    if re.search('黑子|黑氣|黑气|烏|王字|飛燕', p):
        cat.add('黑子')
    if re.search('日暈|日晕|重暈|兩珥|两珥|珥|背氣|背气|日色|日變|日变|日鬥|日斗|日再中|三日並|三日并|二日並|二日并|三日|二日|日有兩|日有两|日有重|日有再|光四散|無光|无光|青白|如血|如赭', p) or t == '日变':
        cat.add('日變')
    if re.search('月暈|月晕|月色|月變|月变|月無光|无光|重輪|重轮|芒角|生齒|生齿|五色|如盤|如盘', p) or t == '月变':
        cat.add('月變')
    if re.search('天裂|天開|天开|天鳴|天鸣|天鼓|天雨|天霧|天雾|天火|天有聲|天有光|天無雲|無雲而雷', p) or t == '天变':
        cat.add('天變')
    if t == '五星聚':
        cat.add('聚')
    if t == '月犯星':
        cat.add('月犯')
    if t == '五星':
        cat.add('行星')
    if t == '中星':
        cat.add('中星')
    return cat, loc


def _phen_compat(a, b):
    ca, la = a
    cb, lb = b
    if ca and cb and not (ca & cb):
        return False
    if la and lb and not (la <= lb or lb <= la):
        return False
    return True


def dedupe_records(out):
    groups = collections.defaultdict(list)
    for r in out:
        t = r.get('obs_type')
        if r.get('ancient'):
            k = ('anc', r.get('ev_key') or r.get('phenomenon'))
        elif t in EPHEM_TYPES:
            if r.get('jdn') is not None:
                k = ('jdn', t, r['jdn'])
            elif r.get('year') is not None and r.get('gz') is not None:
                k = ('ymgz', t, r.get('dyn'), r.get('year'), r.get('month'), r.get('gz'))
            elif r.get('year') is not None:
                k = ('y', t, r.get('dyn'), r.get('year'), r.get('month'))
            else:
                k = ('id', r['id'])
        elif r.get('year') is not None:
            k = ('o', t, r.get('dyn'), r.get('year'), r.get('month'), r.get('gz'))
        else:
            k = ('id', r['id'])
        groups[k].append(r)

    def prio(r):
        return (STATUS_PRIO.get(r.get('detail', r.get('status')), 3), BOOK_RANK.get(r.get('book'), 99),
                KIND_RANK.get(r.get('kind'), 5), r.get('juan') or 0, r.get('pos') or 0)

    keep = []
    n_merged = 0
    for k, members in groups.items():
        members.sort(key=prio)
        if k[0] in ('jdn', 'anc'):
            clusters = [members]
        else:
            cds = []
            for r in members:
                tk = _phen_tokens(r)
                for cd in cds:
                    if _phen_compat(tk, cd['tok']):
                        cd['recs'].append(r)
                        break
                else:
                    cds.append({'tok': tk, 'recs': [r]})
            clusters = [cd['recs'] for cd in cds]
        for cl in clusters:
            cl.sort(key=prio)
            prim = cl[0]
            others = []
            for r in cl[1:]:
                if r.get('book') != prim.get('book') and r.get('book') not in others:
                    others.append(r.get('book'))
            others.sort(key=lambda b: BOOK_RANK.get(b, 99))
            prim['corr'] = len(others)
            prim['corr_books'] = '、'.join(others)
            if len(cl) > 1:
                n_merged += len(cl) - 1
            keep.append(prim)
    keep.sort(key=lambda r: (BOOK_RANK.get(r.get('book'), 99), r.get('juan') or 0, r.get('pos') or 0))
    for i, r in enumerate(keep):
        r['id'] = 'R%04d' % (i + 1)
    return keep, n_merged

def main():
    load_catalog()
    load_lunar()
    raw = json.load(open(RAW, encoding='utf-8'))['records']

    # 第一轮：逐条定位
    for r in raw:
        t = r.get('obs_type', '日食')
        if r.get('year') is None or r.get('dyn') is None:
            r['_loc'] = None
            r['_mode'] = 'none'
            continue
        cap = z24.capital_of(r['dyn'], r['year'])
        code = z24.CITY_CODE[cap]
        lon = z24.CITIES[cap][1]
        r['cap'] = cap
        if t == '日食':
            loc = locate(r, code, lon)
            mode = 'ecl'
        elif t == '月食':
            loc = locate_generic(r, code, lon, lunar_witnesses, eclipse_lunar_at)
            mode = 'ecl'
        else:
            loc = calendar_locate(r, code, lon)
            mode = 'cal'
            if t in EXT_TYPES and loc and loc.get('witness'):
                try:
                    r['_ext'] = ephem_ext.check(r, loc['witness'][0], z24.CITIES[cap][0], lon)
                except Exception:
                    r['_ext'] = None
        r['_loc'] = loc
        r['_mode'] = mode

    # 互证：以定位到的 jdn（若无则不计）统计
    day_sets = collections.defaultdict(set)
    for r in raw:
        loc = r.get('_loc')
        if loc and loc.get('witness'):
            day_sets[loc['witness'][0]].add(r['book'])
    for r in raw:
        loc = r.get('_loc')
        if loc and loc.get('witness'):
            j = loc['witness'][0]
            r['corr'] = len(day_sets[j]) - 1
            r['corr_books'] = sorted(day_sets[j] - {r['book']})
        else:
            r['corr'] = 0
            r['corr_books'] = []

    out = []
    for r in raw:
        r = dict(r)
        loc = r.pop('_loc', None)
        mode = r.pop('_mode', 'none')
        t = r.get('obs_type', '日食')
        code = z24.CITY_CODE[r['cap']] if r.get('cap') else None
        if mode == 'ecl':
            st, extra = evaluate_ecl(r, code, loc if loc is not None else None) if loc is not None else (('undated' if r.get('year') is None else 'no_match'), {})
            if loc is None:
                r.update(status=st, ecl=None, jdn=None, julian=None, astro_year=None, drift=None,
                         dom=None, to_next=None, phase_ok=None, month_ok=None, month_label=None)
                if st == 'no_match' and code:
                    ng = nearest_eclipse_gap(r, code, z24.CITIES[r['cap']][1], t)
                    if ng:
                        j = ng['j']
                        r.update(jdn=j, julian=cal.julian_str(j + 0.0),
                                 dom=j - ng['s'] + 1, to_next=ng['e'] - j)
                        r['_gap'] = ng['gap']
            else:
                j = extra['jdn']
                row = loc['match']['row']
                c = row[code]
                ecd = dict(jd_nm=row['jd_nm'], julian=row['julian'], vis=c['vis'], df=c['df'], alt=c.get('alt'),
                           day=c['day'], geo_sep=row['geo_sep'], day_delta=loc['match']['day_delta'],
                           kind=('本影食' if (t == '月食' and row.get('umbral')) else '半影食') if t == '月食' else '日食',
                           umag=row.get('umag'), pmag=row.get('pmag'))
                r.update(status=st, jdn=j, julian=cal.julian_str(j + 0.0),
                         astro_year=extra['astro_year'], drift=extra['drift'], dom=extra['dom'],
                         to_next=extra['to_next'], phase_ok=extra['phase_ok'], month_ok=extra['month_ok'],
                         month_label=extra['month_label'], ecl=ecd)
        else:
            cal_loc = loc if (loc and loc.get('witness')) else None
            st, extra = evaluate_calendar(r, cal_loc)
            if cal_loc:
                j = extra['jdn']
                r.update(status=st, jdn=j, julian=cal.julian_str(j + 0.0),
                         astro_year=extra['astro_year'], drift=extra['drift'], dom=extra['dom'],
                         to_next=extra['to_next'], phase_ok=extra['phase_ok'], month_ok=extra['month_ok'],
                         month_label=extra['month_label'], ecl=None)
            else:
                r.update(status=st, jdn=None, julian=None, astro_year=None,
                         drift=None, dom=None, to_next=None, phase_ok=None, month_ok=None, month_label=None, ecl=None)
        # 帝王、朝代标签
        r['dyn_label'] = z24.DYN_LABEL.get(r.get('dyn'), r.get('dyn'))
        r['emperor'] = emperors.emperor_of(r.get('dyn'), r.get('era'), r.get('astro_year') or r.get('year'))
        if r.get('dyn') == 'CHUNQIU' and r['emperor'] and not r['emperor'].startswith('鲁'):
            r['emperor'] = '鲁' + r['emperor']  # 春秋十二公系鲁国纪年，显示带国名以免与齐桓公、晋文公等混淆
        r['book_full'] = z24.BOOK_BY_KEY.get(r.get('book'), {}).get('full', r.get('book'))
        ey = r.get('era_year')
        r['era_cn'] = ((r.get('era') or '') + (cn_num(ey) if ey else '') + '年') if r.get('era') else ''
        r['page'] = ((r.get('pb') or '') + ('（第%d字）' % (r['pb_off'] + 1) if r.get('pb_off') is not None else ''))
        ee = r.get('ecl') or {}
        r['ecl_julian'], r['ecl_vis'], r['ecl_df'], r['ecl_alt'], r['ecl_geo_sep'], r['ecl_day_delta'] = (
            ee.get('julian'), ee.get('vis'), ee.get('df'), ee.get('alt'), ee.get('geo_sep'), ee.get('day_delta'))
        r['ecl_kind'], r['ecl_umag'], r['ecl_pmag'] = ee.get('kind'), ee.get('umag'), ee.get('pmag')
        r['corr_books'] = '、'.join(r.get('corr_books') or [])

        # ---- 状态归一：已配对 / 未配对（旧细分状态保留为 detail）；地点 place 仅食类已配对有值 ----
        ext = r.pop('_ext', None)
        r['detail'] = r.get('status')
        if mode == 'ecl' and loc is not None:
            r['status'] = '已配对'
            r['place'], vis = place_of(loc['match']['row'], r.get('cap'))
            r['vis_cities'] = '、'.join(vis)
        elif ext and ext.get('matched'):
            r['status'] = '已配对'
            r['detail'] = 'ephem'
            r['place'] = None
            r['vis_cities'] = ''
        elif ext:
            r['status'] = '未配对'
            r['detail'] = 'ephem_no'
            r['place'] = None
            r['vis_cities'] = ''
        else:
            r['status'] = '未配对'
            r['place'] = None
            r['vis_cities'] = ''
        # ---- 拆分指标：类型/断言、公元年月日、干支年月日、月相（记载/推算）、天象偏差与月相偏差 ----
        r.setdefault('obs_type', '日食')
        r.setdefault('phenomenon', '')
        r['gz_day'] = r.get('gz_name')
        r['phase_text'] = r['phase'] if r.get('phase') not in (None, 'none') else ''
        if r.get('year') is not None:
            r['gz_year'] = ganzhi_year(r['year'])
            r['gz_year_idx'] = (int(r['year']) - 4) % 60
        else:
            r['gz_year'] = None
            r['gz_year_idx'] = None
        if r.get('jdn') is not None:
            ay, am, ad = cal.julian_from_jdn(r['jdn'])
            r['ad_year'], r['ad_month'], r['ad_day'] = ay, am, ad
            r['gz_month'] = ganzhi_month(r['jdn'])
            r['phase_calc'] = calc_phase(r.get('dom'), r.get('to_next'))
            if r['obs_type'] in EPHEM_TYPES:
                ee = r.get('ecl') or {}
                r['dev_days'] = ee.get('day_delta')
                if r.get('_gap') is not None:
                    r['dev_days'] = r.pop('_gap')      # 未配对：最近一次天食与候选日之差（可远超 ±1 天）
            else:
                # 非食类：星历复核的偏差（最佳星历日 − 候选日）；未检验则留空
                r['dev_days'] = ext.get('dev') if ext else None
        else:
            r['ad_year'] = r.get('year')
            r['ad_month'] = None
            r['ad_day'] = None
            r['gz_month'] = None
            r['phase_calc'] = None
            r['dev_days'] = None
        # 月相偏差（天）：有符号，0 = 完全吻合
        pd = phase_dev_of(r, code)
        r['phase_dev'] = pd
        # 干支年与公元年（定位年；未定位则用自述年）保持一致
        _base = r.get('ad_year') if r.get('ad_year') is not None else r.get('year')
        r['gz_year'] = ganzhi_year(_base) if _base is not None else None
        r['gz_year_idx'] = (int(_base) - 4) % 60 if _base is not None else None
        # 上古记录：无绝对纪年，不做星历配对判定
        if r.get('ancient'):
            r['detail'] = 'ancient'
            r['status'] = '未配对'
            r['place'] = None
            r['vis_cities'] = ''
            r['dev_days'] = None
            r['phase_dev'] = None
            if r.get('era') and not r.get('emperor'):
                r['emperor'] = r['era']
            r['era_cn'] = (r.get('era') or '') + ((cn_num(r['era_year']) + '年') if r.get('era_year') else '')
            r['corr'] = 0
            r['corr_books'] = ''
        out.append(r)

    out, n_merged = dedupe_records(out)
    print('dedupe: merged', n_merged, 'duplicates ->', len(out), 'records')
    json.dump(out, open(OUTJ, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    # 供 WebUI 直接离线加载（file:// 亦可打开）
    with open(os.path.join(z24.OUT, 'records_scored.js'), 'w', encoding='utf-8') as f:
        f.write('window.__RECORDS__=' + json.dumps(out, ensure_ascii=False) + ';')
    cols = ['id', 'obs_type', 'phenomenon', 'book', 'book_full', 'juan', 'juan_title', 'kind', 'page', 'pb', 'pb_off',
            'dyn_label', 'era', 'era_year', 'era_cn', 'emperor',
            'ad_year', 'ad_month', 'ad_day', 'gz_year', 'gz_month', 'gz_day', 'phase_text', 'phase_calc',
            'phase_dev', 'dev_days', 'place', 'vis_cities',
            'month', 'leap', 'gz_name', 'phase', 'julian', 'jdn', 'cap', 'year', 'astro_year', 'drift',
            'dom', 'to_next', 'month_label', 'phase_ok', 'month_ok', 'era_explicit',
            'corr', 'corr_books', 'status', 'detail',
            'ecl_julian', 'ecl_vis', 'ecl_df', 'ecl_alt', 'ecl_geo_sep', 'ecl_day_delta',
            'ecl_kind', 'ecl_umag', 'ecl_pmag', 'text']
    with open(OUTC, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore')
        w.writeheader()
        w.writerows(out)

    print('scored', len(out))
    print('obs_type:', collections.Counter(r.get('obs_type') for r in out))
    print('type x status:')
    for t in ('日食', '月食', '彗星', '客星', '流星', '五星', '月犯星', '五星聚', '星见'):
        sub = [r for r in out if r.get('obs_type') == t]
        if sub:
            print('  %-3s n=%4d status=%s detail=%s' % (
                t, len(sub), dict(collections.Counter(r['status'] for r in sub)),
                dict(collections.Counter(r.get('detail') for r in sub))))
    print('status:', collections.Counter(r['status'] for r in out))
    print('place:', collections.Counter(r.get('place') for r in out))
    print('detail:', collections.Counter(r.get('detail') for r in out))
    print('phase_dev:', collections.Counter(r.get('phase_dev') for r in out).most_common(8))
    print('dev_days:', collections.Counter(r.get('dev_days') for r in out).most_common(8))
    print('phenomenon top:', collections.Counter(r.get('phenomenon') for r in out).most_common(12))
    print('phase_text:', collections.Counter(r.get('phase_text') for r in out))
    print('phase_calc:', collections.Counter(r.get('phase_calc') for r in out))
    for b in z24.BOOKS:
        rs = [r for r in out if r['book'] == b['key']]
        if not rs:
            continue
        hit = sum(1 for r in rs if r['status'] == '已配对')
        ok = sum(1 for r in rs if r.get('dev_days') == 0)
        print('%-6s n=%4d 已配对=%3d 天象偏差0=%3d' % (b['key'], len(rs), hit, ok))


if __name__ == '__main__':
    main()
