#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""诗句时间尺度 tab 数据构建。

读取 data/sources/朝代时间尺度诗句摘录.json（诗词歌赋中王朝长度/时间尺度句摘录），
输出 data/output/poems.js：window.__POEMS__ = {meta, rows}。

行格式（紧凑数组，前端 poDecode 解码）：
  [id, tier, text, expr, anchor, author, dynasty, poem,
   siku_only(1/0), mixed_version(1/0), variant_note,
   srcs: [[book, vol, siku(1/0)], ...]]

sources 的 file 路径（lib/... 内部路径）不进前端，仅保留 book/vol/siku 标记。
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, 'data', 'sources', '朝代时间尺度诗句摘录.json')
OUT = os.path.join(ROOT, 'data', 'output', 'poems.js')


def main():
    with open(SRC, encoding='utf-8') as f:
        data = json.load(f)

    meta = data.get('meta', {})
    entries = data.get('entries', [])

    rows = []
    books = set()
    dyns = set()
    for e in entries:
        srcs = []
        for s in e.get('sources', []):
            b = s.get('book', '')
            if b:
                books.add(b)
            srcs.append([b, s.get('vol', ''), 1 if s.get('siku') else 0])
        d = e.get('dynasty', '')
        if d:
            dyns.add(d)
        rows.append([
            e.get('id', ''),
            e.get('tier', ''),
            e.get('text', ''),
            e.get('expr', ''),
            e.get('anchor', ''),
            e.get('author', ''),
            d,
            e.get('poem', ''),
            1 if e.get('siku_only') else 0,
            1 if e.get('mixed_version') else 0,
            e.get('variant_note', ''),
            srcs,
        ])

    out = {
        'meta': {
            'title': meta.get('title', ''),
            'generated': meta.get('generated', ''),
            'corpus': meta.get('corpus', {}),
            'tiers': meta.get('tiers', {}),
            'methodology': meta.get('methodology', []),
            'version_note': meta.get('version_note', ''),
            'counts': meta.get('counts', {}),
        },
        'books': sorted(books),
        'dyns': sorted(dyns),
        'total': len(rows),
        'rows': rows,
    }

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('window.__POEMS__ = ')
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
        f.write(';\n')

    size = os.path.getsize(OUT)
    print(f'poems.js: {len(rows)} rows, {size/1024/1024:.2f} MB, '
          f'{len(books)} books, {len(dyns)} dyns')
    return 0


if __name__ == '__main__':
    sys.exit(main())