# -*- coding: utf-8 -*-
"""从中文维基文库 multistream 转储按需抓取指定页面（HTTP Range + bz2 分片）。

数据源: https://dumps.wikimedia.org/zhwikisource/latest/zhwikisource-latest-pages-articles-multistream.xml.bz2
索引:   ...-multistream-index.txt.bz2  (offset:pageid:title)
"""
import array, bisect, bz2, io, json, os, re, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WS = os.path.join(ROOT, 'data', 'sources', 'wikisource')
URL = ('https://dumps.wikimedia.org/zhwikisource/latest/'
       'zhwikisource-latest-pages-articles-multistream.xml.bz2')
HDR = {'User-Agent': 'han-lab-research/1.0 (textual collation of the 24 histories)'}

_OFFS = None


def offsets():
    global _OFFS
    if _OFFS is None:
        a = array.array('q')
        a.frombytes(open(os.path.join(WS, 'offsets.bin'), 'rb').read())
        _OFFS = a
    return _OFFS


def chunk_range(off):
    a = offsets()
    i = bisect.bisect_right(a, off)
    end = (a[i] - 1) if i < len(a) else None
    return off, end


CACHE = os.path.join(WS, 'chunks')


def fetch_chunk(off, end, retries=8):
    """下载并缓存一个 bz2 分片（缓存原始字节，429 时限速重试）。"""
    os.makedirs(CACHE, exist_ok=True)
    cf = os.path.join(CACHE, '%d.bin' % off)
    if os.path.exists(cf):
        return bz2.decompress(open(cf, 'rb').read())
    h = dict(HDR)
    h['Range'] = 'bytes=%d-%d' % (off, end) if end is not None else 'bytes=%d-' % off
    for k in range(retries):
        try:
            req = urllib.request.Request(URL, headers=h)
            data = urllib.request.urlopen(req, timeout=120).read()
            open(cf, 'wb').write(data)
            time.sleep(0.15)
            return bz2.decompress(data)
        except urllib.error.HTTPError as e:
            if e.code == 429 and k < retries - 1:
                time.sleep(6 * (k + 1))
                continue
            if k == retries - 1:
                raise
            time.sleep(3 * (k + 1))
        except Exception:
            if k == retries - 1:
                raise
            time.sleep(3 * (k + 1))


def parse_pages(xml_bytes):
    """返回 {title: wikitext}。用 iterparse 逐 <page> 解析，避免大正则回溯。"""
    out = {}
    try:
        text = xml_bytes.decode('utf-8', 'replace')
    except Exception:
        return out
    # 分片可能从 <page> 中间开始/结束，先补齐外层
    chunks = text.split('<page>')[1:]
    for p in chunks:
        p = p.split('</page>')[0]
        m = re.match(r'\s*<title>(.*?)</title>', p)
        if not m:
            continue
        title = m.group(1)
        i = p.find('<text')
        j = p.find('</text>')
        if i < 0 or j < 0:
            continue
        k = p.find('>', i)
        wt = p[k + 1:j]
        wt = (wt.replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')
                .replace('&quot;', '"').replace('&#10;', '\n'))
        out[title] = wt
    return out


def fetch_titles(titles, workers=6, progress=None):
    """抓取一组标题的 wikitext，返回 {title: text}。同分片只下载一次。"""
    idx = json.load(open(os.path.join(WS, 'pages_index.json'), encoding='utf-8'))
    want = {}
    for t in titles:
        if t in idx:
            want.setdefault(idx[t], []).append(t)
    res = {}
    done = [0]

    def job(item):
        off, ts = item
        s, e = chunk_range(off)
        raw = fetch_chunk(s, e)
        pages = parse_pages(raw)
        return off, ts, {t: pages.get(t) for t in ts}

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for off, ts, got in ex.map(job, want.items()):
            res.update(got)
            done[0] += 1
            if progress and done[0] % 50 == 0:
                progress(done[0], len(want))
    return res
