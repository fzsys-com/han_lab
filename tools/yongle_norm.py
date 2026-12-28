# -*- coding: utf-8 -*-
"""只读扫描 huaxia-center-beta/lib，归一化为汉字-only 文本供永乐大典×四库比对。

- huaxia 项目严格只读：本脚本只 open(..., 'r') 读取，不写任何文件到该目录。
- 输出全部落在 han_lab/data/yongle_work/（已 gitignore）：
    siku/<fid>.txt        四库全书本归一化文本（题名含「钦定四库全书」）
    yongle/<fid>.txt      永乐大典残本归一化文本
    manifest.json         fid -> {kind, title, orig, vol}
归一化：繁→简（opencc t2s）+ 只留汉字 + 异体字小表合并（与 z24_version.han 一致）。
多进程并行（48 核机器用 16 进程）。
"""
import glob, json, os, re
from multiprocessing import Pool

LIB = '/home/astra/projects/huaxia-center-beta/lib'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'yongle_work')

_VAR = str.maketrans({
    '徳': '德', '僣': '僭', '巻': '卷', '㑹': '会', '㡬': '几', '兪': '俞', '髙': '高',
    '曺': '曹', '巳': '已', '竝': '并', '彊': '强', '敍': '叙', '讐': '仇', '閒': '间',
    '甞': '尝', '尙': '尚', '嵗': '岁', '冨': '富', '冝': '宜', '寳': '宝', '刼': '劫',
    '鉄': '铁', '鬬': '斗', '卽': '即', '爲': '为', '於': '于', '説': '说', '悦': '说',
})
_CC = None


def _init():
    global _CC
    from opencc import OpenCC
    _CC = OpenCC('t2s')


def han(s):
    return re.sub(r'[^\u4e00-\u9fff]', '', _CC.convert(s)).translate(_VAR)


def classify(path):
    """返回 ('siku'|'yongle', meta) 或 None；只读头部判定。"""
    rel = os.path.relpath(path, LIB)
    if '/永乐大典残本/' in '/' + rel and rel.endswith('.md'):
        if rel.endswith('永乐大典残卷.md'):
            return None
        m = re.search(r'永乐大典-卷(\d+)\.md$', rel)
        if not m:
            return None
        return ('yongle', {'title': '永乐大典', 'orig': rel, 'vol': int(m.group(1))})
    if '永乐大典残本' in rel or '四库全书辑永乐大典' in rel or '永乐大典书目考' in rel:
        return None
    try:
        head = open(path, encoding='utf-8', errors='ignore').read(300)
    except Exception:
        return None
    if '钦定四库全书' not in head and '欽定四庫全書' not in head:
        return None
    return ('siku', {'title': os.path.splitext(os.path.basename(path))[0], 'orig': rel})


def work(item):
    path, kind, meta = item
    txt = han(open(path, encoding='utf-8', errors='ignore').read())
    if len(txt) < 200:
        return None
    return (kind, meta, txt)


def main():
    os.makedirs(os.path.join(OUT, 'siku'), exist_ok=True)
    os.makedirs(os.path.join(OUT, 'yongle'), exist_ok=True)
    tasks = []
    for f in sorted(glob.glob(os.path.join(LIB, '**', '*.md'), recursive=True)):
        c = classify(f)
        if c:
            tasks.append((f, c[0], c[1]))
    print('tasks', len(tasks), flush=True)
    siku, yongle = [], []
    with Pool(16, initializer=_init) as pool:
        for i, r in enumerate(pool.imap_unordered(work, tasks, chunksize=8)):
            if not r:
                continue
            kind, meta, txt = r
            if kind == 'yongle':
                fid = 'y%05d' % meta['vol']
                open(os.path.join(OUT, 'yongle', fid + '.txt'), 'w', encoding='utf-8').write(txt)
                yongle.append({'fid': fid, 'title': meta['title'], 'orig': meta['orig'],
                               'vol': meta['vol'], 'len': len(txt)})
            else:
                fid = 's%04d' % len(siku)
                open(os.path.join(OUT, 'siku', fid + '.txt'), 'w', encoding='utf-8').write(txt)
                siku.append({'fid': fid, 'title': meta['title'], 'orig': meta['orig'], 'len': len(txt)})
            if (i + 1) % 400 == 0:
                print('done', i + 1, flush=True)
    siku.sort(key=lambda x: x['fid'])
    yongle.sort(key=lambda x: x['vol'])
    json.dump({'siku': siku, 'yongle': yongle},
              open(os.path.join(OUT, 'manifest.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('siku', len(siku), 'yongle', len(yongle),
          'siku chars', sum(x['len'] for x in siku),
          'yongle chars', sum(x['len'] for x in yongle), flush=True)


if __name__ == '__main__':
    main()
