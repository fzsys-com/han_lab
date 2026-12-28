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


def main():
    cj = json.load(open(os.path.join(OUT, 'collation.json'), encoding='utf-8'))
    auto = cj['auto']
    pub = json.load(open(os.path.join(z24.DATA, 'collation_public.json'), encoding='utf-8'))['records']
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
            rows.append([bi, juan, '改字·违碍避讳', s, w, ctx[:18], 1])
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
        rows.append([bi if bi > 0 else -1, juan if bi > 0 else '', cat, clip(s), clip(w), clip(ctx, 18), n])
    # 公开记录
    pubrows = []
    for p in pub:
        pubrows.append({'id': p['id'], 'book': p['book'], 'juan': p['juan'], 'cat': p['cat'],
                        'siku': p['siku'], 'wiki': p['other'], 'note': p['note'], 'src': p['src']})
    catcnt = collections.Counter(r[2] for r in rows)
    total = len(auto)
    out = {'books': BOOKS, 'cats': ['改字', '改字·违碍避讳', '异文', '他本多字', '四库脱字', '字形异体'],
           'total': total, 'rows': rows, 'pub': pubrows,
           'stats': {'byCat': dict(catcnt), 'rawCat': dict(collections.Counter(e['cat'] for e in auto)),
                     'autoRows': len(rows), 'pub': len(pubrows),
                     'bookStats': cj.get('stats', {}),
                     'edition': cj.get('edition', {})}}
    json.dump(out, open(os.path.join(OUT, 'collation_ui.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    with open(os.path.join(OUT, 'collation.js'), 'w', encoding='utf-8') as f:
        f.write('window.__COLLATION__=' + json.dumps(out, ensure_ascii=False) + ';')
    # CSV（汇总行）
    with open(os.path.join(OUT, 'collation.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        wtr = csv.writer(f)
        wtr.writerow(['编号', '史书', '首见卷', '类别', '四库全书本', '他本', '上下文', '出现次数'])
        for i, r in enumerate(rows):
            bi, juan, cat, s, w, ctx, n = r
            wtr.writerow(['C%05d' % (i + 1), '（各书通用）' if bi < 0 else BOOKS[bi], juan, cat, s, w, ctx, n])
        for p in pubrows:
            wtr.writerow([p['id'], p['book'], p['juan'], p['cat'], p['siku'], p['wiki'], p['note'], '1'])
    print('auto raw', total, 'rawCat', out['stats']['rawCat'])
    print('auto rows', len(rows), 'cats', dict(catcnt), 'pub', len(pubrows))
    print('js MB', round(os.path.getsize(os.path.join(OUT, 'collation.js')) / 1e6, 2))


if __name__ == '__main__':
    main()
