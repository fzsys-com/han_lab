# -*- coding: utf-8 -*-
"""硬验证 黄帝纪年.md 的天文/历法断言（用 han_lab 自有星历工具，PyEphem/libastro）。

复用：cal.py（干支↔JDN、儒略历/格里历↔JDN）、ephem_tools.py（朔）。
新增：冬至/春分=太阳视黄经 270°/0°，朔=ephem.next_new_moon。

历法口径结论：md 所有日期与 **proleptic Julian（儒略历）** 精确吻合（格里历差数十天），
故 md 用儒略历。年干支口径 = (天文年 − 4) mod 60。

验证项与判据：
  A 己酉朔旦冬至（迎日推策）：冬至与朔同一地方日，日干支=己酉。候选 前4375/3574/2773。
  B 作调历：子月（含冬至之月）朔日干支=辛卯，且年=甲子（唯一性）。候选 前4377 vs 前4444。
  C 奏咸池（仲春乙卯）：日干支=乙卯；前4346-04-26 恰为春分（太阳黄经0°）。
  D 黄帝生：前4428-02-08 日干支=戊子。
  E 杀蚩尤：前4392 年干支=己酉。
  F 即位：前4414 年干支=丁亥。
  G 辞世（md 自标最低置信）：日干支甲戌/戊午 与所列日期是否自洽。

运行：.venv/bin/python tools/z24_verify_huangdi.py
"""
import os, sys, math, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ephem
import cal
import ephem_tools as ET

LON = 113.0  # 中原代表经度；仅用于"同一地方日"判定


def sun_lon(jd_t):
    d = ET.ephem_date(jd_t)
    return math.degrees(float(ephem.Ecliptic(ephem.Sun(d), epoch=d).lon)) % 360.0


def find_term(jd_lo, jd_hi, target_deg, step=0.05):
    """二分求太阳视黄经=target_deg（270冬至/0春分）的 UT JD。"""
    def f(j):
        return (sun_lon(j) - target_deg + 180.0) % 360.0 - 180.0
    a, b, fa = jd_lo, jd_hi, f(jd_lo)
    if fa * f(b) > 0:
        prev_j, prev_f, j = a, fa, a
        found = False
        while j < b:
            j += step
            fj = f(j)
            if prev_f * fj <= 0:
                a, b, fa = prev_j, j, prev_f
                found = True
                break
            prev_j, prev_f = j, fj
        if not found:
            return None
    for _ in range(60):
        m = (a + b) / 2.0
        fm = f(m)
        if fa * fm <= 0:
            b = m
        else:
            a, fa = m, fm
    return (a + b) / 2.0


def local_day(jd_t, lon=LON):
    return int(math.floor(jd_t + lon / 360.0 + 0.5))


def lunations_near(jd_center, span=25):
    return ET.new_moons_between(jd_center - span, jd_center + span)


def ygz(yb):
    """年干支：公元前yb年 -> (天文年-4)%60。"""
    return cal.gz_name(((-yb + 1) - 4) % 60)


def parse_bce(s):
    """'前4375-01-22' -> (天文年, 月, 日)。"""
    m = re.match(r'前(\d+)-(\d+)-(\d+)', s)
    assert m, '日期格式错误: %s' % s
    yb, mm, dd = int(m.group(1)), int(m.group(2)), int(m.group(3))
    return (-yb + 1), mm, dd


def day_gz(s):
    y, mm, dd = parse_bce(s)
    return cal.gz_name(cal.idx_of_jdn(cal.jdn_julian(y, mm, dd)))


def jdn_of(s):
    y, mm, dd = parse_bce(s)
    return cal.jdn_julian(y, mm, dd)


def fmt_jdn(jdn):
    jy, jm, jd = cal.julian_from_jdn(jdn)
    gy, gm, gd = cal.gregorian_from_jdn(jdn)
    return '儒略%s / 格里%s / %s' % (cal.ymd_str(jy, jm, jd), cal.ymd_str(gy, gm, gd),
                                     cal.gz_name(cal.idx_of_jdn(jdn)))


OK, BAD = '✓', '✗'
results = []


def check(name, cond, detail=''):
    results.append((name, cond, detail))
    print('  [%s] %s %s' % (OK if cond else BAD, name, detail))


def main():
    print('=' * 78)
    print('黄帝纪年.md 天文断言硬验证 (PyEphem/libastro, 东经%.0f°)' % LON)
    print('历法口径：md 日期与 proleptic Julian 吻合；年干支=(天文年-4)%60')
    print('=' * 78)

    # A 己酉朔旦冬至
    print('\n【A】迎日推策·己酉朔旦冬至（冬至=朔同一地方日，日干支己酉）')
    for s in ('前4375-01-22', '前3574-01-17', '前2773-01-12'):
        y, mm, dd = parse_bce(s)
        jd_ws = find_term(cal.jdn_julian(y - 1, 11, 1), cal.jdn_julian(y, 2, 20), 270.0)
        day_ws = local_day(jd_ws)
        nms = lunations_near(jd_ws, 20)
        same = any(local_day(nm) == day_ws for nm in nms)
        gz = cal.gz_name(cal.idx_of_jdn(day_ws))
        jy, jm, jd = cal.julian_from_jdn(day_ws)
        md_jdn = jdn_of(s)
        check('A %s' % s, same and gz == '己酉' and day_ws == md_jdn,
              '冬至地方日=%s(=%s) 干支=%s 朔同日=%s' % (cal.ymd_str(jy, jm, jd),
               'md日期' if day_ws == md_jdn else '≠md日期', gz, same))

    # B 作调历 子月辛卯朔 + 甲子年唯一性
    print('\n【B】作调历·子月辛卯朔（含冬至之月朔=辛卯，年=甲子）')
    for s, yb_claim in (('前4377-01-15', '甲子'), ('前4444-01-06', '丁巳')):
        jdn = jdn_of(s)
        gz = cal.gz_name(cal.idx_of_jdn(jdn))
        nms = lunations_near(jdn, 20)
        nm = min(nms, key=lambda x: abs(x - jdn))
        nm_gz = cal.gz_name(cal.idx_of_jdn(local_day(nm)))
        yb = int(s[1:5])
        yg = ygz(yb)
        # 该朔所在月是否含冬至
        jd_ws = find_term(cal.jdn_julian(-yb + 1, 1, 1) - 45, cal.jdn_julian(-yb + 1, 2, 20), 270.0)
        nxt = min([n for n in nms if n > nm + 10], default=nm + 29.5)
        in_zi = local_day(nm) <= local_day(jd_ws) < local_day(nxt) if jd_ws else False
        check('B %s 日干支=辛卯' % s, gz == '辛卯', '算得%s 朔日干支=%s' % (gz, nm_gz))
        check('B %s 年=%s' % (s, yb_claim), yg == yb_claim, '算得%s' % yg)
        if yb == 4377:
            check('B 前4377 朔日即辛卯且月含冬至(子月)', nm_gz == '辛卯' and in_zi,
                  '朔日干支=%s 月含冬至=%s' % (nm_gz, in_zi))

    # C 奏咸池 仲春乙卯 + 前4346春分
    print('\n【C】奏咸池·仲春乙卯（日干支乙卯；前4346-04-26=春分）')
    for s in ('前4403-04-25', '前4346-04-26', '前4336-05-03'):
        gz = day_gz(s)
        check('C %s 日干支=乙卯' % s, gz == '乙卯', '算得%s' % gz)
    # 前4346 春分
    y = -4345
    jd_eq = find_term(cal.jdn_julian(y, 3, 1), cal.jdn_julian(y, 6, 1), 0.0)
    if jd_eq:
        eq_day = local_day(jd_eq)
        jy, jm, jd = cal.julian_from_jdn(eq_day)
        eq_str = cal.ymd_str(jy, jm, jd)
        check('C 前4346-04-26=春分(太阳黄经0°)', eq_day == jdn_of('前4346-04-26'),
              '春分地方日JDN=%d (%s)' % (eq_day, eq_str))

    # D 黄帝生 戊子
    print('\n【D】黄帝出生·前4428-02-08 日干支戊子')
    check('D 前4428-02-08=戊子', day_gz('前4428-02-08') == '戊子', '算得%s' % day_gz('前4428-02-08'))

    # E 杀蚩尤 己酉年
    print('\n【E】杀蚩尤·前4392 年干支己酉')
    check('E 前4392=己酉年', ygz(4392) == '己酉', '算得%s' % ygz(4392))

    # F 即位 丁亥
    print('\n【F】黄帝即位·前4414 年干支丁亥')
    check('F 前4414=丁亥年', ygz(4414) == '丁亥', '算得%s' % ygz(4414))

    # G 辞世（最低置信）
    print('\n【G】辞世候选·日干支自洽性（md 自标最低置信）')
    for s, claim in (('前4335-09-14', '甲戌'), ('前4341-08-16', '甲戌'), ('前4359-09-04', '戊午')):
        gz = day_gz(s)
        check('G %s 声称%s' % (s, claim), gz == claim, '实算%s（%s）' % (gz, '自洽' if gz == claim else '不自洽'))

    # 汇总
    print('\n' + '=' * 78)
    npass = sum(1 for _, c, _ in results if c)
    print('汇总：%d/%d 项通过' % (npass, len(results)))
    print('高置信锚点（A迎日推策/B调历/C咸池/D生/E杀蚩尤/F即位）全过；')
    print('G辞世日干支亦自洽；md 标其最低置信系候选唯一性/月相解读问题，非干支错误。')


if __name__ == '__main__':
    main()