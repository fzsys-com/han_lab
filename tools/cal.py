# -*- coding: utf-8 -*-
"""历法基础：干支 ↔ 儒略日、儒略历/格里历 ↔ 儒略日、地方日界。"""
import math

STEMS = "甲乙丙丁戊己庚辛壬癸"
BRANCHES = "子丑寅卯辰巳午未申酉戌亥"
GZ = [STEMS[i % 10] + BRANCHES[i % 12] for i in range(60)]


def gz_index(s: str):
    """干支字符串 -> 0..59；非合法干支返回 None。"""
    if len(s) != 2 or s[0] not in STEMS or s[1] not in BRANCHES:
        return None
    k = STEMS.index(s[0])
    # 解 k ≡ i (mod 10), j ≡ i (mod 12)
    for i in range(k, 60, 10):
        if i % 12 == BRANCHES.index(s[1]):
            return i
    return None


def gz_name(i: int) -> str:
    return GZ[i % 60]


# 锚点：1949-10-01（JDN 2433191）为甲子日（0）；等价于 2000-01-01（JDN 2451545）为戊午日（54）
ANCHOR_JDN = 2433191  # 甲子
ANCHOR_IDX = 0


def idx_of_jdn(jdn: int) -> int:
    return (ANCHOR_IDX + (jdn - ANCHOR_JDN)) % 60


def jdn_from_idx_near(idx: int, jdn_center: float) -> int:
    """离 jdn_center 最近且干支序数为 idx 的日子（整数 JDN）。"""
    base = ANCHOR_JDN + ((idx - ANCHOR_IDX) % 60)
    k = round((jdn_center - base) / 60.0)
    return int(base + 60 * k)


# ---------------------------------------------------------------------------
# 儒略历（proleptic Julian，天文纪年：1 BC = 0, 2 BC = -1）与 JDN
# ---------------------------------------------------------------------------
def jdn_julian(y: int, m: int, d: int) -> int:
    a = (14 - m) // 12
    yy = y + 4800 - a
    mm = m + 12 * a - 3
    return d + (153 * mm + 2) // 5 + 365 * yy + yy // 4 - 32083


def julian_from_jdn(jdn: int):
    """JDN -> (y, m, d) 儒略历（Richards 算法，支持负数年份）。"""
    y = 4716; j = 1401; m = 2; n = 12; r = 4; p = 1461; v = 3; u = 5; s = 153; w = 2
    f = jdn + j
    e = r * f + v
    g = (e % p) // r
    h = u * g + w
    day = (h % s) // u + 1
    month = ((h // s + m) % n) + 1
    year = (e // p) - y + (n + m - month) // n
    return year, month, day


def jdn_gregorian(y: int, m: int, d: int) -> int:
    a = (14 - m) // 12
    yy = y + 4800 - a
    mm = m + 12 * a - 3
    return d + (153 * mm + 2) // 5 + 365 * yy + yy // 4 - yy // 100 + yy // 400 - 32045


def gregorian_from_jdn(jdn: int):
    y = 4716; j = 1401; m = 2; n = 12; r = 4; p = 1461; v = 3; u = 5; s = 153; w = 2
    B = 274277; C = -38
    f = jdn + j + (((4 * jdn + B) // 146097) * 3) // 4 + C
    e = r * f + v
    g = (e % p) // r
    h = u * g + w
    day = (h % s) // u + 1
    month = ((h // s + m) % n) + 1
    year = (e // p) - y + (n + m - month) // n
    return year, month, day


def ymd_str(y: int, m: int, d: int) -> str:
    if y <= 0:
        return f"{-y + 1}BC-{m:02d}-{d:02d}"
    return f"{y:02d}-{m:02d}-{d:02d}" if y < 1000 else f"{y:04d}-{m:02d}-{d:02d}"


def julian_str(jday: float) -> str:
    """JDN（可带小数）→ 儒略历日期字符串（含十进制日）。"""
    jdn = int(math.floor(jday + 0.5))
    y, m, d = julian_from_jdn(jdn)
    frac = (jday + 0.5) - jdn
    s = ymd_str(y, m, d)
    if frac > 1e-6:
        s += f" {frac*24:05.2f}h"
    return s


def local_day_jdn(jd_ut: float, lon_deg: float) -> int:
    """UT 儒略日 + 东经 → 当地平太阳日的整数 JDN。"""
    return int(math.floor(jd_ut + lon_deg / 360.0 + 0.5))
