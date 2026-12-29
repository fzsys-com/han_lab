# -*- coding: utf-8 -*-
"""从二十四史编年部分（本纪/世家/表）抽取带时间记载的历史事件。

口径：
  * 只取纪传体编年骨架：本纪、世家、表（三国志国志前 4 卷按本纪）；
    列传（人物小传）与志（跨朝引文汇编）不取，避免重复计数与引文污染。
  * 以年号状态机（复用 z24_extract 的纪年推进规则）定年；每句若含
    年号/年/月锚点即为一条事件，事件文本取该句原文。
  * 同一日期（年+月+干支日，或年+月）且文本 2-gram 相似度 ≥0.30 的
    跨书记载合并为互证组（各书保留独立行，corr_books 互指）；
    纪年不同的记载不合并——视为独立记录并标记 conflict（疑似同事件纪年冲突）。
  * 事件类型按关键词启发式分类（军事/政治/外交/灾异/天文/经济/文化/社会/其他）。

产物：
  * data/output/events.json          全量对象（归档用，不上线）
  * data/output/events_index.js      分片索引（window.__EVENTS_INDEX__）
  * data/output/events/<shard>.js    按朝代分片的紧凑元组数组（window.__EVENTS_<ID>__）

用法: .venv/bin/python tools/z24_events.py [--books 汉书,后汉书] [--dry]
"""
import os, re, sys, json, bisect, collections, hashlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import z24, z24_extract as ZX, emperors

OUT = os.path.join(z24.OUT, 'events.json')
SHARD_DIR = os.path.join(z24.OUT, 'events')

# 朝代分片：(id, 标签, dynd 列表)；dyn 为 None 落 'undated'
SHARDS = [
    ('early',    '上古·夏·春秋', ['SHANGGU', 'XIA', 'CHUNQIU']),
    ('zhanguo',  '战国·秦',       ['ZHANGUO', 'QIN']),
    ('xihan',    '西汉·新·更始',  ['XI_HAN', 'XIN', 'GENG_SH']),
    ('donghan',  '东汉',          ['DONG_HAN']),
    ('sanguo',   '三国',          ['SAN_GUO_WEI', 'SAN_GUO_SHU', 'SAN_GUO_WU']),
    ('xijin',    '西晋',          ['XI_JIN']),
    ('nanchang', '东晋·南朝',     ['DONG_JIN', 'LIU_SONG', 'NAN_QI', 'NAN_LIANG', 'CHEN']),
    ('beichao',  '北朝',          ['BEI_WEI', 'DONG_WEI', 'XI_WEI', 'BEI_QI', 'BEI_ZHOU']),
    ('sui',      '隋',            ['SUI']),
    ('tang',     '唐·武周',       ['TANG', 'WU_ZHOU']),
    ('wudai',    '五代',          ['HOU_LIANG', 'HOU_TANG', 'HOU_JIN', 'HOU_HAN', 'HOU_ZHOU']),
    ('song',     '宋',            ['SONG']),
    ('liaojin',  '辽·金',         ['LIAO', 'JIN_DYNASTY', 'XI_XIA']),
    ('yuan',     '元',            ['YUAN']),
    ('ming',     '明',            ['MING']),
    ('undated',  '无纪年·其他',   []),
]
SHARD_OF = {}
for _sid, _lab, _ds in SHARDS:
    for _d in _ds:
        SHARD_OF[_d] = _sid

# 《史记》本纪无年号纪年：按篇题给早期帝纪定初始年（其余本纪/世家/表不定年）
SHIJI_SEED = {
    '高祖本纪': ('高帝', z24.HAN_EARLY['高帝'], 'XI_HAN'),
    '孝惠本纪': ('惠帝', z24.HAN_EARLY['惠帝'], 'XI_HAN'),
    '吕太后本纪': ('高后', z24.HAN_EARLY['高后'], 'XI_HAN'),
    '孝文本纪': ('文帝', z24.HAN_EARLY['文帝'], 'XI_HAN'),
    '孝景本纪': ('景帝', z24.HAN_EARLY['景帝'], 'XI_HAN'),
}
CAT_RULES = [
    ('军事', ['战', '伐', '征', '攻', '围', '围', '败', '胜', '降', '叛', '反', '入寇', '讨', '灭', '斩', '诛', '杀', '兵', '军', '阵', '和亲', '拒', '守城', '攻陷', '克', '俘', '戍', '边']),
    ('灾异', ['地震', '水灾', '旱', '蝗', '疫', '瘟', '饥', '霜', '雪', '风', '雨', '雹', '火灾', '谣言', '祥瑞', '灾异', '大水', '大旱', '水溢', '饥馑', '疾病', '瘟疫', '地震', '地动', '霜雪', '洪水', '大风', '大雨', '蝗虫', '虫灾']),
    ('天文', ['日食', '日蚀', '月食', '月蚀', '彗星', '客星', '流星', '五星', '日有食之', '月有食之', '星孛', '星见', '星晦', '天象', '晦', '朔', '望', '蚀', '彗出', '客星', '流星']),
    ('外交', ['使', '遣使', '来朝', '和亲', '通好', '盟', '互市', '聘', '入贡', '朝觐', '朝见', '归降', '讲和', '结盟', '遣使', '使者', '贡']),
    ('政治', ['即位', '即皇帝位', '禅让', '废', '立', '诏', '下诏', '任命', '拜', '迁', '封', '赐', '改年号', '改元', '迁都', '册立', '太子', '即位', '登基', '称帝', '称王', '立为', '废黜', '尊为', '奉为', '嗣位']),
    ('经济', ['赋', '税', '钱', '谷', '市', '商', '赊', '借贷', '铸钱', '关市', '盐', '铁', '市易', '市价', '商贾', '交易', '赋税', '钱谷', '收入', '岁入', '赊贷', '借贷', '市价']),
    ('文化', ['修', '编', '撰', '著', '礼', '乐', '学校', '科举', '考试', '律', '法', '诏令', '典籍', '图书', '校勘', '修史', '编纂', '著书', '学校', '太学', '博士', '经学', '博士']),
    ('社会', ['暴乱', '起义', '盗', '贼', '焚', '杀人', '饥荒', '流民', '迁徙', '人口', '叛乱', '盗贼', '起义', '叛乱', '暴动', '迁徙', '流民', '饥荒', '社会', '民变', '起兵']),
]
CATS = [c for c, _ in CAT_RULES] + ['其他']


def classify_cat(norm_text):
    # 段首锚点（X月/X年…）自带「月/日」等字，不计入分类扫描
    body = norm_text[10:] if len(norm_text) > 10 else norm_text
    for cat, kws in CAT_RULES:
        for kw in kws:
            if kw in body:
                return cat
    return '其他'


def parse_juan_events(book, fname, juan, kind, carry=None):
    raw = open(fname, encoding='utf-8', errors='replace').read()
    txt_orig, marks = z24.clean_with_pages(raw)
    txt = z24.norm(txt_orig)
    mark_pos = [p for p, _ in marks]
    head = z24.juan_head(fname)
    juan_title = '·'.join(x for x in head[:7] if x)[:70].replace('¶', '')
    is_shiji = book['key'] == '史记'
    allow = set(z24.DYN_LABEL.keys()) | {'CHUNQIU'} if is_shiji else set(book['dyns'])
    era_table = z24.era_table()
    era_names = [n for n, v in era_table.items() if any(c[2] in allow for c in v)]
    pat_era, pat_bare, pat_month, _pe, _pm, _ev = ZX.build_patterns(era_names)

    state = dict(era=None, era_start=None, era_end=None, dynd=None, year=None,
                 era_year=None, month=None, leap=False, year_src=None)

    # 史记：按篇题切章，章节变化时重置纪年种子
    shiji_heads = []
    if is_shiji:
        for _m in re.finditer('《([^》]{1,16})》', txt):
            if re.search('本纪|本紀|年表|世家', _nm := _m.group(1)):
                shiji_heads.append((_m.start(), _nm))

    def shiji_chapter(pos):
        ch = None
        for p, nm in shiji_heads:
            if p <= pos:
                ch = nm
            else:
                break
        return ch

    def apply_seed(ch):
        nonlocal state
        seed = next((v for k, v in SHIJI_SEED.items() if ch and k in ch), None)
        if seed:
            era, start, dynd = seed
            state.update(era=era, era_start=start, era_end=start + 8, dynd=dynd,
                         year=None, era_year=None, month=None, leap=False, year_src='seed')
        else:
            state.update(era=None, era_start=None, era_end=None, dynd=None,
                         year=None, era_year=None, month=None, leap=False, year_src=None)

    if is_shiji:
        apply_seed(shiji_heads[0][1] if shiji_heads else None)
    else:
        # 按卷题定种子（如「惠帝紀」→ 惠帝纪年 -193 起），优先于跨卷 carry：
        # 否则前言中的回溯年号（如元鳳）会污染本纪相对纪年
        seed_hit = None
        for _nm, _vs in era_table.items():
            _pos = juan_title.find(_nm)
            if _pos >= 0 and any(c[2] in allow for c in _vs):
                if seed_hit is None or _pos < seed_hit[0]:
                    seed_hit = (_pos, _nm, [c for c in _vs if c[2] in allow][0])
        if seed_hit:
            _nm, _c = seed_hit[1], seed_hit[2]
            # 本纪开篇即元年叙事：先以首年为当前年，首个「二年」起按裸年推进
            state.update(era=_nm, era_start=_c[0], era_end=_c[1], dynd=_c[2],
                         year=_c[0], era_year=1)
        elif carry and carry.get('era_start') is not None:
            state.update(era=carry['era'], era_start=carry['era_start'],
                         era_end=carry.get('era_end'), dynd=carry['dynd'])

    # 日期锚点 token（按位置排序）。Kanripo 四库本全文无句读标点，
    # 故不按句子切分：每个锚点 token 起一段，段 = [锚点, 下一锚点) 上限 300 字。
    tokens = []
    era_spans = []
    if pat_era is not None:
        for m in pat_era.finditer(txt):
            tokens.append((m.start(), 'era', m)); era_spans.append((m.start(), m.end()))
    for m in pat_bare.finditer(txt):
        if any(a <= m.start() < b for a, b in era_spans):
            continue
        tokens.append((m.start(), 'bare', m))
    for m in pat_month.finditer(txt):
        tokens.append((m.start(), 'month', m))
    tokens.sort(key=lambda x: x[0])

    # 单趟状态机：锚点先推进状态，再以推进后的状态发射该段事件
    state = dict(era=None, era_start=None, era_end=None, dynd=None, year=None,
                 era_year=None, month=None, leap=False, year_src=None)
    if is_shiji:
        apply_seed(shiji_heads[0][1] if shiji_heads else None)
    else:
        # 按卷题定种子（如「惠帝紀」→ 惠帝纪年 -193 起），优先于跨卷 carry：
        # 否则前言中的回溯年号（如元鳳）会污染本纪相对纪年
        seed_hit = None
        for _nm, _vs in era_table.items():
            _pos = juan_title.find(_nm)
            if _pos >= 0 and any(c[2] in allow for c in _vs):
                if seed_hit is None or _pos < seed_hit[0]:
                    seed_hit = (_pos, _nm, [c for c in _vs if c[2] in allow][0])
        if seed_hit:
            _nm, _c = seed_hit[1], seed_hit[2]
            # 本纪开篇即元年叙事：先以首年为当前年，首个「二年」起按裸年推进
            state.update(era=_nm, era_start=_c[0], era_end=_c[1], dynd=_c[2],
                         year=_c[0], era_year=1)
        elif carry and carry.get('era_start') is not None:
            state.update(era=carry['era'], era_start=carry['era_start'],
                         era_end=carry.get('era_end'), dynd=carry['dynd'])
    recs = []
    cur_chap = None
    for ti, (pos, k, m) in enumerate(tokens):
        if is_shiji:
            ch = shiji_chapter(pos)
            if ch != cur_chap:
                cur_chap = ch
                apply_seed(ch)
        if k == 'era':
            name, ys = m.group(1), m.group(2)
            y = ZX.parse_cn_num(ys)
            cands = [c for c in era_table.get(name, []) if c[2] in allow]
            if not cands:
                continue
            if state['year'] is None:
                pref = [c for c in cands if c[2] in book.get('main', [])] or cands
                chosen = pref[0]
            else:
                fwd = [c for c in cands if 0 <= c[0] + y - 1 - state['year'] <= 60]
                if not fwd:
                    continue
                chosen = min(fwd, key=lambda c: c[0] + y - 1 - state['year'])
            state.update(era=name, era_start=chosen[0], era_end=chosen[1], dynd=chosen[2],
                         year=chosen[0] + y - 1, era_year=y, year_src='explicit')
        elif k == 'bare':
            if state['era_start'] is None:
                continue
            if (pos > 0 and txt[pos - 1] == '秦') or txt[max(0, pos - 3):pos].endswith('二世'):
                continue
            y = ZX.parse_cn_num(m.group(1))
            if y < 1 or y > 45:
                continue
            ny = state['era_start'] + y - 1
            if state.get('era_end') is not None and ny > state['era_end'] + 1:
                continue
            if state['year'] is None:
                if y > 4:
                    continue
            elif not (ny > state['year'] and (ny - state['year'] <= 4 or state.get('dynd') == 'CHUNQIU')):
                continue
            state.update(year=ny, era_year=y, year_src='context')
        else:  # month
            state['month'] = ZX.parse_cn_month(m.group(2))
            state['leap'] = bool(m.group(1))
        end = tokens[ti + 1][0] if ti + 1 < len(tokens) else pos + 300
        end = min(end, pos + 300)
        if end - pos < 8:
            continue
        if '考證' in txt[max(0, pos - 24):pos]:
            continue  # 考证注引文中的日期不是正文事件
        seg = txt_orig[pos:end]
        if seg.startswith('○'):
            continue
        gz = None
        for gm in ZX.GZ_RE.finditer(txt[pos:min(end, pos + 48)]):
            if txt[gm.end():gm.end() + 1] == '占':
                continue
            gz = ZX.GZ_LOOKUP.get(gm.group(0))
            break
        if gz is None and state['year'] is None and state['month'] is None:
            continue  # 无可依纪年状态（如《史记》年表相对纪年）：不收，避免误定年
        head = seg[:24]
        date_text = head if ('年' in head or '月' in head or any(g in head for g in ZX.GZ60)) else m.group(0)
        dyn_v = ZX.shiji_dyn(cur_chap) if is_shiji else state['dynd']
        k2 = bisect.bisect_right(mark_pos, pos) - 1
        pb_tag, pb_off = (marks[k2][1], pos - marks[k2][0]) if k2 >= 0 else (None, None)
        era_disp = state['era']
        if dyn_v == 'CHUNQIU' and era_disp in ZX.CHUNQIU_GONG and era_disp != '严公':
            era_disp = '鲁' + era_disp
        elif dyn_v == 'CHUNQIU' and era_disp == '严公':
            era_disp = '鲁庄公'
        rec = dict(
            book=book['key'], juan=juan, juan_title=juan_title, kind=kind,
            pos=pos, pb=pb_tag, pb_off=pb_off,
            dyn=dyn_v, dyn_label=(z24.DYN_LABEL.get(dyn_v) if dyn_v else None),
            era=era_disp, era_year=state['era_year'], year=state['year'],
            month=state['month'], leap=bool(state['leap']),
            gz_name=(ZX.GZ60[gz] if gz is not None else None),
            precision=('年月日' if (gz is not None and state['month']) else
                       '年月' if state['month'] else '年' if state['year'] is not None else '无'),
            date_text=date_text, text=seg.strip(' 。！？')[:300],
            cat=classify_cat(z24.norm(seg)),
        )
        recs.append(rec)
    return recs, state


def _bigrams(s):
    s = z24.norm(s)
    return {s[i:i + 2] for i in range(len(s) - 1)}


def link_corroboration(recs):
    """同日期 + 文本相似 → 互证组（Union-Find）。返回组 id 映射。"""
    parent = list(range(len(recs)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    def dkey(r):
        if r['gz_name'] and r['month']:
            return ('d', r['year'], r['month'], r['gz_name'])
        if r['month']:
            return ('m', r['year'], r['month'])
        if r['year'] is not None:
            return ('y', r['year'])
        return None

    buckets = collections.defaultdict(list)
    for i, r in enumerate(recs):
        k = dkey(r)
        if k:
            buckets[k].append(i)
    for k, idxs in buckets.items():
        if len(idxs) < 2 or len(idxs) > 250:
            continue
        grams = [_bigrams(recs[i]['text']) for i in idxs]
        for a in range(len(idxs)):
            for b in range(a + 1, len(idxs)):
                if recs[idxs[a]]['book'] == recs[idxs[b]]['book']:
                    continue
                ga, gb = grams[a], grams[b]
                if not ga or not gb:
                    continue
                jac = len(ga & gb) / len(ga | gb)
                thr = 0.45 if k[0] == 'y' else 0.30
                if jac >= thr:
                    union(idxs[a], idxs[b])
    groups = collections.defaultdict(list)
    for i in range(len(recs)):
        groups[find(i)].append(i)
    multi = {root: idxs for root, idxs in groups.items() if len(idxs) > 1}
    for n, (root, idxs) in enumerate(sorted(multi.items(), key=lambda kv: min(kv[1])), start=1):
        ev_key = 'EV%04d' % n
        books = sorted({recs[i]['book'] for i in idxs}, key=lambda b: [x['key'] for x in z24.BOOKS].index(b))
        for i in idxs:
            recs[i]['ev_key'] = ev_key
            recs[i]['corr_books'] = [b for b in books if b != recs[i]['book']]
    for r in recs:
        r.setdefault('ev_key', None)
        r.setdefault('corr_books', [])
    return len(multi)


def flag_conflicts(recs):
    """同句首特征（日期后正文前 8 字）但纪年不同 → 标记 conflict。"""
    by_pref = collections.defaultdict(list)
    for i, r in enumerate(recs):
        body = re.sub(r'^[^，]*[，]', '', r['text'])[:8]
        if len(body) >= 6:
            by_pref[body].append(i)
    n = 0
    for idxs in by_pref.values():
        if len(idxs) < 2:
            continue
        keys = {(recs[i]['year'], recs[i]['month'], recs[i]['gz_name']) for i in idxs}
        if len(keys) > 1:
            for i in idxs:
                recs[i]['conflict'] = True
                n += 1
    for r in recs:
        r.setdefault('conflict', False)
    return n


def main():
    only = None
    dry = '--dry' in sys.argv
    for a in sys.argv[1:]:
        if a.startswith('--books='):
            only = set(a.split('=', 1)[1].split(','))
    allrecs = []
    stats = collections.Counter()
    for book in z24.BOOKS:
        if only and book['key'] not in only:
            continue
        carry = None
        for f in z24.juan_files(book['id']):
            juan = z24.juan_no(f)
            kind = z24.classify_juan(f, book['key'])
            if kind == '国志':
                kind = '本纪' if juan <= 4 else '列传'
            if kind not in ('本纪', '世家', '表'):
                continue
            if kind == '表' and book['key'] == '史记':
                continue  # 《史记》年表为表格文本（「襄公元年|十四|…」），非叙事事件
            recs, state = parse_juan_events(book, f, juan, kind, carry)
            if kind in ('本纪', '世家') and state.get('era_start') is not None:
                carry = dict(era=state['era'], era_start=state['era_start'],
                             era_end=state.get('era_end'), dynd=state['dynd'])
            allrecs.extend(recs)
            stats[book['key']] += len(recs)
        print('%-6s %5d' % (book['key'], stats[book['key']]), flush=True)
    # 按朝代顺序 + 史书顺序 + 卷 + 位置排序，赋编号
    dyn_rank = {'SHANGGU': 0, 'XIA': 1, 'CHUNQIU': 2, 'ZHANGUO': 3, 'QIN': 4,
                'XI_HAN': 5, 'XIN': 6, 'GENG_SH': 7, 'DONG_HAN': 8,
                'SAN_GUO_WEI': 9, 'SAN_GUO_SHU': 9, 'SAN_GUO_WU': 9,
                'XI_JIN': 10, 'DONG_JIN': 11, 'BEI_WEI': 11, 'LIU_SONG': 12,
                'NAN_QI': 13, 'NAN_LIANG': 14, 'DONG_WEI': 15, 'XI_WEI': 15,
                'BEI_QI': 16, 'CHEN': 17, 'BEI_ZHOU': 18, 'SUI': 19,
                'TANG': 20, 'WU_ZHOU': 21, 'HOU_LIANG': 22, 'HOU_TANG': 23,
                'HOU_JIN': 24, 'HOU_HAN': 25, 'HOU_ZHOU': 26, 'LIAO': 27,
                'SONG': 28, 'JIN_DYNASTY': 29, 'XI_XIA': 29, 'YUAN': 30, 'MING': 31}
    book_rank = {b['key']: i for i, b in enumerate(z24.BOOKS)}
    allrecs.sort(key=lambda r: (dyn_rank.get(r['dyn'], 99), book_rank[r['book']], r['juan'], r['pos']))
    for i, r in enumerate(allrecs, 1):
        r['id'] = 'E%05d' % i
        r['emperor'] = emperors.emperor_of(r.get('dyn'), r.get('era'), r.get('year'))
        if r.get('dyn') == 'CHUNQIU' and r.get('emperor') and not r['emperor'].startswith('鲁'):
            r['emperor'] = '鲁' + r['emperor']
        if not r.get('emperor') and r.get('era'):
            r['emperor'] = r['era']
    print('raw events:', len(allrecs), flush=True)
    n_groups = link_corroboration(allrecs)
    n_conf = flag_conflicts(allrecs)
    print('corroboration groups:', n_groups, 'conflict rows:', n_conf, flush=True)
    if dry:
        for r in allrecs[:20]:
            print(json.dumps(r, ensure_ascii=False))
        return
    json.dump(allrecs, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    # 分片：紧凑元组 [id, book, juan, dyn, era, era_year, year, month, leap, gz, precision, cat, date_text, text, corr_books, ev_key, conflict, emperor, pb]
    os.makedirs(SHARD_DIR, exist_ok=True)
    by_shard = collections.defaultdict(list)
    for r in allrecs:
        by_shard[SHARD_OF.get(r['dyn'], 'undated')].append(r)
    index = {'books': [b['key'] for b in z24.BOOKS],
             'cats': CATS, 'dyns': sorted({r['dyn'] for r in allrecs if r['dyn']}, key=lambda d: dyn_rank.get(d, 99)),
             'total': len(allrecs), 'shards': []}
    for sid, label, _ds in SHARDS:
        rows = by_shard.get(sid, [])
        if not rows:
            continue
        tuples = [[r['id'], r['book'], r['juan'], r['dyn'], r['era'], r['era_year'], r['year'],
                   r['month'], 1 if r['leap'] else 0, r['gz_name'], r['precision'], r['cat'],
                   r['date_text'], r['text'], ','.join(r['corr_books']), r['ev_key'],
                   1 if r['conflict'] else 0, r.get('emperor'), r.get('pb')] for r in rows]
        path = os.path.join(SHARD_DIR, sid + '.js')
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write('window.__EVENTS_%s__ = %s;\n' % (sid.upper(), json.dumps(tuples, ensure_ascii=False, separators=(',', ':'))))
        index['shards'].append({'id': sid, 'label': label, 'file': 'events/' + sid + '.js',
                                'dyns': _ds, 'count': len(rows), 'bytes': os.path.getsize(path)})
        print('shard %-10s %6d  %.1f MB' % (sid, len(rows), os.path.getsize(path) / 1e6), flush=True)
    with open(os.path.join(z24.OUT, 'events_index.js'), 'w', encoding='utf-8') as fh:
        fh.write('window.__EVENTS_INDEX__ = %s;\n' % json.dumps(index, ensure_ascii=False, separators=(',', ':')))
    print('index written; total shards:', len(index['shards']))


if __name__ == '__main__':
    main()
