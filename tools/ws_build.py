# -*- coding: utf-8 -*-
"""抓取并清洗中文维基文库二十四史（非四库版本）全文 → data/sources/wikisource/pages.json

用法：python tools/ws_build.py
"""
import json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ws_fetch as ws

BOOKS = ['史記','漢書','後漢書','三國志','晉書','宋書','南齊書','梁書','陳書','魏書','北齊書','周書',
         '隋書','南史','北史','舊唐書','新唐書','舊五代史','新五代史','宋史','遼史','金史','元史','明史']


def want_titles(idx):
    want = []
    suf = r'(?:之[一二三四五六七八九十]|[上中下])?'
    for b in BOOKS:
        if b == '史記':
            want += [t for t in idx if t.startswith('史記 (維基文庫點校本)/卷')]
        else:
            want += [t for t in idx if re.match('^' + b + r'/卷[0-9一二三四五六七八九十百]+' + suf + '$', t)]
    return [t for t in want if t in idx]


def strip_templates(s):
    """递归去掉 {{...}} 模板（保留纯文本参数的情形由调用方决定，这里直接丢弃 wiki 模板）。"""
    out = []
    i = 0
    n = len(s)
    while i < n:
        if s.startswith('{{', i):
            depth = 0
            j = i
            while j < n - 1:
                if s.startswith('{{', j):
                    depth += 1; j += 2; continue
                if s.startswith('}}', j):
                    depth -= 1; j += 2
                    if depth == 0:
                        break
                    continue
                j += 1
            i = j
        else:
            out.append(s[i]); i += 1
    return ''.join(out)


def clean_wiki(s):
    s = re.sub(r'<ref[^>]*/>', '', s)
    s = re.sub(r'<ref[^>]*>.*?</ref>', '', s, flags=re.S)
    s = re.sub(r'<!--.*?-->', '', s, flags=re.S)
    s = re.sub(r'<noinclude>.*?</noinclude>', '', s, flags=re.S)
    s = re.sub(r'<onlyinclude>|</onlyinclude>', '', s)
    s = re.sub(r'__[A-Z]+__', '', s)
    s = strip_templates(s)
    s = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]|]*)\]\]', r'\1', s)
    s = re.sub(r'\[https?://[^\s\]]+\s*([^\]]*)\]', r'\1', s)
    s = re.sub(r'<[^>]+>', '', s)
    s = re.sub(r"'{2,}", '', s)
    s = s.replace('&nbsp;', ' ')
    return s


def to_plain(s):
    """去标题、去空白与标点，只保留汉字（用于跨版本对齐/比对）。"""
    s = clean_wiki(s)
    s = re.sub(r'^=+.*?=+\s*$', '', s, flags=re.M)
    s = re.sub(r'[^\u4e00-\u9fff]', '', s)
    return s


def main():
    wsdir = ws.WS
    idx = json.load(open(os.path.join(wsdir, 'pages_index.json'), encoding='utf-8'))
    want = want_titles(idx)
    print('titles', len(want), flush=True)
    t0 = time.time()
    res = ws.fetch_titles(want, workers=2, progress=lambda a, b: print(a, '/', b, round(time.time() - t0), 's', flush=True))
    raw = {k: v for k, v in res.items() if v}
    json.dump(raw, open(os.path.join(wsdir, 'pages_raw.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    plain = {}
    redirects = {}
    for t, w in raw.items():
        m = re.match(r'\s*#(?:重定向|REDIRECT)\s*\[\[([^\]|#]+)', w)
        if m:
            redirects[t] = m.group(1).strip()
            continue
        if '/' in t:
            plain[t] = to_plain(w)
    # 统一键名：史記 (維基文庫點校本)/卷001 → 史記/卷001
    norm = {}
    for t, v in plain.items():
        k = re.sub(r'^(史記) \S+?/', r'\1/', t)
        norm[k] = v
    json.dump({'plain': norm, 'redirects': redirects},
              open(os.path.join(wsdir, 'pages_clean.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    plain = norm
    print('fetched', len(raw), 'plain', len(plain), 'redirects', len(redirects), 'sec', round(time.time() - t0, 1))
    rs = sum(len(v) for v in plain.values())
    print('chars(simplified-plain)', rs)
    for b in BOOKS:
        n = sum(1 for t in plain if t.startswith(b + '/'))
        print(b, n, end='; ')
    print()
    print('redirect sample', list(redirects.items())[:12])


if __name__ == '__main__':
    main()
