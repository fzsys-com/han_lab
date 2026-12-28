# -*- coding: utf-8 -*-
"""四库全书本（Kanripo）与维基文库本（点校本/百衲本等非四库本）的版本校勘。

产物：
  1. data/output/records_scored.json 增补字段：
       ver      '同' 两者文字一致 / '异' 有文字差异 / '缺' 他本未检得对应文字 / '' 未比对
       ver_diff 差异摘要（如「四库『景』／他本『丙』」）
  2. data/output/collation.json：全卷逐字对校的异文事件（不限天象）
       {auto: [{id, book, juan, cat, siku, wiki, ctx}], stats: {...}}
     （随后运行 tools/z24_collation_build.py 汇总为界面用的 collation.js / collation.csv）

分类：改字 / 改字·违碍避讳（在界面汇总时判出） / 异文 / 他本多字 / 四库脱字 / 字形异体
     （单字替换且两字在 GB2312 可编码性不同，属转录用字差异，不计为篡改）

用法：python tools/ws_build.py && python tools/z24_version.py && python tools/z24_collation_build.py
"""
import difflib, glob, json, os, re, sys, unicodedata
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import z24

OUTDIR = z24.OUT
WSDIR = os.path.join(z24.SOURCES, 'wikisource')

BOOK_T = {'史记': '史記', '汉书': '漢書', '后汉书': '後漢書', '三国志': '三國志', '晋书': '晉書',
          '宋书': '宋書', '南齐书': '南齊書', '梁书': '梁書', '陈书': '陳書', '魏书': '魏書',
          '北齐书': '北齊書', '周书': '周書', '隋书': '隋書', '南史': '南史', '北史': '北史',
          '旧唐书': '舊唐書', '新唐书': '新唐書', '旧五代史': '舊五代史', '新五代史': '新五代史',
          '宋史': '宋史', '辽史': '遼史', '金史': '金史', '元史': '元史', '明史': '明史'}

# 维基文库各书所用底本（据其版式与校勘记；用于文档与界面标注）
WIKI_EDITION = {
    '史记': '维基文库点校本（中华书局点校本系统）',
    '汉书': '维基文库本（中华书局点校本系统）',
    '后汉书': '维基文库本（中华书局点校本系统）',
    '三国志': '维基文库本（中华书局点校本系统）',
    '南齐书': '维基文库本（百衲本＋校勘记）',
    '魏书': '维基文库本',
}
DEFAULT_EDITION = '维基文库本'

_CC = None
_VAR = None


def _cc():
    global _CC, _VAR
    if _CC is None:
        import opencc
        _CC = opencc.OpenCC('t2s')
        _VAR = str.maketrans({
            '徳': '德', '僣': '僭', '巻': '卷', '㑹': '会', '㡬': '几', '兪': '俞', '髙': '高',
            '曺': '曹', '巳': '已', '竝': '并', '彊': '强', '敍': '叙', '讐': '仇', '閒': '间',
            '甞': '尝', '尙': '尚', '嵗': '岁', '冨': '富', '冝': '宜', '寳': '宝', '刼': '劫',
            '鉄': '铁', '鬬': '斗', '卽': '即', '爲': '为', '於': '于', '説': '说', '悦': '说',
        })
    return _CC, _VAR


def han(s):
    """归一化：繁→简 + 异体合并 + 只留汉字。"""
    cc, var = _cc()
    s = cc.convert(s)
    s = re.sub(r'[^\u4e00-\u9fff]', '', s)
    return s.translate(var)


CN = {'零': 0, '〇': 0, '一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9}


def cn2int(s):
    if s.isdigit():
        return int(s)
    total, cur = 0, 0
    for ch in s:
        if ch in CN:
            cur = CN[ch]
        elif ch == '十':
            total += (cur or 1) * 10; cur = 0
        elif ch == '百':
            total += (cur or 1) * 100; cur = 0
    return total + cur


def vkey(num, suf=''):
    return '%d%s' % (num, suf or '')


def siku_volumes(book):
    """把 Kanripo 四库本按卷切分 → {volkey: 清洗文本}。"""
    b = [x for x in z24.BOOKS if x['key'] == book][0]
    fs = sorted(glob.glob(os.path.join(z24.KANRIPO, b['id'] + '-master', '*.txt')))
    alltxt = []
    for f in fs:
        t, _ = z24.clean_with_pages(open(f, encoding='utf-8').read())
        alltxt.append(t)
    full = '\n'.join(alltxt)
    parts = full.split('欽定四庫全書')
    vols = {}
    for p in parts[1:]:
        head = p[:80]
        m = re.search(r'[卷巻]([0-9一二三四五六七八九十百]+)([上中下])?', head)
        if not m:
            continue
        num = cn2int(m.group(1)); suf = m.group(2) or ''
        if num <= 0:
            continue
        k = vkey(num, suf)
        vols[k] = vols.get(k, '') + p
    return vols


def wiki_volumes(book_t):
    w = json.load(open(os.path.join(WSDIR, 'pages_clean.json'), encoding='utf-8'))['plain']
    vols = {}
    for k, v in w.items():
        if not k.startswith(book_t + '/'):
            continue
        seg = k.split('/', 1)[1]
        m = re.match(r'卷([0-9一二三四五六七八九十百]+)(?:之([一二三四五六七八九十]))?([上中下])?$', seg)
        if not m:
            continue
        num = cn2int(m.group(1)); suf = (m.group(3) or '')
        if m.group(2):
            suf = '之' + m.group(2)
        key = vkey(num, suf)
        vols[key] = vols.get(key, '') + v
    return vols


def strip_head(t):
    """去掉卷首『欽定四庫全書…』题名行（不影响正文）。"""
    i = t.find('欽定四庫全書')
    if i >= 0 and i < 10:
        t = t[i + 6:]
    return t


def diff_pair(s_text, w_text, skip_head=140):
    """逐字对齐两卷，返回异文事件 [{cat, siku, wiki, ctx, off}]。"""
    a = han(s_text); b = han(w_text)
    if not a or not b:
        return [], 0
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    ops = sm.get_opcodes()
    events = []
    cur = None
    for tag, i1, i2, j1, j2 in ops:
        if tag == 'equal':
            if cur and j1 - cur['j2'] > 4:
                events.append(cur); cur = None
            continue
        if i1 < skip_head and j1 < skip_head:
            continue  # 卷首题名/篇题差异不算异文
        if cur and i1 - cur['i2'] <= 6 and j1 - cur['j2'] <= 6:
            cur['i2'] = i2; cur['j2'] = j2
        else:
            if cur:
                events.append(cur)
            cur = {'i1': i1, 'i2': i2, 'j1': j1, 'j2': j2}
    if cur:
        events.append(cur)
    out = []
    for e in events:
        s = a[e['i1']:e['i2']]; w = b[e['j1']:e['j2']]
        if not s and not w:
            continue
        if s == w:
            continue
        if not s:
            cat = '他本多字'
        elif not w:
            cat = '四库脱字'
        elif len(s) == 1 and len(w) == 1:
            gs, gw = gb2312(s), gb2312(w)
            cat = '字形异体' if (gs != gw) else '改字'
        else:
            cat = '异文'
        ctx = a[max(0, e['i1'] - 10):e['i2'] + 10]
        out.append({'cat': cat, 'siku': s, 'wiki': w, 'ctx': ctx, 'off': e['i1']})
    return out, len(a)


def process_book(book):
    """返回 (book, [{juan, cat, siku, wiki, ctx}], stats)。"""
    bt = BOOK_T.get(book)
    if not bt:
        return book, [], {}
    try:
        sv = siku_volumes(book); wv = wiki_volumes(bt)
    except Exception as ex:
        return book, [], {'err': str(ex)}
    rows = []
    matched = 0; only_s = 0; only_w = 0
    for k, st in sv.items():
        wt = wv.get(k)
        if wt is None:
            # 上下卷合并/拆分兜底：同号合并
            num = re.match(r'(\d+)', k).group(1)
            cand = [v for kk, v in wv.items() if re.match(r'(\d+)', kk).group(1) == num]
            if cand:
                wt = ''.join(cand)
            else:
                only_s += 1; continue
        if not wt.strip():
            only_s += 1; continue
        matched += 1
        evs, la = diff_pair(strip_head(st), wt)
        for e in evs:
            e['juan'] = k
            rows.append(e)
    for k in wv:
        if k not in sv:
            num = re.match(r'(\d+)', k).group(1)
            if not any(re.match(r'(\d+)', kk).group(1) == num for kk in sv):
                only_w += 1
    return book, rows, {'siku_vols': len(sv), 'wiki_vols': len(wv), 'matched': matched,
                        'siku_only': only_s, 'wiki_only': only_w}


def gb2312(c):
    try:
        c.encode('gb2312'); return True
    except Exception:
        return False


def load_records():
    p = os.path.join(OUTDIR, 'records_scored.json')
    return json.load(open(p, encoding='utf-8'))


def _summ_diff(rec, win):
    sm = difflib.SequenceMatcher(None, rec, win, autojunk=False)
    allops = sm.get_opcodes()
    eq = sum(o[2] - o[1] for o in allops if o[0] == 'equal')
    ops = [o for o in allops if o[0] != 'equal']
    parts = []
    for tag, i1, i2, j1, j2 in ops:
        if tag == 'replace':
            parts.append('四库「%s」→他本「%s」' % (rec[i1:i2], win[j1:j2]))
        elif tag == 'delete':
            parts.append('四库多「%s」' % rec[i1:i2])
        else:
            parts.append('四库少「%s」' % win[j1:j2])
    return eq / max(1, len(rec)), '；'.join(parts[:3])


def compare_records():
    """为每条记录标注他本（维基文库本）文字是否相同 / 有异文 / 未检得。"""
    recs = load_records()
    w = json.load(open(os.path.join(WSDIR, 'pages_clean.json'), encoding='utf-8'))['plain']
    # 按书拼接整书他本文字（汉字归一）
    booktxt = {}
    for book, bt in BOOK_T.items():
        parts = [(k, v) for k, v in w.items() if k.startswith(bt + '/')]
        booktxt[book] = han(''.join(v for _, v in parts))
    stat = {}
    for r in recs:
        b = r.get('book')
        wt = booktxt.get(b, '')
        rec = han(r.get('text') or '')
        r['edition'] = 'Kanripo 本（非四库）' if b == '史记' else '四库全书本'
        r['wiki_edition'] = WIKI_EDITION.get(b, DEFAULT_EDITION)
        if not rec or not wt:
            r['ver'] = ''; r['ver_diff'] = ''
            continue
        if wt.find(rec) >= 0:
            r['ver'] = '同'; r['ver_diff'] = ''
        else:
            best = (0.0, '')
            n = len(rec)
            # 以若干 4 字片段为锚，取他本中相应窗口做局部对齐（容忍异体字与人名改译）
            seeds = []
            step = max(4, n // 12)
            for off in range(0, max(1, n - 4), step):
                seeds.append((off, 4))
            if n <= 8:
                seeds = [(0, n)]
            seen = set()
            for off, ln in seeds:
                seed = rec[off:off + ln]
                if len(seed) < 3 or seed in seen:
                    continue
                seen.add(seed)
                pos = wt.find(seed)
                tries = 0
                while pos >= 0 and tries < 6:
                    tries += 1
                    a0 = max(0, pos - off - 24)
                    win = wt[a0: pos - off + n + 24]
                    ratio, desc = _summ_diff(rec, win)
                    if ratio > best[0]:
                        best = (ratio, desc)
                    if ratio >= 0.95:
                        break
                    pos = wt.find(seed, pos + 1)
                if best[0] >= 0.95:
                    break
            if best[0] >= 0.55:
                r['ver'] = '异'; r['ver_diff'] = best[1]
            else:
                r['ver'] = '缺'; r['ver_diff'] = ''
        st = stat.setdefault(b, {'同': 0, '异': 0, '缺': 0, '': 0})
        st[r['ver']] = st.get(r['ver'], 0) + 1
    p = os.path.join(OUTDIR, 'records_scored.json')
    json.dump(recs, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    with open(os.path.join(OUTDIR, 'records_scored.js'), 'w', encoding='utf-8') as f:
        f.write('window.__RECORDS__=' + json.dumps(recs, ensure_ascii=False) + ';')
    print('records versioned', len(recs), stat, flush=True)
    return stat


def main():
    books = [b['key'] for b in z24.BOOKS]
    tasks = [b for b in books if b in BOOK_T]
    # ---------- 1. 逐卷对校 ----------
    auto = []
    stats = {}
    import time
    t0 = time.time()
    print('collating', len(tasks), 'books ...', flush=True)
    with ProcessPoolExecutor(max_workers=8) as ex:
        for book, rows, st in ex.map(process_book, tasks):
            stats[book] = st
            for r in rows:
                r['book'] = book
            auto.extend(rows)
            print(' ', book, st, 'events', len(rows), round(time.time() - t0), 's', flush=True)
    # 精简事件字段并编号（C00001…），供前端表格使用
    slim = []
    for i, e in enumerate(auto):
        slim.append({'id': 'C%05d' % (i + 1), 'book': e['book'], 'juan': e['juan'],
                     'cat': e['cat'], 'siku': e['siku'], 'wiki': e['wiki'], 'ctx': e['ctx']})
    out = {'auto': slim, 'stats': stats,
           'edition': {b: WIKI_EDITION.get(b, DEFAULT_EDITION) for b in tasks}}
    json.dump(out, open(os.path.join(OUTDIR, 'collation.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    with open(os.path.join(OUTDIR, 'collation.js'), 'w', encoding='utf-8') as f:
        f.write('window.__COLLATION__=' + json.dumps(out, ensure_ascii=False) + ';')
    print('auto events', len(auto), 'total sec', round(time.time() - t0, 1), flush=True)
    compare_records()


if __name__ == '__main__':
    main()
