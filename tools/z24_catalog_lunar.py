# -*- coding: utf-8 -*-
"""构建二十四史覆盖期（前900—1660）月食目录 + 13 城市可见性。输出 data/catalog_lunar.csv

判据（Meeus 几何法，与 ephem_tools.lunar_eclipse_info 同源）：
  以望（冲）为中心，求月心到地影轴的角距 γ；
  本影/半影在月距处的角半径 ρ_u / ρ_p 由地球-太阳-月球几何半径给出；
  γ < ρ + ρ_m 即为本影食 / 半影食；食分 = (ρ+ρ_m−γ)/(2ρ_m)。
  都城可见性 = 望时月亮在该地地平线以上（满月当空即夜）。
"""
import os, sys, csv, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ephem, cal, ephem_tools as ET, z24

JD0 = cal.jdn_julian(-901, 1, 1)
JD1 = cal.jdn_julian(1661, 1, 1)
OUT = os.path.join(z24.DATA, 'catalog_lunar.csv')

RE = 6378.137
RS = 695700.0
RM = 1737.4


def lunar_geometry(jd_opp):
    d = ET.ephem_date(jd_opp)
    s = ephem.Sun(d)
    m = ephem.Moon(d)
    es = ephem.Ecliptic(s, epoch=d)
    em = ephem.Ecliptic(m, epoch=d)
    lam_s = float(es.lon)
    lam_m = float(em.lon)
    beta = float(em.lat)
    dl = (lam_m - lam_s - math.pi + math.pi) % (2 * math.pi) - math.pi
    # 月心到地影轴（反日点）的角距，反日点黄纬取 0
    cosg = max(-1.0, min(1.0, math.cos(beta) * math.cos(dl)))
    gamma = math.acos(cosg)
    dm = m.earth_distance * 149597870.7
    ds = s.earth_distance * 149597870.7
    ru = RE - (RS - RE) * dm / ds
    rp = RE + (RS + RE) * dm / ds
    rho_u = math.atan(ru / dm)
    rho_p = math.atan(rp / dm)
    rho_m = math.asin(RM / dm)
    umag = (rho_u + rho_m - gamma) / (2 * rho_m)
    pmag = (rho_p + rho_m - gamma) / (2 * rho_m)
    return math.degrees(gamma), math.degrees(rho_m), float(umag), float(pmag)


def main():
    t0 = time.time()
    rows = []
    fm = ET.next_full_moon(JD0)
    k = 0
    while fm < JD1:
        k += 1
        geo_sep, rho_m, umag, pmag = lunar_geometry(fm)
        if pmag > 0:
            rec = {'jd_opp': round(fm, 5), 'geo_sep_deg': round(geo_sep, 3),
                   'umbral': int(umag > 0), 'umag': round(umag, 3), 'pmag': round(pmag, 3)}
            for cname, (lat, lon) in z24.CITIES.items():
                alt = ET.local_lunar_visible(fm, lat, lon)
                c = z24.CITY_CODE[cname]
                rec[c + '_vis'] = int(alt > -0.5)
                rec[c + '_alt'] = round(alt, 1)
                rec[c + '_day'] = int(math.floor(fm + lon / 360.0 + 0.5))
            rec['julian'] = cal.julian_str(rec['changan_day'] + 0.0)
            rows.append(rec)
        fm = ET.next_full_moon(fm + 1.0)
        if k % 4000 == 0:
            print('  fm %d ecl=%d %.0fs' % (k, len(rows), time.time() - t0), flush=True)
    cols = ['jd_opp', 'geo_sep_deg', 'umbral', 'umag', 'pmag']
    for c in z24.CITY_CODE.values():
        cols += [c + '_vis', c + '_alt', c + '_day']
    cols += ['julian']
    with open(OUT, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print('full moons', k, 'eclipses', len(rows), 'umbral', sum(r['umbral'] for r in rows),
          'elapsed %.1fs' % (time.time() - t0))
    for cname in z24.CITIES:
        c = z24.CITY_CODE[cname]
        print(cname, sum(r[c + '_vis'] for r in rows))


if __name__ == '__main__':
    main()
