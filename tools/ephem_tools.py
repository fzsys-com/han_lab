# -*- coding: utf-8 -*-
"""基于 PyEphem(libastro) 的天象引擎：朔望、日食（全球/地方）、月食。

所有对外接口均以 UT 儒略日（float）为时间单位；
PyEphem 的 Dublin JD 与标准 JD 相差常量 2415020.0。
"""
import math
import ephem

DJD = 2415020.0
TAU = 2 * math.pi


def ephem_date(jd: float) -> ephem.Date:
    return ephem.Date(jd - DJD)


def jd(d: ephem.Date) -> float:
    return float(d) + DJD


# ---------------------------------------------------------------------------
# 朔望
# ---------------------------------------------------------------------------
def next_new_moon(jd0: float) -> float:
    return jd(ephem.next_new_moon(ephem_date(jd0)))


def prev_new_moon(jd0: float) -> float:
    return jd(ephem.previous_new_moon(ephem_date(jd0)))


def next_full_moon(jd0: float) -> float:
    return jd(ephem.next_full_moon(ephem_date(jd0)))


def prev_full_moon(jd0: float) -> float:
    return jd(ephem.previous_full_moon(ephem_date(jd0)))


def new_moons_between(jd0: float, jd1: float):
    out = []
    d = ephem_date(jd0)
    while True:
        nm = ephem.next_new_moon(d)
        j = jd(nm)
        if j > jd1:
            break
        out.append(j)
        d = ephem_date(j + 1.0)
    return out


# ---------------------------------------------------------------------------
# 日食：地心判据
# ---------------------------------------------------------------------------
def geo_solar(jd_t: float):
    """地心太阳-月亮即时状态。返回 (sep_deg, rs_rad, rm_rad, beta_deg, dlambda_deg)."""
    d = ephem_date(jd_t)
    s = ephem.Sun(d)
    m = ephem.Moon(d)
    sep = ephem.separation(s, m)
    return math.degrees(sep), s.radius, m.radius


def solar_global_possible(jd_conj: float) -> bool:
    """合朔时刻地心角距小于 半径和 + 月亮视差(≈0.95°) ⇒ 地球某处可见日食。"""
    sep, rs, rm = geo_solar(jd_conj)
    return sep < math.degrees(rs + rm) + 0.98


# ---------------------------------------------------------------------------
# 日食：地方可见性（地形/海拔忽略）
# ---------------------------------------------------------------------------
def local_solar_at(jd_t: float, lat: float, lon: float, elev: float = 0.0):
    """给定时刻、给定地点：返回 (sep_arcsec, rsum_arcsec, sun_alt_deg)。"""
    obs = ephem.Observer()
    obs.lat = math.radians(lat)
    obs.lon = math.radians(lon)
    obs.elevation = elev
    obs.pressure = 0
    obs.date = ephem_date(jd_t)
    s = ephem.Sun(obs)
    m = ephem.Moon(obs)
    sep = ephem.separation(s, m)
    rsum = s.radius + m.radius
    return sep * 206264.806, rsum * 206264.806, math.degrees(s.alt)


def local_solar_best(jd_conj: float, lat: float, lon: float,
                     half_window_h: float = 4.0, step_min: float = 10.0):
    """在合朔前后 ±half_window_h 内采样，返回地方所见的最佳（角距最小）状态。

    返回 dict: deficit (arcsec, >0 表示该地可见偏食)，t_best (JD_UT)，alt，
               jdn_local（当地平太阳日），sep_ratio=sep/rsum。
    """
    best = None
    n = int(round(half_window_h * 60 / step_min))
    for i in range(-n, n + 1):
        t = jd_conj + i * step_min / 1440.0
        sep, rsum, alt = local_solar_at(t, lat, lon)
        deficit = rsum - sep
        if best is None or deficit > best[0]:
            best = (deficit, t, alt)
    deficit, t, alt = best
    return {
        "deficit": deficit,            # 角秒；>0 表示日面被月面遮掩
        "t_best": t,
        "alt": alt,
        "visible": (deficit > 0 and alt > -0.5),
        "jdn_local": int(math.floor(t + lon / 360.0 + 0.5)),
    }


def solar_magnitude_approx(deficit: float, rsum: float) -> float:
    """粗略食分（0-1）：(r_s+r_m - sep)/(2 r_s)。只用 rsum 时为 (deficit)/(rsum)。"""
    return max(deficit / rsum, 0.0)


# ---------------------------------------------------------------------------
# 月食：地影（本影/半影）判据，Meeus 简式
# ---------------------------------------------------------------------------
def lunar_eclipse_info(jd_opp: float):
    """以望（冲）时刻为中心估算月食。

    月亮中心到地影轴的角度距 ≈ 月亮黄纬；本影半径(角) ≈ 0.74°/ρ 修正。
    返回 dict 或 None（无食）。
    """
    d = ephem_date(jd_opp)
    s = ephem.Sun(d)
    m = ephem.Moon(d)
    # 月亮黄纬
    moon_ecl = ephem.Ecliptic(m)
    beta = math.degrees(moon_ecl.lat)
    # 月地距离（AU）
    dist_km = m.earth_distance * 149597870.7
    # 本影半径（km，经典式）与半影半径
    ru_km = 1.02 * (1.02 * 0.0 + 1)  # placeholder
    # 用经典公式（单位：地球赤道半径 Re=6378.14）：
    # umbra r = 0.998340*(1.0128 - 0.00833*|beta|) - 0.0004 ... 太粗；改用几何半径
    # 地球本影在月距处的几何半径 ≈ Re - (Re_sun - Re)*(D_moon/D_sun)
    Re = 6378.137
    Rs = 695700.0
    D_sun = s.earth_distance * 149597870.7
    ru_geo = Re - (Rs - Re) * (dist_km / D_sun)  # 本影在月距处的半径(km)
    rp_geo = Re + (Rs + Re) * (dist_km / D_sun)  # 半影半径(km)
    # 月亮中心到影轴距离 ≈ |beta| 在月距处的弧长
    d_axis = abs(math.radians(beta)) * dist_km
    # 月亮视差修正：用月心-地影轴距离时，β 是地心黄纬，足够
    umb_mag = (ru_geo + 3450.0 - d_axis) / (2 * 3450.0)  # 月球半径 ≈ 1737km? 用 1737
    return {
        "jd_opp": jd_opp,
        "beta_deg": beta,
        "dist_km": dist_km,
        "ru_km": ru_geo,
        "rp_km": rp_geo,
        "d_axis_km": d_axis,
        "umbral": d_axis < (ru_geo + 1737.4),
        "penumbral": d_axis < (rp_geo + 1737.4),
    }


def local_lunar_visible(jd_opp: float, lat: float, lon: float):
    """望时月亮在地平线上的高度（决定该地是否可见月食）。"""
    obs = ephem.Observer()
    obs.lat = math.radians(lat)
    obs.lon = math.radians(lon)
    obs.pressure = 0
    obs.date = ephem_date(jd_opp)
    m = ephem.Moon(obs)
    return math.degrees(m.alt)
