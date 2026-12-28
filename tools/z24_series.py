# -*- coding: utf-8 -*-
"""由日食目录生成逐年“推算日食数”序列，供 WebUI 折线图使用。

输出 data/output/ecl_series.js（可见日食）与 lunar_series.js（月食）:
  window.__ECL_SERIES__ = {min_year, max_year, vis:[..], all:[..]}
  vis[y-min_year] = 该年（天文纪年）13 座都城中至少一座可见的日食次数（不含罗马）
  all[...]        = 该年目录中全部日食次数（全球可食）
"""
import os, sys, csv, json, collections

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), 'data')
OUTDIR = os.path.join(DATA, 'output')
CAT = os.path.join(DATA, 'catalog_solar.csv')
OUT = os.path.join(OUTDIR, 'ecl_series.js')

CN_CITIES = ['changan', 'luoyang', 'kaifeng', 'nanjing', 'hangzhou', 'beijing',
             'chengdu', 'datong', 'yecheng', 'shangjing', 'huining', 'qufu']


def astro_year(js):
    s = (js or '').strip()
    if 'BC' in s:
        return 1 - int(s.split('BC')[0])
    try:
        return int(s.split('-')[0])
    except ValueError:
        return None


def main():
    vis = collections.Counter()
    allc = collections.Counter()
    ys = []
    with open(CAT, encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            y = astro_year(r.get('julian'))
            if y is None:
                continue
            ys.append(y)
            allc[y] += 1
            if any(r.get(c + '_vis') == '1' for c in CN_CITIES):
                vis[y] += 1
    y0, y1 = min(ys), max(ys)
    arr_vis = [vis.get(y, 0) for y in range(y0, y1 + 1)]
    arr_all = [allc.get(y, 0) for y in range(y0, y1 + 1)]
    obj = dict(min_year=y0, max_year=y1, vis=arr_vis, all=arr_all)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('window.__ECL_SERIES__=' + json.dumps(obj, ensure_ascii=False) + ';')
    print('years', y0, y1, 'n', len(arr_vis), 'visible total', sum(arr_vis), 'all total', sum(arr_all))
    # 月食序列
    CATL = os.path.join(DATA, 'catalog_lunar.csv')
    OUTL = os.path.join(OUTDIR, 'lunar_series.js')
    visL = collections.Counter(); allL = collections.Counter(); ysL = []
    with open(CATL, encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            y = astro_year(r.get('julian'))
            if y is None:
                continue
            ysL.append(y); allL[y] += 1
            if any(r.get(c + '_vis') == '1' for c in CN_CITIES):
                visL[y] += 1
    yl0, yl1 = min(ysL), max(ysL)
    arr_vl = [visL.get(y, 0) for y in range(yl0, yl1 + 1)]
    arr_al = [allL.get(y, 0) for y in range(yl0, yl1 + 1)]
    objL = dict(min_year=yl0, max_year=yl1, vis=arr_vl, all=arr_al)
    with open(OUTL, 'w', encoding='utf-8') as f:
        f.write('window.__LUNAR_SERIES__=' + json.dumps(objL, ensure_ascii=False) + ';')
    print('lunar years', yl0, yl1, 'n', len(arr_vl), 'visible total', sum(arr_vl), 'all total', sum(arr_al))


if __name__ == '__main__':
    main()
