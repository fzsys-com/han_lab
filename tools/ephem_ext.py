# -*- coding: utf-8 -*-
"""非食类天象的星历复核（PyEphem）：五星 / 月犯星 / 五星聚 / 星见。

候选日由 z24_score.calendar_locate（历日指纹）给出，本模块在候选日 ±数日窗口内
用星历验证记载是否与推算相符，返回 {'matched': bool, 'dev': int, 'kind': str}，
dev = 最佳星历日 − 候选日（天）。无法从 phenomenon 解析出可检验断言时返回 None，
记录保持原 calendar 判定（不做星历比对）。

阈值刻意收紧：合/犯角距 < 2.0°、犯星 < 2.5°、聚星最大两两角距 ≤ 15°。
彗星/客星/流星/日变/月变/天变/瑞星/妖星无可用星历（彗星需轨道根数、客星为
超新星、流星为流星雨），不在本模块范围。
"""
import math
import re

import ephem

from ephem_tools import ephem_date, jd

PLANET_NAMES = {'歲星': 'Jupiter', '歳星': 'Jupiter', '岁星': 'Jupiter',
                '熒惑': 'Mars', '荧惑': 'Mars', '太白': 'Venus',
                '辰星': 'Mercury', '填星': 'Saturn'}
PLANET_ORDER = ['Mercury', 'Venus', 'Mars', 'Jupiter', 'Saturn']
# 宿名 → PyEphem 星表专有名（仅收录星表确有的亮星；无对应者返回 None 不检验）
STAR_MAP = {'角': 'Hamal', '房': 'Aldebaran', '心': 'Antares', '箕': 'Kaus Australis',
            '鬼': 'Peacock', '輿鬼': 'Peacock', '柳': 'Albireo', '星': 'Vega',
            '翼': 'Altair', '軫': 'Sadalmelik', '参': 'Betelgeuse', '參': 'Betelgeuse',
            '毕': 'Alcyone', '畢': 'Alcyone', '昴': 'Electra', '觜': 'Castor',
            '斗': 'Sirius', '牛': 'Sirius', '女': 'Acamar', '虚': 'Spica', '虛': 'Spica',
            '室': 'Spica', '危': 'Zubenelgenubi', '奎': 'Alpheratz',
            '南斗': 'Canopus', '老人星': 'Canopus', '紫微': 'Polaris'}
_STAR_CACHE = {}


def _star(name):
    if name not in _STAR_CACHE:
        _STAR_CACHE[name] = ephem.star(name)
    return _STAR_CACHE[name]


def _star_at(name, obs):
    """星体须对每个观测者 compute 后才能读 alt/ra/dec。"""
    s = _star(name)
    s.compute(obs)
    return s


def _obs(jd_t, lat, lon):
    obs = ephem.Observer()
    obs.lat = math.radians(lat)
    obs.lon = math.radians(lon)
    obs.pressure = 0
    obs.date = ephem_date(jd_t)
    return obs


def _body(cls_name, obs):
    return getattr(ephem, cls_name)(obs)


def _min_sep(fn_a, fn_b, jd0, lat, lon, half_days, step_h):
    """在 jd0 ± half_days 内采样 fn_a/fn_b 的最小角距（度）与对应 JD。"""
    best, best_jd = None, jd0
    n = int(round(half_days * 24 / step_h))
    for i in range(-n, n + 1):
        t = jd0 + i * step_h / 24.0
        obs = _obs(t, lat, lon)
        sep = math.degrees(ephem.separation(fn_a(obs), fn_b(obs)))
        if best is None or sep < best:
            best, best_jd = sep, t
    return best, best_jd


def _search_sep(cls_a, cls_b, jd0, lat, lon, half_days, step_h):
    return _min_sep(lambda o: _body(cls_a, o), lambda o: _body(cls_b, o),
                    jd0, lat, lon, half_days, step_h)


def _search_star(cls, star_name, jd0, lat, lon, half_days, step_h):
    return _min_sep(lambda o: _body(cls, o), lambda o: _star_at(star_name, o),
                    jd0, lat, lon, half_days, step_h)


def _res(best_sep, best_jd, jd0, thresh):
    return {'matched': best_sep <= thresh, 'dev': int(round(best_jd - jd0)),
            'kind': 'sep', 'sep': round(best_sep, 3)}


def check_conj(p1, p2, jd0, lat, lon):
    sep, t = _search_sep(p1, p2, jd0, lat, lon, 4, 2)
    return _res(sep, t, jd0, 2.0)


def check_moon_star(star_name, jd0, lat, lon):
    sep, t = _search_star('Moon', star_name, jd0, lat, lon, 3, 2)
    return _res(sep, t, jd0, 2.5)


def check_moon_planet(p, jd0, lat, lon):
    sep, t = _search_sep('Moon', p, jd0, lat, lon, 3, 2)
    return _res(sep, t, jd0, 2.0)


def check_station(p, jd0, lat, lon, star_name=None):
    """行星视黄经驻立（日变化号）±10 日内；给星名时另要求近日内 <3°。"""
    prev = None
    for d in range(-10, 11):
        obs = _obs(jd0 + d, lat, lon)
        ra = ephem.hours(_body(p, obs).ra)
        if prev is not None and prev[1] is not None:
            delta = ra - prev[0]
            while delta > 12:
                delta -= 24
            while delta < -12:
                delta += 24
            if prev[1] * delta < 0:  # 号变：驻立日介于 prev 与 d 之间
                dev = int(round((prev[2] + d) / 2.0))
                if star_name:
                    sep, _t = _search_star(p, star_name, jd0, lat, lon, 4, 2)
                    if sep > 3.0:
                        return {'matched': False, 'dev': dev, 'kind': 'station', 'sep': round(sep, 3)}
                return {'matched': True, 'dev': dev, 'kind': 'station'}
        delta0 = None
        if prev is not None:
            delta0 = ra - prev[0]
            while delta0 > 12:
                delta0 -= 24
            while delta0 < -12:
                delta0 += 24
        prev = (ra, delta0, d)
    return {'matched': False, 'dev': None, 'kind': 'station'}


def _local_jd(jdn, hour_local, lon):
    """JDN 日的地方时 hour_local 对应的 UT JD：JD = JDN − 0.5 + h/24 − lon/360。"""
    return jdn - 0.5 + hour_local / 24.0 - lon / 360.0


def check_daytime(p, jd0, lat, lon):
    """晝見：正午行星高度 >20° 且与太阳角距 >35°（±1 日，先查 0 日）。

    判据经随机日基线校准：此阈值随机通过率约 38%，真实晝見记录约 62%。
    """
    for d in (0, -1, 1):
        obs = _obs(_local_jd(jd0 + d, 12, lon), lat, lon)
        body, sun = _body(p, obs), ephem.Sun(obs)
        if math.degrees(body.alt) > 20 and math.degrees(ephem.separation(body, sun)) > 35:
            return {'matched': True, 'dev': d, 'kind': 'daytime'}
    return {'matched': False, 'dev': None, 'kind': 'daytime'}


def check_jingtian(p, jd0, lat, lon):
    """經天：同日地方时 04–20 时行星在地平线上 ≥10 小时（晨昏俱见）。"""
    for d in (0, -1, 1):
        hours = 0
        for h in range(4, 21, 2):
            obs = _obs(_local_jd(jd0 + d, h, lon), lat, lon)
            if math.degrees(_body(p, obs).alt) > 0:
                hours += 2
        if hours >= 10:
            return {'matched': True, 'dev': d, 'kind': 'jingtian'}
    return {'matched': False, 'dev': None, 'kind': 'jingtian'}


def check_cluster(jd0, lat, lon):
    """五星聚：±15 日内某日五大行星最大两两角距 ≤15°。"""
    best, best_d = None, 0
    for d in range(-15, 16):
        obs = _obs(jd0 + d, lat, lon)
        bodies = [_body(p, obs) for p in PLANET_ORDER]
        mx = max(math.degrees(ephem.separation(bodies[i], bodies[j]))
                 for i in range(5) for j in range(i + 1, 5))
        if best is None or mx < best:
            best, best_d = mx, d
    return {'matched': best <= 15.0, 'dev': best_d, 'kind': 'cluster', 'sep': round(best, 2)}


def check_dusk(star_name, jd0, lat, lon):
    """星見（老人星等）：地方时 18 时星体在地平线上（±1 日）。"""
    for d in (0, -1, 1):
        obs = _obs(_local_jd(jd0 + d, 18, lon), lat, lon)
        if math.degrees(_star_at(star_name, obs).alt) > 0:
            return {'matched': True, 'dev': d, 'kind': 'dusk'}
    return {'matched': False, 'dev': None, 'kind': 'dusk'}


def _planets_in(text):
    found = []
    for name, cls in PLANET_NAMES.items():
        if name in text and cls not in found:
            found.append(cls)
    return found


def _star_after(text, marker):
    """marker 后取最长前缀命中的宿名/星名。"""
    i = text.find(marker)
    if i < 0:
        return None
    rest = text[i + len(marker):]
    for k in (2, 1):
        if rest[:k] in STAR_MAP:
            return STAR_MAP[rest[:k]]
    return None


def check(rec, jdn, lat, lon):
    """按 obs_type + phenomenon 解析断言并检验；不可解析返回 None。"""
    t = rec.get('obs_type')
    ph = rec.get('phenomenon') or ''
    if not ph:
        ph = (rec.get('text') or '')[:60]
    jd0 = float(jdn)
    if t == '五星聚':
        return check_cluster(jd0, lat, lon)
    if t == '月犯星':
        m = re.search(r'月(犯|入)(.+)$', ph)
        if not m:
            return None
        rest = m.group(2)
        for name, cls in PLANET_NAMES.items():
            if rest.startswith(name):
                return check_moon_planet(cls, jd0, lat, lon)
        star = _star_after(ph, '月' + m.group(1))
        return check_moon_star(star, jd0, lat, lon) if star else None
    if t == '星见':
        star = _star_after(ph, '見') if '見' in ph else None
        if '老人星' in ph:
            return check_dusk('Canopus', jd0, lat, lon)
        return check_dusk(star, jd0, lat, lon) if star else None
    if t == '五星':
        # 先认相邻配对：X犯Y（行星-行星合）/ X守Y（驻立近星）
        m = re.search(r'(歲星|歳星|岁星|熒惑|荧惑|太白|辰星|填星)犯(歲星|歳星|岁星|熒惑|荧惑|太白|辰星|填星)', ph)
        if m:
            return check_conj(PLANET_NAMES[m.group(1)], PLANET_NAMES[m.group(2)], jd0, lat, lon)
        ps = _planets_in(ph)
        if not ps:
            return None
        p = ps[0]
        if '守' in ph:
            star = None
            for k, v in STAR_MAP.items():
                if k in ph:
                    star = v
                    break
            return check_station(p, jd0, lat, lon, star)
        if '犯' in ph:
            # 单行星犯宿：取犯后宿名
            m2 = re.search(r'犯(.{1,2})', ph)
            if m2:
                for k, v in STAR_MAP.items():
                    if m2.group(1).startswith(k):
                        sep, tt = _search_star(p, v, jd0, lat, lon, 4, 2)
                        return _res(sep, tt, jd0, 2.5)
        if '晝見' in ph or '昼见' in ph:
            return check_daytime(p, jd0, lat, lon)
        if '經天' in ph or '经天' in ph:
            return check_jingtian(p, jd0, lat, lon)
        return None
    return None
