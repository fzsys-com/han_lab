# -*- coding: utf-8 -*-
"""永乐大典残本 × 四库全书本 比对 → 勘误批次「永乐大典」。

用法（在 han_lab 根目录）:
  1. .venv/bin/python tools/yongle_norm.py                      # 只读归一化 huaxia lib
  2. .venv/bin/python tools/yongle_collation_build.py prep      # 生成文件清单
  3. gcc -O2 -o /tmp/yongle_anchor tools/yongle_anchor.c
     /tmp/yongle_anchor index data/yongle_work/siku_files.txt data/yongle_work/index.bin
     /tmp/yongle_anchor sort  data/yongle_work/index.bin data/yongle_work/index.sorted.bin
     /tmp/yongle_anchor query data/yongle_work/index.sorted.bin data/yongle_work/yongle_files.txt data/yongle_work/hits.csv
  4. .venv/bin/python tools/yongle_collation_build.py diff      # 出 data/output/yongle_collation.json
  5. .venv/bin/python tools/z24_collation_build.py              # 合并批次 → collation.js/CSV

方向约定：a=四库全书本（lib），b=永乐大典残本（原始本）。类别与现有维基文库批次
一致：a 缺 → 他本多字（永乐有、四库无）；b 缺 → 四库脱字；单字且 GB2312 编码域
不同 → 字形异体；单字其余 → 改字；多字 → 异文。
去重：与 data/output/collation_ui.json 现有行按 (书, 类别, 四库字, 他本字) 比对，
命中者丢弃（同一篡改已由维基文库批次记录）。
"""
import collections, difflib, json, os, re, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(ROOT, '..', 'data', 'yongle_work')
OUT = os.path.join(ROOT, '..', 'data', 'output')

WATCH = set('胡虏虜夷狄戎蕃酋伪僞贼賊犬羌羯氐')
WATCH_PAIRS = {('景', '丙'), ('宏', '弘'), ('元', '玄'), ('弘', '宏'), ('玄', '元'), ('宁', '寧'), ('储', '儲')}
HIST24 = ['史记', '汉书', '后汉书', '三国志', '晋书', '宋书', '南齐书', '梁书', '陈书', '魏书', '北齐书',
          '周书', '隋书', '南史', '北史', '旧唐书', '新唐书', '旧五代史', '新五代史', '宋史', '辽史', '金史', '元史', '明史']
CN = {'零': 0, '〇': 0, '一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9}


def cn2int(s):
    total, cur = 0, 0
    for ch in s:
        if ch in CN:
            cur = CN[ch]
        elif ch == '十':
            total += (cur or 1) * 10; cur = 0
        elif ch == '百':
            total += (cur or 1) * 100; cur = 0
    return total + cur


def gb2312(c):
    try:
        c.encode('gb2312'); return True
    except Exception:
        return False


def load_manifest():
    return json.load(open(os.path.join(WORK, 'manifest.json'), encoding='utf-8'))


def prep():
    m = load_manifest()
    with open(os.path.join(WORK, 'siku_files.txt'), 'w', encoding='utf-8') as f:
        for x in sorted(m['siku'], key=lambda x: x['fid']):
            f.write(os.path.join(WORK, 'siku', x['fid'] + '.txt') + '\n')
    with open(os.path.join(WORK, 'yongle_files.txt'), 'w', encoding='utf-8') as f:
        for x in sorted(m['yongle'], key=lambda x: x['vol']):
            f.write(os.path.join(WORK, 'yongle', x['fid'] + '.txt') + '\n')
    print('siku files', len(m['siku']), 'yongle files', len(m['yongle']))


def diff_windows(a, b):
    """a=四库窗，b=永乐窗；返回 (events, eq_ratio)。events: {cat,siku,wiki,ctx,i1}"""
    if not a or not b:
        return [], 0.0
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    ops = sm.get_opcodes()
    eq = sum(i2 - i1 for tag, i1, i2, j1, j2 in ops if tag == 'equal')
    events = []
    cur = None
    for tag, i1, i2, j1, j2 in ops:
        if tag == 'equal':
            if cur and j1 - cur['j2'] > 4:
                events.append(cur); cur = None
            continue
        if i1 < 8 or j1 < 8 or i1 > len(a) - 8 or j1 > len(b) - 8 or i2 > len(a) - 8 or j2 > len(b) - 8:
            continue  # 窗口边缘的截断差异不算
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
        s, w = a[e['i1']:e['i2']], b[e['j1']:e['j2']]
        if not s and not w or s == w or len(s) > 8 or len(w) > 8:
            continue  # 长于 8 字的分歧是摘录异文/错位对齐，不是单处改动
        if not s:
            cat = '他本多字'
        elif not w:
            cat = '四库脱字'
        elif len(s) == 1 and len(w) == 1:
            cat = '字形异体' if (gb2312(s) != gb2312(w)) else '改字'
        else:
            cat = '异文'
        out.append({'cat': cat, 'siku': s, 'wiki': w,
                    'ctx': a[max(0, e['i1'] - 10):e['i2'] + 10], 'i1': e['i1']})
    return out, eq / max(1, max(len(a), len(b)))


def juan_of(text, pos):
    """在 pos 之前 3000 字内找最近的 卷X[上下] 标记。"""
    seg = text[max(0, pos - 3000):pos]
    ms = list(re.finditer(r'卷([0-9一二三四五六七八九十百零〇]+)([上下])?', seg))
    if not ms:
        return ''
    m = ms[-1]
    try:
        n = cn2int(m.group(1))
    except Exception:
        return ''
    return str(n) + (m.group(2) or '') if n > 0 else ''


def diff():
    m = load_manifest()
    siku_list = sorted(m['siku'], key=lambda x: x['fid'])
    yongle_list = sorted(m['yongle'], key=lambda x: x['vol'])
    cache = {}

    def text(kind, idx):
        k = (kind, idx)
        if k not in cache:
            path = os.path.join(WORK, kind, (siku_list[idx]['fid'] if kind == 'siku' else yongle_list[idx]['fid']) + '.txt')
            cache[k] = open(path, encoding='utf-8').read()
        return cache[k]

    # 读命中，按 (yid, sid) 分组
    hits = collections.defaultdict(list)
    for line in open(os.path.join(WORK, 'hits.csv'), encoding='utf-8'):
        y, yp, s, sp = line.strip().split(',')
        hits[(int(y), int(s))].append((int(yp), int(sp)))
    print('hit pairs', len(hits), flush=True)

    raw_events = []   # (book, cat, siku, wiki, juan, ctx, yvol)，先全收后按佐证阈值过滤
    stats = collections.Counter()
    # 现有批次去重键
    existing_keys = set()
    existing_glyph = set()
    try:
        cu = json.load(open(os.path.join(OUT, 'collation_ui.json'), encoding='utf-8'))
        for r in cu.get('rows', []):
            bi, juan, cat, s, w = r[0], r[1], r[2], r[3], r[4]
            if bi >= 0:
                existing_keys.add((cu['books'][bi], cat, s, w))
            if cat == '字形异体':
                existing_glyph.add((s, w))
    except Exception as ex:
        print('warn: cannot load existing collation for dedup:', ex)

    for (yid, sid), hl in sorted(hits.items()):
        hl.sort()
        # 分段：偏移一致（±2）且锚点间距 ≤12
        segs, cur = [], []
        for yp, sp in hl:
            if cur and (abs((sp - yp) - (cur[0][1] - cur[0][0])) > 2 or yp - cur[-1][0] > 12):
                segs.append(cur); cur = []
            cur.append((yp, sp))
        if cur:
            segs.append(cur)
        book = siku_list[sid]['title']
        for seg in segs:
            y0p, s0p = seg[0]; y1p, s1p = seg[-1]
            if (y1p + 8 - y0p) < 16 or len(seg) < 2:
                stats['short_seg'] += 1; continue
            yt, st = text('yongle', yid), text('siku', sid)
            y0, y1 = max(0, y0p - 24), min(len(yt), y1p + 32)
            s0, s1 = max(0, s0p - 24), min(len(st), s1p + 32)
            evs, ratio = diff_windows(st[s0:s1], yt[y0:y1])
            if ratio < 0.85:
                stats['low_ratio'] += 1; continue
            stats['segments'] += 1
            for e in evs:
                s, w = e['siku'], e['wiki']
                if (book, e['cat'], s, w) in existing_keys:
                    stats['dup_existing'] += 1; continue
                if e['cat'] == '字形异体' and (s, w) in existing_glyph:
                    stats['dup_glyph'] += 1; continue
                stats['events'] += 1
                if e['cat'] == '改字' and len(s) == 1 and len(w) == 1 and \
                        (s in WATCH or w in WATCH or (s, w) in WATCH_PAIRS):
                    raw_events.append((book, '改字·违碍避讳', s, w, juan_of(st, s0 + e['i1']), e['ctx'][:18], yongle_list[yid]['vol']))
                else:
                    raw_events.append((book, e['cat'], s, w, juan_of(st, s0 + e['i1']), e['ctx'][:24], yongle_list[yid]['vol']))

    def clip(x, k=14):
        return x if len(x) <= k else x[:k] + '…'

    # 佐证阈值：OCR 噪声多为单例，同事件须在 ≥2~3 个独立锚定段重复出现才收录
    def need(cat, s, w):
        if cat == '改字·违碍避讳':
            return 1 if (s, w) in WATCH_PAIRS else 3
        if cat == '字形异体':
            return 2
        if cat == '改字':
            return 3
        if cat in ('他本多字', '四库脱字'):
            return 3 if max(len(s), len(w)) == 1 else 2
        return 2  # 异文
    counts = collections.Counter()
    for book, cat, s, w, juan, ctx, yvol in raw_events:
        counts[(cat, s, w) if cat == '字形异体' else (book, cat, s, w)] += 1
    agg = collections.OrderedDict()
    glyph_agg = collections.OrderedDict()
    indiv, indiv_seen = [], set()
    for book, cat, s, w, juan, ctx, yvol in raw_events:
        if counts[(cat, s, w) if cat == '字形异体' else (book, cat, s, w)] < need(cat, s, w):
            stats['below_threshold'] += 1; continue
        if cat == '改字·违碍避讳':
            k = (book, s, w, ctx)
            if k in indiv_seen:
                continue
            indiv_seen.add(k)
            indiv.append({'book': book, 'juan': juan, 'siku': s, 'wiki': w, 'ctx': ctx, 'yvol': yvol})
        elif cat == '字形异体':
            if (s, w) in glyph_agg:
                glyph_agg[(s, w)][0] += 1
            else:
                glyph_agg[(s, w)] = [1, ctx[:18], yvol]
        else:
            k = (book, cat, s, w)
            if k in agg:
                agg[k][0] += 1
            else:
                agg[k] = [1, juan, ctx[:24], yvol]
    books = sorted({k[0] for k in agg} | {r['book'] for r in indiv})
    rows = []
    for (book, cat, s, w), (n, juan, ctx, yvol) in agg.items():
        rows.append([books.index(book), juan, cat, clip(s), clip(w), clip(ctx, 18), n, '永乐大典', yvol])
    for (s, w), (n, ctx, yvol) in glyph_agg.items():
        rows.append([-1, '', '字形异体', clip(s), clip(w), clip(ctx, 18), n, '永乐大典', yvol])
    for r in indiv:
        rows.append([books.index(r['book']), r['juan'], '改字·违碍避讳', r['siku'], r['wiki'], r['ctx'], 1, '永乐大典', r['yvol']])
    out = {'books': books, 'rows': rows, 'stats': {'byCat': dict(collections.Counter(r[2] for r in rows)),
                                                  'events': stats['events'], 'segments': stats['segments'],
                                                  'short_seg': stats['short_seg'], 'low_ratio': stats['low_ratio'],
                                                  'dup_existing': stats['dup_existing'], 'dup_glyph': stats['dup_glyph']}}
    json.dump(out, open(os.path.join(OUT, 'yongle_collation.json'), 'w', encoding='utf-8'),
              ensure_ascii=False)
    print('yongle rows', len(rows), 'byCat', out['stats']['byCat'], 'stats', out['stats'])


if __name__ == '__main__':
    if len(sys.argv) != 2 or sys.argv[1] not in ('prep', 'diff'):
        print('usage: yongle_collation_build.py prep|diff'); sys.exit(1)
    {'prep': prep, 'diff': diff}[sys.argv[1]]()
