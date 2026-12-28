# -*- coding: utf-8 -*-
"""E 级天象“年代指纹”偏置实验。

问题：以《汉书》西汉部分评级为 E（无对应天象）的日食记载为年代指纹，
      是否存在一个全局的“历法偏置”使它们与天文推算吻合？
      - 日偏置 x：记载的干支整体错位 x 天（等价于干支纪日相对真实日期平移 x 天）；
      - 年偏置 Δ：自述年整体偏移 Δ 年，重点考察 Δ = k×60（有人把史书中的甲子整段抛弃/添加）。
      同时以全部西汉记载（含高置信）作对照：若 x=0、Δ=0 处出现尖峰而别处平坦，
      说明干支链与编年本身是连续的，E 级不是偏置造成。

用法: python z24_offset.py  -> data/output/offset_exp.json
"""
import os, sys, json, collections, math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import z24, z24_score as S, cal

OUT = os.path.join(z24.OUT, 'offset_exp.json')
CODE = 'changan'
LON = z24.CITIES['长安'][1]
YEAR_SPAN = 600  # Δ ∈ [-600, 600]


def fingerprint(r):
    return (r['year'], r['month'], bool(r.get('leap')), r['gz'], r['phase'])


def eff_year(r):
    """归一后的自述年（天文纪年）。西汉太初元年（前104）以前用颛顼历，十月为岁首：
    该纪年的十月—十二月落在上一公历年，故归到 Y-1；正月—九月仍在 Y。
    太初以后（Y > -104）正月为岁首，全部在 Y。"""
    Y = r['year']
    if r.get('dyn') == 'XI_HAN' and Y <= -104 and (r.get('month') or 0) >= 10:
        return Y - 1
    return Y


def gz_match_map(r, y):
    """年份 y 中“记某干支即可命中日食”的映射：{需要的干支序号: (状态, day_delta, jdn)}。

    对每个候选日（月窗内的朔望晦等相位区间日），取其真实干支 gi；若该日有日食，
    则当记载的干支 = gi - x (mod 60) 时，日偏置 x 即可使其命中。
    本函数返回 gi -> 最佳匹配，之后对任意 x 只需查 (gi_rec + x) % 60 是否在表中。
    """
    leap = bool(r.get('leap'))
    month = r.get('month')
    phase = r['phase'] if r['phase'] not in (None, 'none') else 'none'
    luns = S.luns_for(y, CODE, LON)
    if leap:
        luns = [l for l in luns if cal.jdn_julian(y, 1, 15) <= l[0] <= cal.jdn_julian(y + 1, 2, 15)]
        nz = [l for l in luns if S.month_label(l[0], l[1], y) is None]
        if nz:
            luns = nz
    best = {}
    for (s, e, sjd, ejd) in luns:
        if not leap:
            nom = S.nominal_jdn(y, month, False)
            if not (nom - 45 <= s <= nom + 45):
                continue
        for j in S.phase_range(phase, s, e):
            m = S.eclipse_at(CODE, j)
            if not m:
                continue
            gi = cal.idx_of_jdn(j)
            rank = (0 if m['status'] == 'local' else 1 if m['status'] == 'same_day_invisible'
                    else 2 if m['status'] == 'adjacent_visible' else 3, abs(m['day_delta']))
            if gi not in best or rank < best[gi][0]:
                best[gi] = (rank, m['status'], m['day_delta'], j)
    return best


def x_curve(recs, dywin=2, years=None):
    """日偏置扫描：返回 [{'x': x, 'n': 命中数, 'strong': 同日命中数, 'local': 都城可见数}, …]"""
    maps = {}
    for r in recs:
        ms = {}
        for d in (years if years is not None else (0, 1, -1, 2, -2)):
            ms[d] = gz_match_map(r, eff_year(r) + d)
        maps[r['id']] = ms
    out = []
    for x in range(60):
        n = strong = loc = 0
        for r in recs:
            ms = maps[r['id']]
            hit = None
            for d, m in ms.items():
                need = (r['gz'] + x) % 60
                if need in m:
                    rank, st, ddl, j = m[need]
                    if st == 'local':
                        cat = 3
                    elif st == 'same_day_invisible':
                        cat = 2
                    elif st == 'adjacent_visible':
                        cat = 1
                    else:
                        cat = 0
                    if hit is None or cat > hit[0]:
                        hit = (cat, st)
            if hit:
                n += 1
                if hit[0] >= 2:
                    strong += 1
                if hit[0] == 3:
                    loc += 1
        out.append(dict(x=x, n=n, strong=strong, local=loc))
    return out


def year_curve(recs, span=YEAR_SPAN):
    """年偏置扫描（x=0）：返回 [{'dy': Δ, 'n': 命中数(含邻日), 'strong': 同日命中, 'local': 都城可见}, …]"""
    out = []
    for d in range(-span, span + 1):
        n = strong = loc = 0
        for r in recs:
            m = gz_match_map(r, eff_year(r) + d)
            if r['gz'] in m:
                rank, st, ddl, j = m[r['gz']]
                n += 1
                if rank[0] <= 0:
                    loc += 1
                if st in ('local', 'same_day_invisible'):
                    strong += 1
        out.append(dict(dy=d, n=n, strong=strong, local=loc))
    return out


def joint_60(recs):
    """联合扫描：Δ = 60k (k=-10..10) × 日偏置 x (0..59) 的命中数矩阵"""
    ks = list(range(-10, 11))
    mat = []
    for k in ks:
        d = 60 * k
        maps = [gz_match_map(r, eff_year(r) + d) for r in recs]
        row = []
        for x in range(60):
            c = 0
            for r, m in zip(recs, maps):
                if (r['gz'] + x) % 60 in m:
                    c += 1
            row.append(c)
        mat.append(dict(dy=d, counts=row, max=max(row), argmax=row.index(max(row))))
    return mat


def stats_of(vals, exclude=None):
    v = [x for i, x in enumerate(vals) if i != exclude]
    mean = sum(v) / len(v)
    sd = (sum((a - mean) ** 2 for a in v) / len(v)) ** 0.5
    return dict(mean=round(mean, 2), sd=round(sd, 2), max=max(v), min=min(v))


def main():
    recs = json.load(open(os.path.join(z24.OUT, 'records_scored.json'), encoding='utf-8'))
    S.load_catalog()
    hs = [r for r in recs if r['book'] == '汉书' and r['dyn_label'] == '西汉']
    E = [r for r in hs if r['level'] == 'E']
    uniqE = {}
    for r in E:
        uniqE.setdefault(fingerprint(r), r)
    print('汉书·西汉 total=%d  E=%d  E(去重指纹)=%d' % (len(hs), len(E), len(uniqE)))

    # 1) 日偏置扫描
    x_all = x_curve(hs, dywin=2)
    x_e = x_curve(E, dywin=2)
    # 2) 年偏置扫描
    y_all = year_curve(hs)
    y_e = year_curve(E)
    # 3) 60 年 × 日偏置联合
    j_e = joint_60(E)
    j_all = joint_60(hs)

    # ---- 统计检验 ----
    def peak_info(curve, key, zero_idx=None, label=''):
        vals = [c[key] for c in curve]
        base = stats_of(vals, exclude=zero_idx)
        pk = max(range(len(vals)), key=lambda i: vals[i])
        emp_p = sum(1 for i, v in enumerate(vals) if i != zero_idx and v >= vals[pk]) / max(1, len(vals) - (1 if zero_idx is not None else 0))
        at0 = vals[zero_idx] if zero_idx is not None else None
        return dict(peak_idx=pk, peak_val=vals[pk], peak_x=(curve[pk].get('x', curve[pk].get('dy'))),
                    z=round((vals[pk] - base['mean']) / base['sd'], 2) if base['sd'] else None,
                    emp_p=round(emp_p, 3), at_zero=at0, baseline=base, label=label)

    report = {}
    report['n_all'], report['n_e'], report['n_e_uniq'] = len(hs), len(E), len(uniqE)
    report['x_all'] = x_all
    report['x_e'] = x_e
    report['year_all'] = y_all
    report['year_e'] = y_e
    report['joint60_e'] = j_e
    report['joint60_all'] = j_all
    report['test'] = dict(
        x_all_zero_rank=sum(1 for c in x_all if c['n'] > x_all[0]['n']),
        x_e_peak=peak_info(x_e, 'n'),
        y_all_peak=peak_info(y_all, 'n', zero_idx=YEAR_SPAN),
        y_e_peak=peak_info(y_e, 'n', zero_idx=YEAR_SPAN),
        y_e_peak_strong=peak_info(y_e, 'strong', zero_idx=YEAR_SPAN),
        x_all_local=peak_info(x_all, 'local', zero_idx=0),
        y_all_local=peak_info(y_all, 'local', zero_idx=YEAR_SPAN),
        x_e_strong=peak_info(x_e, 'strong', zero_idx=0),
    )
    # 非零处出现“邻日命中”峰的年份（历法近周期复发，57 年上下），供说明用
    report['recur_peaks'] = sorted([(c['strong'], c['dy'], c['local']) for c in y_all if c['dy'] != 0], reverse=True)[:8]

    # 60 年周期专门统计
    k60_e = [dict(dy=j['dy'], n=sum(1 for r in E if r['gz'] in gz_match_map(r, eff_year(r) + j['dy']))) for j in j_e]
    k60_e_strong = []
    for j in j_e:
        c = 0
        for r in E:
            m = gz_match_map(r, eff_year(r) + j['dy'])
            if r['gz'] in m and m[r['gz']][1] in ('local', 'same_day_invisible'):
                c += 1
        k60_e_strong.append(c)
    report['k60_e'] = k60_e
    report['k60_e_strong'] = k60_e_strong
    report['k60_e_max'] = max(j['max'] for j in j_e)
    report['k60_e_max_at'] = max(j_e, key=lambda j: j['max'])
    report['k60_all'] = [dict(dy=j['dy'], at_x0=j['counts'][0], max=j['max'], argmax=j['argmax']) for j in j_all]

    # E 级逐条诊断
    diag = []
    for r in E:
        yb = eff_year(r)
        # 自洽性：归一自述年 yb 的相位区间内是否存在与记载干支相同的日（不论日食）
        self_ok = False
        for (s, e, sjd, ejd) in S.luns_for(yb, CODE, LON):
            if r.get('leap'):
                continue
            nom = S.nominal_jdn(yb, r.get('month'), False)
            if not (nom - 45 <= s <= nom + 45):
                continue
            for j in S.phase_range(r['phase'] if r['phase'] not in (None, 'none') else 'none', s, e):
                if cal.idx_of_jdn(j) == r['gz']:
                    self_ok = True
        near = None
        for d in range(1, 121):
            for sgn in (-1, 1):
                m = gz_match_map(r, yb + sgn * d)
                if r['gz'] in m:
                    near = (sgn * d, m[r['gz']][1])
                    break
            if near:
                break
        k60_hits = []
        for k in range(-10, 11):
            if k == 0:
                continue
            m = gz_match_map(r, yb + 60 * k)
            if r['gz'] in m:
                k60_hits.append((60 * k, m[r['gz']][1]))
        diag.append(dict(id=r['id'], era=r['era'], era_year=r['era_year'], year=r['year'],
                         month=r['month'], gz_name=r['gz_name'], phase=r['phase'], juan=r['juan'],
                         self_ok=self_ok, nearest=near, k60_hits=k60_hits, eff_year=yb, text=r['text']))
    report['diag_e'] = diag

    json.dump(report, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
    with open(os.path.join(z24.OUT, 'offset_exp.js'), 'w', encoding='utf-8') as f:
        f.write('window.__OFFSET__=' + json.dumps(report, ensure_ascii=False) + ';')

    # ---- 控制台摘要 ----
    print('x 扫描（日偏置 0..59，年窗 ±2）：')
    print('  全部西汉:', ' '.join('%d:%d' % (c['x'], c['n']) for c in x_all if c['n'] >= max(1, max(a['n'] for a in x_all) - 6)))
    print('  全部西汉 x=0 ->', x_all[0], ' 峰值:', report['test']['x_all_zero_rank'], '个 x 比它高')
    print('  E 级:', ' '.join('%d:%d' % (c['x'], c['n']) for c in x_e))
    print('  E 峰值:', report['test']['x_e_peak'])
    print('年偏置扫描 Δ∈[-600,600] (x=0)：')
    print('  全部西汉: Δ=0 ->', y_all[YEAR_SPAN], ' 峰值:', report['test']['y_all_peak'])
    print('  E 级: 峰值:', report['test']['y_e_peak'], ' strong峰值:', report['test']['y_e_peak_strong'])
    print('  60 年倍数处 E 级命中:', [(d['dy'], d['n']) for d in k60_e if d['n']])
    print('  联合 (Δ=60k × x): E 最大命中 =', report['k60_e_max'], '@', report['k60_e_max_at']['dy'], 'x=', report['k60_e_max_at']['argmax'])
    print('  联合 (Δ=60k × x): 全部西汉:', [(d['dy'], d['at_x0'], d['max'], d['argmax']) for d in report['k60_all'] if d['at_x0'] or d['max'] > 60])
    print('  年偏置 top(local):', report['test']['y_all_local'], 'top(strong,Δ≠0):', report['recur_peaks'][:4])
    print('  x 偏置 top(local):', [(c['x'], c['local'], c['strong'], c['n']) for c in sorted(x_all, key=lambda t: -t['local'])[:5]])
    print('E 级逐条：自洽 %d / %d' % (sum(1 for d in diag if d['self_ok']), len(diag)))
    for d in diag:
        print('  ', d['id'], d['era'] + str(d['era_year']), 'Y', d['year'], 'yb', d['eff_year'], d['gz_name'], d['phase'], '自洽' if d['self_ok'] else '不自洽', '最近命中', d['nearest'], '60k命中', d['k60_hits'][:2])
    print('written', OUT)


if __name__ == '__main__':
    main()
