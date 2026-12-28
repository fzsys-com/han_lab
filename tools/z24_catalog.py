# -*- coding: utf-8 -*-
"""构建二十四史覆盖期（前900—1660）日食目录 + 12 城市可见性。输出 data/catalog_solar.csv"""
import os, sys, csv, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cal, ephem_tools as ET, z24

JD0 = cal.jdn_julian(-901, 1, 1)
JD1 = cal.jdn_julian(1661, 1, 1)
OUT = os.path.join(z24.DATA, 'catalog_solar.csv')


def main():
    t0 = time.time()
    nms = ET.new_moons_between(JD0, JD1)
    print('lunations:', len(nms), flush=True)
    rows = []
    for k, nm in enumerate(nms):
        sep, rs, rm = ET.geo_solar(nm)
        rsum = math.degrees(rs + rm)
        if sep >= rsum + 0.98:
            continue
        rec = {'jd_nm': round(nm, 5), 'geo_sep_deg': round(sep, 3), 'rsum_deg': round(rsum, 3)}
        for cname, (lat, lon) in z24.CITIES.items():
            best = ET.local_solar_best(nm, lat, lon, half_window_h=4.0, step_min=10.0)
            c = z24.CITY_CODE[cname]
            rec[c + '_vis'] = int(best['visible'])
            rec[c + '_def'] = round(best['deficit'], 1)
            rec[c + '_alt'] = round(best['alt'], 1)
            rec[c + '_day'] = best['jdn_local']
        rec['julian'] = cal.julian_str(rec['changan_day'] + 0.0)
        rows.append(rec)
        if k % 3000 == 0:
            print('  %d/%d ecl=%d %.0fs' % (k, len(nms), len(rows), time.time() - t0), flush=True)
    cols = ['jd_nm', 'geo_sep_deg', 'rsum_deg']
    for c in z24.CITY_CODE.values():
        cols += [c + '_vis', c + '_def', c + '_alt', c + '_day']
    cols += ['julian']
    with open(OUT, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    print('global eclipses', len(rows), 'elapsed %.1fs' % (time.time() - t0))
    for cname, (lat, lon) in z24.CITIES.items():
        c = z24.CITY_CODE[cname]
        print(cname, sum(r[c + '_vis'] for r in rows))


if __name__ == '__main__':
    main()
