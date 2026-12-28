# -*- coding: utf-8 -*-
"""把 collation.json（逐字校勘事件）整理成 WebUI 用的紧凑数据 collation.js + CSV。

规则：
  · 字形异体（四库转录用字差异）：按字对全库汇总为一条（次数）；
  · 改字中属于违碍/避讳者（胡虏夷狄戎蕃酋伪贼，或 景/丙、宏/弘、元/玄 等讳改）：逐条保留并单独归类；
  · 其余改字、异文、他本多字、四库脱字：按（史书 + 类别 + 四库文字 + 他本文字）汇总，记次数与首见卷、上下文；
  · 公开识别记录见 data/collation_public.json，逐条并入。
"""
import collections, csv, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import z24

OUT = z24.OUT
BOOKS = ['史记','汉书','后汉书','三国志','晋书','宋书','南齐书','梁书','陈书','魏书','北齐书','周书','隋书','南史','北史',
         '旧唐书','新唐书','旧五代史','新五代史','宋史','辽史','金史','元史','明史']
WATCH = set('胡虏虜夷狄戎蕃酋伪僞贼賊犬羌羯氐')
WATCH_PAIRS = {('景', '丙'), ('宏', '弘'), ('元', '玄'), ('弘', '宏'), ('玄', '元'), ('宁', '寧'), ('储', '儲')}


def write_ui(rows, books_all, pubrows, stats, total):
    catcnt = collections.Counter(r[2] for r in rows)
    st = dict(stats)
    st.update({'byCat': dict(catcnt), 'autoRows': len(rows), 'pub': len(pubrows)})
    out = {'books': books_all, 'batches': ['维基文库', '永乐大典'],
           'cats': ['改字', '改字·违碍避讳', '异文', '他本多字', '四库脱字', '字形异体'],
           'total': total, 'rows': rows, 'pub': pubrows, 'stats': st}
    json.dump(out, open(os.path.join(OUT, 'collation_ui.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    with open(os.path.join(OUT, 'collation.js'), 'w', encoding='utf-8') as f:
        f.write('window.__COLLATION__=' + json.dumps(out, ensure_ascii=False) + ';')
    with open(os.path.join(OUT, 'collation.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        wtr = csv.writer(f)
        wtr.writerow(['编号', '史书', '首见卷', '类别', '四库全书本', '他本', '上下文', '出现次数', '批次'])
        for i, r in enumerate(rows):
            bi, juan, cat, s, w, ctx, n, batch = r
            wtr.writerow(['C%05d' % (i + 1), '（各书通用）' if bi < 0 else books_all[bi], juan, cat, s, w, ctx, n, batch])
        for p in pubrows:
            wtr.writerow([p['id'], p['book'], p['juan'], p['cat'], p['siku'], p['wiki'], p['note'], '1', p.get('batch', '维基文库')])
    print('auto rows', len(rows), 'cats', dict(catcnt), 'pub', len(pubrows))
    print('js MB', round(os.path.getsize(os.path.join(OUT, 'collation.js')) / 1e6, 2))


def main():
    cj_path = os.path.join(OUT, 'collation.json')
    pub = json.load(open(os.path.join(z24.DATA, 'collation_public.json'), encoding='utf-8'))['records']
    pubrows = []
    for p in pub:
        pubrows.append({'id': p['id'], 'book': p['book'], 'juan': p['juan'], 'cat': p['cat'],
                        'siku': p['siku'], 'wiki': p['other'], 'note': p['note'], 'src': p['src'], 'batch': '维基文库'})
    if not os.path.exists(cj_path):
        # 回退：collation.json 是 z24_version.py 的中间产物（会一并覆写 records_scored，
        # 故此处不重跑）；直接复用现有 collation_ui.json 的已聚合行，合并永乐批次。
        prev = json.load(open(os.path.join(OUT, 'collation_ui.json'), encoding='utf-8'))
        rows = [list(r) + (['维基文库'] if len(r) == 7 else []) for r in prev['rows']]
        books_all = list(prev['books'])
        yp = os.path.join(OUT, 'yongle_collation.json')
        if os.path.exists(yp):
            yc = json.load(open(yp, encoding='utf-8'))
            for b in yc.get('books', []):
                if b not in books_all:
                    books_all.append(b)
            for r in yc.get('rows', []):
                bi = r[0]
                rows.append([books_all.index(yc['books'][bi]) if bi >= 0 else -1, r[1], r[2], r[3], r[4], r[5], r[6], '永乐大典'])
            print('yongle rows merged (fallback)', len(yc.get('rows', [])), 'yongle books', len(yc.get('books', [])))
        write_ui(rows, books_all, pubrows, prev.get('stats', {}), prev.get('total', 0))
        return
    cj = json.load(open(cj_path, encoding='utf-8'))
    auto = cj['auto']
    rows = []
    agg = collections.OrderedDict()   # (bi, cat, siku, wiki) -> [n, juan, ctx]
    for e in auto:
        cat, s, w, book, juan, ctx = e['cat'], e['siku'], e['wiki'], e['book'], e['juan'], e['ctx']
        if book not in BOOKS:
            continue
        bi = BOOKS.index(book)
        if cat == '字形异体':
            key = (0, '字形异体', s, w)
        elif cat == '改字' and len(s) == 1 and len(w) == 1 and (s in WATCH or w in WATCH or (s, w) in WATCH_PAIRS):
            rows.append([bi, juan, '改字·违碍避讳', s, w, ctx[:18], 1, '维基文库'])
            continue
        else:
            key = (bi, cat, s, w)
        if key in agg:
            agg[key][0] += 1
            if key[2] == '' or key[1] == '字形异体':
                pass
        else:
            agg[key] = [1, juan, ctx[:24]]
    def clip(x, k=14):
        return x if len(x) <= k else x[:k] + '…'
    for (bi, cat, s, w), (n, juan, ctx) in agg.items():
        rows.append([bi if bi > 0 else -1, juan if bi > 0 else '', cat, clip(s), clip(w), clip(ctx, 18), n, '维基文库'])
    books_all = list(BOOKS)
    yp = os.path.join(OUT, 'yongle_collation.json')
    if os.path.exists(yp):
        yc = json.load(open(yp, encoding='utf-8'))
        for b in yc.get('books', []):
            if b not in books_all:
                books_all.append(b)
        for r in yc.get('rows', []):
            bi = r[0]
            rows.append([books_all.index(yc['books'][bi]) if bi >= 0 else -1, r[1], r[2], r[3], r[4], r[5], r[6], '永乐大典'])
        print('yongle rows merged', len(yc.get('rows', [])), 'yongle books', len(yc.get('books', [])))
    write_ui(rows, books_all, pubrows,
             {'rawCat': dict(collections.Counter(e['cat'] for e in auto)),
              'bookStats': cj.get('stats', {}), 'edition': cj.get('edition', {})},
             len(auto))


if __name__ == '__main__':
    main()
