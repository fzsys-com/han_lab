# -*- coding: utf-8 -*-
"""二十四史天象语料公共库：史书元数据、文本清洗、年号归一化、都城定位。"""
import os, re, json, glob, unicodedata
from functools import lru_cache

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                              # 项目根 han_lab/
DATA = os.path.join(ROOT, 'data')                         # 目录资源（年表、日食目录）
OUT = os.path.join(DATA, 'output')                        # 流水线产物
SOURCES = os.path.join(DATA, 'sources')                   # 外部数据源
KANRIPO = os.path.join(SOURCES, 'kanripo')                # 二十四史全文

# ---------------------------------------------------------------- 史书
# key: 排序用的简称；id: Kanripo 仓库号；dyns: 该书可出现的年号所属朝代代码
BOOKS = [
    dict(key='史记',     id='KR2a0001', dyns=[],                                               full='史记',     gn='司马迁', main=[]),
    dict(key='汉书',     id='KR2a0007', dyns=['XI_HAN', 'XIN', 'GENG_SH', 'CHUNQIU'],                     full='汉书',     gn='班固', main=['XI_HAN']),
    dict(key='后汉书',   id='KR2a0009', dyns=['DONG_HAN', 'GENG_SH'],                          full='后汉书',   gn='范晔', main=['DONG_HAN']),
    dict(key='三国志',   id='KR2a0012', dyns=['SAN_GUO_WEI', 'SAN_GUO_SHU', 'SAN_GUO_WU', 'DONG_HAN'], full='三国志', gn='陈寿', main=['SAN_GUO_WEI', 'SAN_GUO_SHU', 'SAN_GUO_WU']),
    dict(key='晋书',     id='KR2a0015', dyns=['XI_JIN', 'DONG_JIN', 'SAN_GUO_WEI', 'DONG_HAN'], full='晋书',   gn='房玄龄等', main=['XI_JIN', 'DONG_JIN']),
    dict(key='宋书',     id='KR2a0016', dyns=['LIU_SONG', 'DONG_JIN'],                         full='宋书',     gn='沈约', main=['LIU_SONG']),
    dict(key='南齐书',   id='KR2a0017', dyns=['NAN_QI', 'LIU_SONG'],                           full='南齐书',   gn='萧子显', main=['NAN_QI']),
    dict(key='梁书',     id='KR2a0018', dyns=['NAN_LIANG', 'NAN_QI'],                          full='梁书',     gn='姚思廉', main=['NAN_LIANG']),
    dict(key='陈书',     id='KR2a0019', dyns=['CHEN', 'NAN_LIANG'],                            full='陈书',     gn='姚思廉', main=['CHEN']),
    dict(key='魏书',     id='KR2a0020', dyns=['BEI_WEI', 'DONG_WEI'],                          full='魏书',     gn='魏收', main=['BEI_WEI']),
    dict(key='北齐书',   id='KR2a0021', dyns=['BEI_QI', 'DONG_WEI'],                           full='北齐书',   gn='李百药', main=['BEI_QI']),
    dict(key='周书',     id='KR2a0022', dyns=['BEI_ZHOU', 'XI_WEI'],                           full='周书',     gn='令狐德棻等', main=['BEI_ZHOU']),
    dict(key='隋书',     id='KR2a0023', dyns=['SUI', 'BEI_ZHOU', 'BEI_QI', 'NAN_LIANG', 'CHEN', 'NAN_QI', 'XI_WEI'], full='隋书', gn='魏征等', main=['SUI']),
    dict(key='南史',     id='KR2a0024', dyns=['LIU_SONG', 'NAN_QI', 'NAN_LIANG', 'CHEN'],     full='南史',     gn='李延寿', main=['LIU_SONG', 'NAN_QI', 'NAN_LIANG', 'CHEN']),
    dict(key='北史',     id='KR2a0025', dyns=['BEI_WEI', 'DONG_WEI', 'XI_WEI', 'BEI_QI', 'BEI_ZHOU', 'SUI'], full='北史', gn='李延寿', main=['BEI_WEI', 'DONG_WEI', 'XI_WEI', 'BEI_QI', 'BEI_ZHOU', 'SUI']),
    dict(key='旧唐书',   id='KR2a0026', dyns=['TANG', 'WU_ZHOU', 'SUI'],                       full='旧唐书',   gn='刘昫等', main=['TANG', 'WU_ZHOU']),
    dict(key='新唐书',   id='KR2a0027', dyns=['TANG', 'WU_ZHOU', 'SUI'],                       full='新唐书',   gn='欧阳修等', main=['TANG', 'WU_ZHOU']),
    dict(key='旧五代史', id='KR2a0029', dyns=['HOU_LIANG', 'HOU_TANG', 'HOU_JIN', 'HOU_HAN', 'HOU_ZHOU', 'TANG'], full='旧五代史', gn='薛居正等', main=['HOU_LIANG', 'HOU_TANG', 'HOU_JIN', 'HOU_HAN', 'HOU_ZHOU']),
    dict(key='新五代史', id='KR2a0030', dyns=['HOU_LIANG', 'HOU_TANG', 'HOU_JIN', 'HOU_HAN', 'HOU_ZHOU', 'TANG'], full='新五代史', gn='欧阳修', main=['HOU_LIANG', 'HOU_TANG', 'HOU_JIN', 'HOU_HAN', 'HOU_ZHOU']),
    dict(key='宋史',     id='KR2a0032', dyns=['SONG'],                                         full='宋史',     gn='脱脱等', main=['SONG']),
    dict(key='辽史',     id='KR2a0033', dyns=['LIAO'],                                         full='辽史',     gn='脱脱等', main=['LIAO']),
    dict(key='金史',     id='KR2a0035', dyns=['JIN_DYNASTY'],                                  full='金史',     gn='脱脱等', main=['JIN_DYNASTY']),
    dict(key='元史',     id='KR2a0036', dyns=['YUAN'],                                         full='元史',     gn='宋濂等', main=['YUAN']),
    dict(key='明史',     id='KR2a0038', dyns=['MING'],                                         full='明史',     gn='张廷玉等', main=['MING']),
]
BOOK_BY_KEY = {b['key']: b for b in BOOKS}
BOOK_BY_ID = {b['id']: b for b in BOOKS}

# ---------------------------------------------------------------- 城市
CITIES = {
    '长安': (34.30, 108.90),
    '洛阳': (34.62, 112.45),
    '开封': (34.80, 114.31),
    '南京': (32.06, 118.80),
    '杭州': (30.25, 120.17),
    '北京': (39.90, 116.41),
    '成都': (30.66, 104.06),
    '大同': (40.09, 113.30),
    '邺城': (36.28, 114.95),
    '上京': (43.97, 119.40),
    '会宁': (45.50, 126.90),
    '罗马': (41.90, 12.50),
    '马德里': (40.42, -3.70),
    '华盛顿': (38.91, -77.04),
    '贝尔格莱德': (44.79, 20.45),
    '曲阜': (35.60, 116.99),
}
CITY_KEYS = list(CITIES.keys())


def capital_of(dyn, year):
    """按年号所属朝代 + 公元年（天文纪年，1BC=0）确定该政权的都城（观测点）。"""
    if dyn == 'CHUNQIU':
        return '曲阜'
    if dyn == 'XI_HAN' or dyn in ('XIN', 'GENG_SH'):
        return '长安'
    if dyn == 'DONG_HAN':
        return '洛阳'
    if dyn == 'SAN_GUO_WEI':
        return '洛阳'
    if dyn == 'SAN_GUO_SHU':
        return '成都'
    if dyn == 'SAN_GUO_WU':
        return '南京'
    if dyn == 'XI_JIN':
        return '洛阳' if year <= 311 else '长安'
    if dyn == 'DONG_JIN':
        return '南京'
    if dyn in ('LIU_SONG', 'NAN_QI', 'NAN_LIANG', 'CHEN'):
        return '南京'
    if dyn == 'BEI_WEI':
        return '大同' if year <= 493 else '洛阳'
    if dyn in ('DONG_WEI', 'BEI_QI'):
        return '邺城'
    if dyn in ('XI_WEI', 'BEI_ZHOU'):
        return '长安'
    if dyn == 'SUI':
        return '长安'
    if dyn == 'TANG':
        return '长安'
    if dyn == 'WU_ZHOU':
        return '洛阳'
    if dyn in ('HOU_LIANG', 'HOU_JIN', 'HOU_HAN', 'HOU_ZHOU'):
        return '开封'
    if dyn == 'HOU_TANG':
        return '洛阳'
    if dyn == 'SONG':
        return '开封' if year <= 1126 else '杭州'
    if dyn == 'LIAO':
        return '上京'
    if dyn == 'JIN_DYNASTY':
        if year < 1153:
            return '会宁'
        if year < 1214:
            return '北京'
        return '开封'
    if dyn == 'YUAN':
        return '北京'
    if dyn == 'MING':
        return '南京' if year <= 1420 else '北京'
    return '洛阳'


DYN_LABEL = {
    'XI_HAN': '西汉', 'XIN': '新', 'GENG_SH': '更始', 'DONG_HAN': '东汉',
    'SAN_GUO_WEI': '曹魏', 'SAN_GUO_SHU': '蜀汉', 'SAN_GUO_WU': '孙吴',
    'XI_JIN': '西晋', 'DONG_JIN': '东晋', 'LIU_SONG': '刘宋', 'NAN_QI': '南齐',
    'NAN_LIANG': '南梁', 'CHEN': '南陈', 'BEI_WEI': '北魏', 'DONG_WEI': '东魏',
    'XI_WEI': '西魏', 'BEI_QI': '北齐', 'BEI_ZHOU': '北周', 'SUI': '隋', 'TANG': '唐',
    'WU_ZHOU': '武周', 'HOU_LIANG': '后梁', 'HOU_TANG': '后唐', 'HOU_JIN': '后晋',
    'HOU_HAN': '后汉', 'HOU_ZHOU': '后周', 'LIAO': '辽', 'JIN_DYNASTY': '金',
    'SONG': '宋', 'YUAN': '元', 'MING': '明', 'SHANGGU': '上古', 'XIA': '夏',
    'CHUNQIU': '春秋', 'ZHANGUO': '战国', 'QIN': '秦',
}

# ---------------------------------------------------------------- 年号
@lru_cache(maxsize=1)
def load_eras():
    return json.load(open(os.path.join(DATA, 'eras.json'), encoding='utf-8'))


@lru_cache(maxsize=1)
def _char_map():
    """年号用字的繁→简化用字映射（含四库异体字），两侧同时归一化后再匹配。"""
    from opencc import OpenCC
    cc = OpenCC('t2s')
    m = {}
    for e in load_eras():
        for ch in e['name']:
            s = cc.convert(ch)
            if len(s) == 1 and s != ch:
                m[ch] = s
    # 四库/异体字补充
    m.update({'寳': '宝', '徳': '德', '熈': '熙', '寜': '宁', '寕': '宁', '啓': '启',
              '禎': '祯', '祥': '祥', '歴': '历', '厤': '历', '秊': '年', '𠦝': '干',
              '髙': '高', '寳': '宝', '祐': '祐', '祐': '佑', '祐': '祐',
              '隱': '隐', '莊': '庄', '閔': '闵', '嚴': '严'})  # 春秋十二公：隐/庄/闵 在四库本作隱/莊/閔
    # 简繁转换会带来不必要的合并（乾→干 会让“干”干扰），这里保留乾→干 一侧一致即可
    return m


@lru_cache(maxsize=1)
def _trans_table():
    return str.maketrans(_char_map())


def norm(s):
    """对文本/年号做归一化（逐字映射，不使用词组转换避免误合）。"""
    return s.translate(_trans_table())


@lru_cache(maxsize=1)
def era_table():
    """name -> [ (start, end, dynd) ]，名称均为归一化后的形式"""
    d = {}
    for e in load_eras():
        d.setdefault(norm(e['name']), []).append((e['start'], e['end'], e['dynd']))
    for k in d:
        d[k].sort()
    if '庄公' in d:
        d['严公'] = d['庄公']  # 《汉书》避明帝刘庄讳，称鲁庄公为“严公”
    return d


# 汉书早期（无年号）帝纪首年（天文纪年：前206 = -205）
HAN_EARLY = {'高帝': -205, '惠帝': -193, '高后': -186, '文帝': -178, '景帝': -155}

# ---------------------------------------------------------------- 文本
TAG_RE = re.compile(r'<pb:[^>]*>|#\+[A-Z]+:.*|<[^>]+>')


def clean_kanripo(txt):
    """去掉 Kanripo 标记、注文括号内容与空白，返回连续正文。"""
    txt = re.sub(r'^#.*$', '', txt, flags=re.M)
    txt = re.sub(r'<pb:[^>]*>', '', txt)
    txt = txt.replace('¶', '')
    txt = _strip_parens(txt)
    txt = re.sub(r'\s+', '', txt)
    return txt


def clean_with_pages(raw):
    """清洗 Kanripo 原始文本，并保留每个 <pb:…> 页标在清洗后正文中的位置。

    返回 (clean_text, marks)，marks = [(clean_pos, page_id), …] 升序。
    """
    t = re.sub(r'^#.*$', '', raw, flags=re.M)
    t = t.replace('¶', '')
    # 先按原文顺序扫描：移除括号注文/空白，同时记录页标位置
    out = []
    marks = []
    depth = 0
    i = 0
    n = len(t)
    while i < n:
        ch = t[i]
        if ch == '<' and t.startswith('<pb:', i):
            j = t.find('>', i)
            tag = t[i + 4:j]
            marks.append((len(out), tag))
            i = j + 1
            continue
        if ch in '（(':
            depth += 1
            i += 1
            continue
        if ch in '）)':
            if depth > 0:
                depth -= 1
            i += 1
            continue
        if depth == 0 and not ch.isspace():
            out.append(ch)
        i += 1
    return ''.join(out), marks


def _strip_parens(s):
    """删除成对圆括号（含嵌套）中的注文；括号不平衡时不删除。"""
    out = []
    depth = 0
    for ch in s:
        if ch in '（(':
            depth += 1
            continue
        if ch in '）)':
            if depth > 0:
                depth -= 1
                continue
        if depth == 0:
            out.append(ch)
    return ''.join(out)


def juan_files(book_id):
    d = os.path.join(KANRIPO, book_id + '-master')
    return sorted(glob.glob(os.path.join(d, '*.txt')))


def juan_no(fname):
    m = re.search(r'_(\d+)\.txt$', fname)
    return int(m.group(1)) if m else None


def juan_head(fname, nlines=14):
    """返回卷首若干行（去标记）。"""
    txt = open(fname, encoding='utf-8', errors='replace').read(4000)
    txt = re.sub(r'^#.*$', '', txt, flags=re.M)
    txt = re.sub(r'<pb:[^>]*>', '', txt).replace('¶', '\n')
    lines = [x.strip().replace('　', '') for x in txt.split('\n') if x.strip()]
    return lines[:nlines]


JUAN_KIND_PAT = [
    ('目录', re.compile(r'目録|目錄|目次|上表|序|進表|進書|表$')),
    ('本纪', re.compile(r'本紀|帝紀|夲紀|本紀第|帝紀第')),
    ('志',   re.compile(r'^志|志第|書第|^[禮樂律曆天文五行地理刑法食貨藝文食貨]?.*志第')),
    ('表',   re.compile(r'表第')),
    ('列传', re.compile(r'列傳|傳第')),
]


def classify_juan(fname, book_key=None):
    """按卷首行判定卷目类别：本纪/志/表/列传/目录/其他"""
    head = juan_head(fname)
    joined = '|'.join(head[:10])
    if book_key == '史记':
        # 史記在 Kanripo 中为分隔标题格式：** 1 紀 / ** 2 表 / ** 3 書 / ** 4 世家 / ** 5 列傳
        for l in head[:4]:
            if l.startswith('**'):
                if '紀' in l or '纪' in l:
                    return '本纪'
                if '表' in l:
                    return '表'
                if '書' in l or '书' in l:
                    return '志'
                if '世家' in l:
                    return '世家'
                if '傳' in l or '传' in l:
                    return '列传'
        return '其他'
    if re.search(r'目録|目錄|目次|上表|進表|考證|考証|攷證|卷.{0,4}考', joined[:80]):
        return '目录'
    if head and re.match(r'^御[製制]', head[0]):
        return '目录'
    if not re.search(r'[卷巻]', joined[:40]):
        return '其他'
    # 本纪：卷首前 8 行中有“本紀第/帝紀九/本紀二十七/高祖紀一/末帝紀上/宋本紀上第一”等
    for l in head[:8]:
        if len(l) <= 14 and re.search(r'[紀纪][上下]?[第苐]?[一二三四五六七八九十]*[上下]?$', l) and not re.search(r'[記记]', l):
            return '本纪'
    for l in head[:8]:
        if re.search(r'[志][第苐]|^志|考[第苐]', l) or re.match(r'^.{0,4}(禮|樂|律|曆|天文|五行|地理|刑法|食貨|藝文|祭祀|禮儀|輿服|選舉|職官|郡縣)志', l):
            return '志'
        if re.match(r'^(魏|蜀|吳)志[卷巻]', l):
            return '国志'
    for l in head[:8]:
        if re.search(r'表[第苐]', l):
            return '表'
    for l in head[:8]:
        if re.search(r'列[傳𫝊伝传]|[傳𫝊伝传][第苐]|列女[傳𫝊]|載記|世家', l):
            return '列传'
    return '其他'


CITY_CODE = {'曲阜': 'qufu', '长安': 'changan', '洛阳': 'luoyang', '开封': 'kaifeng', '南京': 'nanjing',
             '杭州': 'hangzhou', '北京': 'beijing', '成都': 'chengdu', '大同': 'datong',
             '邺城': 'yecheng', '上京': 'shangjing', '会宁': 'huining', '罗马': 'rome',
             '马德里': 'madrid', '华盛顿': 'washington', '贝尔格莱德': 'belgrade'}
