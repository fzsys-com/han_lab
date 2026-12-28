# -*- coding: utf-8 -*-
"""扫描二十四史全文，抽取十五类天象记载，并用年号状态机推定纪年。

覆盖：日食、月食、彗星、客星、流星、五星、五星聚、月犯星、日变、月变、妖星、天变、瑞星、星见、中星。
上古/夏（三皇五帝至仲康）的追述另由 extract_ancient() 按规则抽取（无绝对纪年，留空待推算）。

用法: python z24_extract.py  -> 写出 data/output/records_raw.json
"""
import os, re, sys, json, bisect, collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import z24

OUT = os.path.join(z24.OUT, 'records_raw.json')

GZ = [z24.norm(a + b) for a in '甲乙丙丁戊己庚辛壬癸' for b in '子丑寅卯辰巳午未申酉戌亥']
# 正确的六十甲子顺序
STEMS = list('甲乙丙丁戊己庚辛壬癸')
BRANCH = list('子丑寅卯辰巳午未申酉戌亥')
GZ60 = []
for i in range(60):
    GZ60.append(STEMS[i % 10] + BRANCH[i % 12])
GZ60 = [z24.norm(x) for x in GZ60]
# 四库本常见异体：地支“卯”多写作“夘”（如 辛夘、丁夘、癸夘），归入同一干支
GZ_LOOKUP = {}
for _i, _g in enumerate(GZ60):
    GZ_LOOKUP[_g] = _i
    if '卯' in _g:
        GZ_LOOKUP[_g.replace('卯', '夘')] = _i
GZ_RE = re.compile('|'.join(sorted(GZ_LOOKUP, key=len, reverse=True)))

CN_NUM = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}
NUM_PAT = r'(?:廿[一二三四五六七八九]?|卅[一二三四五六七八九]?|元|十[一二三四五六七八九]?|[一二三四五六七八九]|二十[一二三四五六七八九]?|三十[一二三四五六七八九]?)'
YEAR_EXPR = r'(?:' + NUM_PAT + r')'


def parse_cn_num(s):
    """'元'->1, '十二'->12, '廿五'->25, '卅'->30"""
    s = s.replace('元', '一')
    if s.startswith('廿'):
        return 20 + (CN_NUM.get(s[1:], 0) if len(s) > 1 else 0)
    if s.startswith('卅'):
        return 30 + (CN_NUM.get(s[1:], 0) if len(s) > 1 else 0)
    if '十' in s:
        a, _, b = s.partition('十')
        tens = CN_NUM.get(a, 1) if a else 1
        ones = CN_NUM.get(b, 0) if b else 0
        return tens * 10 + ones
    return CN_NUM.get(s, 0)


def parse_cn_month(s):
    """'正'->1, '十二'->12, '正月'...输入含'月'的字符串"""
    s = s.replace('月', '')
    if s == '正':
        return 1
    if s == '冬':
        return 11
    return parse_cn_num(s)


# 年号/年份/月份 正则
PLANET_RX = '(?:太白|熒惑|歲星|歳星|填星|鎮星|(?<![甲乙丙丁戊己庚辛壬癸])辰星)'
# 星宿/星官名（月犯星目标；含行星）
STAR_RX = (r'(?:' + PLANET_RX + r'|角|亢|氐|房|心|尾|箕|斗|牛|女|虛|虚|危|室|壁|奎|婁|娄|胃|昴|畢|毕|觜|參|参|井|鬼|柳|星|張|张|翼|軫|轸'
           r'|大角|南斗|牽牛|牵牛|織女|织女|天市|太微|紫微|軒轅|轩辕|建星|天弁|河鼓|左旗|右旗|天田|離宮|离宫|羽林|壘壁|垒壁|天街|天關|天关'
           r'|五車|五车|文昌|北斗|北極|北极|北辰|招搖|招摇|攝提|摄提|貫索|贯索|七公|帝座|天庭|天紀|天纪|天江|天龠|天籥|天溷|天潢|天苑|天園|天园'
           r'|天倉|天仓|天囷|天廩|天廪|天節|天节|九斿|天壘城|天垒城|天錢|天钱|天網|天网|天雞|天鸡|外屏|芻藁|刍藁|天船|天讒|天谗|積尸|积尸'
           r'|質星|质星|鉞星|钺星|距星|附耳|天狼|弧矢|天社|天稷|天門|天门|天梁|天柱|天床|天闕|天阙|天市垣|天街星|天牢|天田星|天園星|天苑星'
           r'|心大星|心距星|軒轅大星|大角星|大火|天紀星|天江星|天籥星|天關星)')
STAR_QUAL = r'(?:中央大星|距星|大星|後星|後大星|前星|東南星|西南星|東北星|西北星|第一星|第二星|第三星|第四星|中星|五星|星)?'


def build_patterns(era_names):
    era_alt = '|'.join(re.escape(n) for n in sorted(set(era_names), key=len, reverse=True))
    pat_era = re.compile('(' + era_alt + ')(' + YEAR_EXPR + ')年') if era_alt else None
    pat_bare = re.compile('(' + YEAR_EXPR + ')年')
    pat_month = re.compile('(閏|闰)?(正月|冬月|十一月|十二月|[二三四五六七八九十]月)')
    pat_ecl = re.compile('日有[食蝕]之|日蝕|日食|日(?:當|当|應|应|宜)[食蝕]')
    # 多类型天象：月食 / 彗星(含孛) / 客星 / 流星(含星隕) / 五星(行星)
    pat_moon = re.compile('月(?:有)?[食蝕]之?|月(?:當|当|應|应|宜)[食蝕]之?')
    pat_comet = re.compile('彗星|(?:有)?星孛(?:于|於)?|孛星|孛(?:于|於)|長星|蓬星|蚩尤旗|彗(?:晨見|夕見|出|見|见|掃|扫|犯|入|行|逆行|孛|芒|長|长)')
    pat_guest = re.compile('客星')
    pat_meteor = re.compile('流星|星流(?:如雨|霞散|旁午|百枚)?|星隕(?:如雨|為石)?|隕星|星墜(?:如雨)?|星如雨|隕石|石隕|星散')
    pat_planet = re.compile(PLANET_RX + '(?:晝見|昼見|昼见|經天|经天|守|入|犯|凌|淩|掩|逆行|退行|留|失行|出東方|出西方|出南方|出北方|出东|出西|行在|行入|行|合|聚|相合|相犯|斗|經|经|過|过|去|離|离|乘|舍|居|在|出|夕見|晨見|晝出|移|進|進退|退|搖|摇|動|动|失|變|变|見|见|現|现)')
    # ---- 增补：五星聚（五星聚合 + 多行星合聚/相犯）----
    pat_plgather = re.compile('五星(?:聚|合|連珠|连珠|並聚|并聚|并集|聚合|聚舍|聚於|聚于|合於|合于|會於|会于|聚東|合東)')
    pat_planet2 = re.compile(PLANET_RX + '(?:、|及|與|与)?' + PLANET_RX + '(?:(?:、|及|與|与)?' + PLANET_RX + ')?(?:聚|合|並聚|并聚|相合|相犯|合於|合于|聚於|聚于|斗|犯|相去|同舍|同度)')
    pat_planet5 = re.compile('五星(?:晝見|昼見|昼见|經天|经天|互經天|逆行|失行|變色|变色|失常|不行|見|见|出|入|犯|守)')
    # ---- 增补：月犯星（月掩/犯行星与星宿）----
    pat_moonstar = re.compile('月(?:又|復|复|再)?(?:犯|掩|奄|食|蝕|蚀|入|淩|凌|貫|贯|經|经|當|当|逼|近|守|侵|觸|触)' + STAR_RX + STAR_QUAL)
    # ---- 增补：日变（黑子黑气、日色、日晕珥、多日、白虹贯日等）----
    pat_sunvar = re.compile(
        '日(?:中|中有|中有若)?(?:黑子|黑氣|黑气|黒子|黒氣|烏|乌|王字|飛燕|飞燕|若飛燕|若飞燕)'
        '|日(?:色[赤青白黃黄黑]?|色變|赤如血|赤如赭|青白|無光|无光|無色|无色|無景|无景|如血|如赭|如紫|闇|暗|變|变|光四散|光散|有光|光四射|光四照)'
        '|日(?:暈|晕|重暈|重晕|再重|三重|五重|有暈|有晕|有兩珥|有兩珥|兩珥|两珥|珥|抱|背|戴|有背|有璚|生背氣|有黃氣|有赤氣|有白氣|有五色|有彩|生齒|有兩黑|有黑方)'
        '|(?:三日|二日|兩日|两日|數日|数日)(?:並出|并出|竝出|相承|相見|相击|相擊|相摩|相盪|相荡|同出|並照|并照|並行|并行)'
        '|日有(?:兩|两|二|三|四|五|六|七|八|九|十|重|再)|日鬥|日斗|日再中'
        '|(?:白)?虹(?:貫|贯|抱|繞|绕|彌|弥|見|见|出|垂|下)?日|虹蜺|虹霓|白虹|虹見|虹见|虹出|虹貫|虹贯')
    # ---- 增补：月变 ----
    pat_moonvar = re.compile(
        '(?<![正一二三四五六七八九十冬閏闰])月(?:色[赤青白黃黄黑]?|色變|變色|变色|無光|无光|無色|无色|重輪|重轮|有芒角|芒角|生齒|生齿|暈|晕|重暈|重晕|有暈|有晕|有兩珥|有兩珥|兩珥|两珥|珥|背氣|背气|有五色|五色'
        '|大如|大於|大于|小於|小于|失行|失常|逆行|生足|生毛|生爪|有光|如盤|如盘)')
    # ---- 增补：妖星 / 天变 / 瑞星 / 星见 ----
    pat_yao = re.compile('天狗|枉矢')
    pat_tianbian = re.compile(
        '天裂|天開(?!殿|宮|宫|门|門|寺|觀|观|府|元|寶|宝|運|运)|天鳴|天鸣|天火|天有聲|天有声|天有光|天無雲|天无云|無雲而雷|无云而雷|天鼓鳴|天鼓鸣|天鼓震|天鼓有聲|天鼓有声'
        '|天雨(?:血|毛|白毛|氂|白氂|黍|粟|土|灰|沙|塵|尘|金|銀|银|錢|钱|豆|麥|麦|草|魚|鱼|肉|木|石|玉|桂|雪|雹|霧|雾)')
    pat_ruixing = re.compile('景星|瑞星|德星|含譽|含誉|周伯')
    pat_starview = re.compile('(?:眾星|众星|列星)(?:晝見|昼见)|老人星見|老人星见|(?<![太熒歲歳填鎮辰白景])星(?:皆|盡|尽)?(?:晝見|昼见)')
    ev_pats = [('comet', pat_comet), ('guest', pat_guest), ('meteor', pat_meteor), ('planet', pat_planet),
               ('plgather', pat_plgather), ('planet2', pat_planet2), ('planet5', pat_planet5),
               ('moonstar', pat_moonstar), ('sunvar', pat_sunvar), ('moonvar', pat_moonvar),
               ('yao', pat_yao), ('tianbian', pat_tianbian), ('ruixing', pat_ruixing), ('starview', pat_starview)]
    return pat_era, pat_bare, pat_month, pat_ecl, pat_moon, ev_pats


QUAL_SEQ = ['不盡如鉤', '不盡如鈎', '白晝如夜', '白晝晦', '晝如夜', '晝晦', '大食', '少食', '食既', '既盡',
            '不虧', '不亏', '不食', '不蝕', '不亏', '星見', '如鉤', '如鈎', '如月', '不見', '既', '盡', '晦']


def phenomenon_at(txt, pos, phrase):
    """从原文提取关键天象断言，如「日有食之」「日有食之既」「日食白晝如夜」。"""
    out = phrase or ''
    rest = txt[pos + len(phrase): pos + len(phrase) + 8] if phrase else ''
    for q in QUAL_SEQ:
        if rest.startswith(q):
            out += q
            break
    # 去掉紧随其后的标点/空白
    return out.strip('，。；：、 ') or phrase


CHUNQIU_GONG = {'隐公', '桓公', '庄公', '闵公', '僖公', '文公', '宣公', '成公', '襄公', '昭公', '定公', '哀公', '严公'}

OBS_CN = {'ecl': '日食', 'moon': '月食', 'comet': '彗星', 'guest': '客星', 'meteor': '流星', 'planet': '五星',
          'plgather': '五星聚', 'moonstar': '月犯星', 'sunvar': '日变', 'moonvar': '月变',
          'yao': '妖星', 'tianbian': '天变', 'ruixing': '瑞星', 'starview': '星见', 'zhongxing': '中星'}
LOOSE_KINDS = ('comet', 'guest', 'meteor', 'planet', 'plgather', 'moonstar', 'sunvar', 'moonvar',
               'yao', 'tianbian', 'ruixing', 'starview')
GZ_TAIL_CHARS = set('有大小夜晨昏星晝白長流隕彗孛客黑赤青黃蒼虹暈珥如')


GZ_SET = set(GZ_LOOKUP)
PLANET_NAMES = ('太白', '歲星', '熒惑', '填星', '鎮星', '辰星', '歳星')
MOON_QUAL = ['以山色遮映不見', '云隂不見', '云陰不見', '隂雲不見', '陰雲不見', '雲隂不見', '雲陰不見',
             '雲隂蔽之', '雲陰蔽之', '隂雲蔽之', '陰雲蔽之', '有云障之', '云障之', '有雲障之', '雲障之',
             '不虧', '不亏', '不食', '不蝕', '食既', '既盡', '旣', '既', '盡']


def clause_astro(txt, pos, maxlen=14, era_re=None):
    """新类型天象的断言截取：保留 日/月 等词（不被“日”截断），止于标点、占、干支、年号、数字年月、者/從/是。"""
    seg = txt[pos: pos + maxlen]
    cut = len(seg)
    m = re.search(r'[，。；：、,.;:!?]', seg)
    if m:
        cut = min(cut, m.start())
    for m in re.finditer(r'[元一二三四五六七八九十廿卅]+年', seg):
        if m.start() >= 3:
            cut = min(cut, m.start())
            break
    for m in re.finditer(r'(?:正|冬|[一二三四五六七八九十]{1,2})月', seg):
        if m.start() >= 3:
            cut = min(cut, m.start())
            break
    for i in range(1, cut):
        ch = seg[i]
        if ch == '占' or (i >= 2 and seg[i:i + 2] == '京房'):
            cut = i
            break
        if ch in '者從从是罷罢遂乃詔诏' and i >= 3:
            cut = i
            break
        if ch == '而' and i >= 3:
            cut = i
            break
        if i >= 3 and seg[i:i + 2] in GZ_SET:
            cut = i
            break
        if era_re is not None and i >= 2 and era_re.match(seg, i):
            cut = i
            break
    out = seg[:cut].strip('，。；：、 ')
    return out or txt[pos: pos + 2]


def clause_phenomenon(txt, pos, maxlen=12, era_re=None):
    """截取现象短语起的完整断言（止于标点/年月日/干支/占曰/年号），如「彗星見于東方」「星孛于大角」。"""
    seg = txt[pos: pos + maxlen]
    cut = len(seg)
    m = re.search(r'[，。；：、,.;:!?]', seg)
    if m:
        cut = m.start()
    base = len(seg) - len(seg.lstrip())  # = 0
    # 短语本身的长度由调用者通过 maxlen 前的自然边界推断：至少保留到出现停用字之前
    for i in range(1, cut):
        if seg[i] in '年月日占':
            cut = i
            break
        if i >= 3 and seg[i:i + 2] in GZ_SET:
            cut = i
            break
        if era_re is not None and era_re.match(seg, i):
            cut = i
            break
    out = seg[:cut]
    out = re.sub(r'[春夏秋冬一二三四五六七八九十閏]+$', '', out)
    return out.strip('，。；：、 ') or txt[pos: pos + 2]


def moon_phenomenon(txt, pos, phrase):
    rest = txt[pos + len(phrase): pos + len(phrase) + 8]
    for q in MOON_QUAL:
        if rest.startswith(q):
            return phrase + q
    return phrase


def gz_before_loose(text, pos):
    """非日食类天象：允许干支与现象之间夹少量修饰字（大/有/夜/星/流…）。"""
    pre = text[max(0, pos - 8):pos]
    for i in range(len(pre) - 2, -1, -1):
        g = pre[i:i + 2]
        if g in GZ_LOOKUP:
            tail = pre[i + 2:]
            if len(tail) <= 4 and all(ch in GZ_TAIL_CHARS for ch in tail):
                return GZ_LOOKUP[g]
    return None


def text_context(text, pos, back=30, fwd=18):
    seg = text[max(0, pos - back): min(len(text), pos + fwd)]
    return re.sub(r'&KR\d+;', '', seg)   # 去除 Kanripo 缺字占位标记


def ganzhi_before(text, pos):
    """在日食短语前寻找干支(+朔晦)。返回 (gz_index 或 None, phase, phrase_start)"""
    pre = text[max(0, pos - 12):pos]
    # 优先匹配 干支 + 阶段
    m = re.search(r'(先晦一日|先晦二日|先晦|朔|晦|二日|三日)?$', '')
    for i in range(len(pre)):
        g = pre[i:i + 2]
        if g in GZ_LOOKUP:
            gz = GZ_LOOKUP[g]
            tail = pre[i + 2:]
            phase = None
            if tail == '':
                phase = 'none'
            elif tail in ('朔',):
                phase = '朔'
            elif tail in ('晦',):
                phase = '晦'
            elif tail == '先晦一日' or tail == '先晦':
                phase = '先晦一日'
            elif tail == '先晦二日':
                phase = '先晦二日'
            elif tail in ('二日',):
                phase = '二日'
            elif tail in ('三日',):
                phase = '三日'
            elif tail in ('朔日',):
                phase = '朔'
            elif tail in ('晦日',):
                phase = '晦'
            elif tail in ('望', '望日'):
                phase = '望'
            if phase is not None:
                return gz, phase, pos - (len(pre) - i)
    return None, None, None


# 汉书早期帝纪初始年号（juan 标题 → 初始年号）
HAN_INIT = [('高帝', '高帝'), ('惠帝', '惠帝'), ('高后', '高后'), ('文帝', '文帝'), ('景帝', '景帝')]


def juan_initial_state(book, head):
    """对汉书本纪：根据卷首标题判定初始（伪）年号；其他书返回 None"""
    if book['key'] == '汉书':
        joined = '|'.join(head[:8])
        for k, era in HAN_INIT:
            if k + '紀' in joined:
                return era
    return None


DBG = bool(os.environ.get('Z24_DEBUG'))


def shiji_dyn(chap):
    """《史记》无年号体系：按篇目（本纪/年表/世家）给早期天象归朝代。chap 为 norm 后（简体）篇题。"""
    if not chap:
        return None
    if '世家' in chap:
        if re.search('韩世家|韓世家|赵世家|趙世家|魏世家|田敬仲完', chap):
            return 'ZHANGUO'
        if re.search('楚元王|荆燕|荊燕|齐悼惠|齊悼惠|萧相国|蕭相国|曹相国|留侯|陈丞相|陳丞相|绛侯|絳侯|梁孝王|五宗|三王', chap):
            return 'XI_HAN'
        return 'CHUNQIU'
    if '年表' in chap:
        return 'ZHANGUO' if re.search('六国|六國', chap) else 'CHUNQIU'
    if '本纪' in chap or '本紀' in chap:
        if re.search('高祖|吕太后|呂太后|孝文|孝景|孝武', chap):
            return 'XI_HAN'
        return 'QIN'
    return None


def parse_juan(book, fname, juan, kind, era_cache, stats, carry=None):
    raw = open(fname, encoding='utf-8', errors='replace').read()
    txt_orig, marks = z24.clean_with_pages(raw)
    txt = z24.norm(txt_orig)                      # 逐字 1:1 映射，长度与 txt_orig 相同
    mark_pos = [p for p, _ in marks]
    head = z24.juan_head(fname)
    juan_title = '·'.join(x for x in head[:7] if x)[:70].replace('¶', '')
    # 志（书志/天象志等）是跨朝代编年汇编，可引前代年号与本朝文明；纪传则限于本书朝代
    treatise = kind in ('志', '其他', '国志')
    allow = set(book['dyns'])
    if treatise:
        allow = set(z24.DYN_LABEL.keys()) | {'CHUNQIU'}
    era_table = z24.era_table()
    era_names = [n for n, v in era_table.items() if any(c[2] in allow for c in v)]
    pat_era, pat_bare, pat_month, pat_ecl, pat_moon, ev_pats = build_patterns(era_names)
    era_re = re.compile('|'.join(re.escape(n) for n in sorted(set(era_names), key=len, reverse=True))) if era_names else None
    era_orig = set()
    for _e in z24.load_eras():
        _cs = era_table.get(z24.norm(_e['name']), [])
        if any(c[2] in allow for c in _cs):
            era_orig.add(_e['name'])
    era_re_orig = re.compile('|'.join(re.escape(n) for n in sorted(era_orig, key=len, reverse=True))) if era_orig else None

    state = dict(era=None, era_start=None, era_end=None, dynd=None, year=None, era_year=None, month=None, leap=False,
                 year_src=None, era_tok_pos=-999, last_year_pos=-999)
    if book['key'] == '史记':
        # 史記无年号纪年体系，只抽取词条，不定年
        pass
    init = juan_initial_state(book, z24.juan_head(fname))
    if init:
        state['era'] = init
        _c = z24.era_table().get(init, [(None, None, None)])[0]
        state['era_start'] = _c[0]
        state['era_end'] = _c[1]
        state['dynd'] = 'XI_HAN'
    elif carry and not treatise and carry.get('era_start') is not None:
        # 卷首无年号时，继承上一卷的年号（仅继承纪元起点，年份待本卷明示）
        state['era'] = carry['era']
        state['era_start'] = carry['era_start']
        state['era_end'] = carry.get('era_end')
        state['dynd'] = carry['dynd']

    tokens = []  # (pos, kind, match)
    era_spans = []
    if pat_era is not None:
        for m in pat_era.finditer(txt):
            tokens.append((m.start(), 'era', m))
            era_spans.append((m.start(), m.end()))
    for m in pat_bare.finditer(txt):
        # 年号词内部的数字（如“建隆元年”的“元年”）不再作为独立的年份标记
        if any(a <= m.start() < b for a, b in era_spans):
            continue
        tokens.append((m.start(), 'bare', m))
    for m in pat_month.finditer(txt):
        tokens.append((m.start(), 'month', m))
    for m in pat_ecl.finditer(txt):
        tokens.append((m.start(), 'ecl', m))
    last_end = -1
    for m in pat_moon.finditer(txt):
        if m.start() < last_end:
            continue
        tokens.append((m.start(), 'moon', m))
        last_end = m.end()
    ev_cands = []
    for typ, pat in ev_pats:
        last_end = -1
        for m in pat.finditer(txt):
            if m.start() < last_end:            # 同类型重叠匹配（如「星孛于」内又匹配「孛于」）只取一个
                continue
            ev_cands.append((m.start(), m.end(), typ, m))
            last_end = m.end()
    # 同一位置被多个类型/长度命中（如「太白犯」与「太白犯填星」）：保留最长者
    by_pos = {}
    for c in ev_cands:
        p = c[0]
        if p not in by_pos or (c[1] - c[0]) > (by_pos[p][1] - by_pos[p][0]):
            by_pos[p] = c
    # 跨类型重叠（如「熒惑填星相合」被 planet2 整体命中、又在其内部「填星相合」被 planet 命中）：保留起点在前者
    last_e = -1
    for p in sorted(by_pos):
        c = by_pos[p]
        if p < last_e:
            continue
        tokens.append((c[0], c[2], c[3]))
        last_e = c[1]
    tokens.sort(key=lambda x: (x[0], 0 if x[1] == 'era' else 1))
    # 日期锚点位置（年号年/年/月/干支日）：非日食类天象须紧邻这些锚点，以滤去志书中的占文/历法理论文句
    anchors = [t[0] for t in tokens if t[1] in ('era', 'bare', 'month')]
    anchors += [m.start() for m in re.finditer(GZ_RE, txt)
                if txt[m.end():m.end() + 1] != '占']   # “乙巳占”为书名，非日期
    anchors.sort()

    def anchor_ok(pos, win=14, after=0):
        k = bisect.bisect_right(anchors, pos) - 1
        if k >= 0 and (pos - anchors[k]) <= win:
            return True
        if after:
            j = bisect.bisect_left(anchors, pos)
            if j < len(anchors) and (anchors[j] - pos) <= after:
                return True
        return False

    recs = []
    # 《史记》为纪传体通史、一文件含多篇：取记录前最近的「…本紀/…年表/…世家」篇题，用于给西周至秦汉之际天象归朝代
    shiji_heads = []
    if book['key'] == '史记':
        for _m in re.finditer('《([^》]{1,16})》', txt):
            _nm = _m.group(1)
            if re.search('本纪|本紀|年表|世家', _nm):
                shiji_heads.append((_m.start(), _nm))

    def shiji_chapter(pos):
        ch = None
        for p, nm in shiji_heads:
            if p <= pos:
                ch = nm
            else:
                break
        return ch

    for pos, kind_t, m in tokens:
        if kind_t == 'era':
            name, ys = m.group(1), m.group(2)
            if DBG: print('  ERA?', pos, m.group(0), 'state', state['era'], state['era_year'], state['year'])
            y = parse_cn_num(ys)
            cands = [c for c in era_table[name] if c[2] in allow]
            if not cands:
                continue
            # 特殊：汉书本纪 文帝/景帝 的“後元”“中元”
            if book['key'] == '汉书' and name in ('後元', '后元', '中元') and state['era'] in ('文帝', '景帝'):
                pseudo = {'文帝': {'后元': -162, '後元': -162}, '景帝': {'中元': -148, '后元': -142, '後元': -142}}[state['era']]
                start = pseudo[name]
                state.update(era=state['era'] + name, era_start=start, era_end=start + 6, dynd='XI_HAN',
                             year=start + y - 1, era_year=y, year_src='explicit', era_tok_pos=pos, last_year_pos=pos)
                continue
            if treatise:
                # 志书：年号可前后跳（引述前代），取与当前年份最接近的候选年号实例
                if state['year'] is None:
                    chosen = cands[0]
                else:
                    chosen = min(cands, key=lambda c: abs(c[0] + y - 1 - state['year']))
            elif state['year'] is None:
                # 卷首/首见年号：优先本书主体王朝，避免把引述的别朝年号当作本卷起点
                pref = [c for c in cands if c[2] in book.get('main', [])] or cands
                chosen = pref[0]
            else:
                # 本纪为编年体：显式年号应向前推进（不得倒退，如光武纪追述“更始元年”）
                fwd = [c for c in cands if 0 <= c[0] + y - 1 - state['year'] <= 60]
                if not fwd:
                    continue
                chosen = min(fwd, key=lambda c: c[0] + y - 1 - state['year'])
            state.update(era=name, era_start=chosen[0], era_end=chosen[1], dynd=chosen[2], year=chosen[0] + y - 1, era_year=y,
                         year_src='explicit', era_tok_pos=pos, last_year_pos=pos)
            if DBG: print('     ->', state['era'], state['era_year'], state['year'])
        elif kind_t == 'bare':
            if state['era_start'] is None:
                continue
            # 秦/二世纪年不属汉纪年：如汉书本纪“秦二世元年…秦二年…秦三年…元年冬十月（汉元年）”
            if (pos > 0 and txt[pos - 1] == '秦') or txt[max(0, pos - 3):pos].endswith('二世'):
                continue
            # 防止与年号内数字重叠（如 “建隆元年” 已被 era 吃掉，此处不会重复匹配）
            ys = m.group(1)
            y = parse_cn_num(ys)
            if y < 1 or y > 45:
                continue
            ny = state['era_start'] + y - 1
            # 超出该年号行用年数上限者拒绝（防止年号滞留学生虚假年份）
            if state.get('era_end') is not None and ny > state['era_end'] + 1:
                continue
            if state['year'] is None:
                if y > 4:                                # 卷首/帝纪小传中的“後七年”等追述
                    continue
            elif not (ny > state['year'] and (ny - state['year'] <= 4 or (treatise and state.get('era') in CHUNQIU_GONG))):
                continue  # 志书引述《春秋》经按鲁公逐年罗列，纪年可跨多年（如僖公五年→十二年）
            state.update(year=ny, era_year=y, year_src='context', last_year_pos=pos)
        elif kind_t == 'month':
            leap = bool(m.group(1))
            mo = parse_cn_month(m.group(2))
            state['month'] = mo
            state['leap'] = leap
        elif kind_t == 'ecl':
            gz, phase, ph_start = ganzhi_before(txt, pos)
            if gz is None and not m.group(0).startswith('日有'):
                continue  # 日蝕/日食 必须紧邻干支，避免理论文句误收
            phen = phenomenon_at(txt_orig, pos, m.group(0))
        elif kind_t == 'moon':
            gz, phase, ph_start = ganzhi_before(txt, pos)
            if gz is None:
                continue  # 月食与日食同口径：必须紧邻干支日；历志算法/占文中的“月食”无干支，自然滤去
            _rest = txt[pos + len(m.group(0)): pos + len(m.group(0)) + 2]
            if any(_rest.startswith(pn) for pn in PLANET_NAMES):
                continue  # “月食填星/月食太白”=月掩行星，非月食
            phen = moon_phenomenon(txt_orig, pos, m.group(0))
        elif kind_t in LOOSE_KINDS:
            if not anchor_ok(pos, 14, 14 if kind_t in ('plgather', 'planet2', 'planet5') else 0):
                # 《史记》年表为表格，纪年数字单独成格（如“|三十二彗星見”），放宽为格首纪年数字
                if not (book['key'] == '史记' and kind == '表'
                        and re.search(r'\|[一二三四五六七八九十廿卅]+$', txt[max(0, pos - 8):pos])):
                    continue  # 须紧邻年月/干支日期锚点，滤去天文志星官占文与历志理论文句
            if m.end() < len(txt) and ('○' in txt[m.end(): m.end() + 8] or '不言' in txt[max(0, pos - 4): pos]):
                continue  # 四库考证/注文引述（“○按…”）或“不言五星聚”之类考辨，非观测记录
            if '占' in txt[max(0, pos - 5): pos]:
                continue  # 紧跟“占曰”的占辞（如“占曰枉矢所觸天下…”），非观测记录
            if kind_t == 'yao' and txt[pos:pos + 2] == '天狗' and txt[pos + 2:pos + 3] in ('云', '雲'):
                continue  # 谣谚中的“天狗云…”
            gz = gz_before_loose(txt, pos)
            phase = 'none' if gz is not None else None
            if kind_t == 'planet2':
                kind_t = 'plgather' if re.search('聚|合|並|并|連珠|會|会', m.group(0)) else 'planet'
            elif kind_t == 'planet5':
                kind_t = 'planet'
            if kind_t == 'plgather':
                _ctx = txt[max(0, pos - 45): pos + 30]
                if ('上元' in _ctx or '元紀' in _ctx or '元纪' in _ctx or '七政' in _ctx
                        or '麟徳' in _ctx or '麟德' in _ctx):
                    continue  # 历法上元积年（日月五星聚于虚度）的理论构造，非观测记录
            ml = 16 if kind_t in ('planet', 'plgather') else (14 if kind_t in ('moonstar', 'sunvar', 'moonvar') else 12)
            phen = clause_astro(txt_orig, pos, ml, era_re_orig)
            if kind_t == 'plgather' and phen.startswith('五星'):
                _m2 = re.match('^五星(?:聚|合|會|会|連珠|並聚|并聚)(?:舍|[于於][\u4e00-\u9fff]{1,2}|見[于於][\u4e00-\u9fff]{1,2})?', phen)
                if _m2 and len(_m2.group(0)) >= 2:
                    phen = _m2.group(0)
        else:
            continue
        if kind_t not in ('ecl', 'moon') and kind_t not in LOOSE_KINDS:
            continue
        if book['key'] == '史记' and kind == '志':
            continue  # 《史记》八书（礼乐律历天官封禅等）为理论/占书，天象文句非纪事记录
        dyn_v = state['dynd']
        if book['key'] == '史记':
            dyn_v = shiji_dyn(shiji_chapter(pos))
        k = bisect.bisect_right(mark_pos, pos) - 1
        if k >= 0:
            pb_tag, pb_off = marks[k][1], pos - marks[k][0]
        else:
            pb_tag, pb_off = None, None
        rec = dict(
            book=book['key'], juan=juan, juan_title=juan_title, kind=kind, pos=pos,
            pb=pb_tag, pb_off=pb_off,
            era=(('鲁' + ('庄公' if state['era'] == '严公' else state['era'])) if (dyn_v == 'CHUNQIU' and state['era'] in CHUNQIU_GONG) else state['era']),
            era_year=state['era_year'], dyn=dyn_v,
            year=state['year'], month=state['month'], leap=state['leap'],
            gz=gz, gz_name=(GZ60[gz] if gz is not None else None), phase=phase,
            era_explicit=(state['year'] is not None and (pos - state['era_tok_pos'] <= 90)),
            year_src=state['year_src'],
            obs_type=OBS_CN[kind_t],
            phenomenon=phen,
            text=text_context(txt_orig, pos, 34, 16),
        )
        recs.append(rec)
        if gz is None:
            stats['no_gz'] += 1
    return recs, state


# ---------------------------------------------------------------- 上古天象（三皇五帝至夏，无绝对纪年）
# 二十四史中早于春秋的天象记载集中在：《史记·五帝本纪》尧典四仲中星；《后汉书·天文志》三皇五星连珠；
# 《晋书·律历志》颛顼五星会于天历营室；《宋书·符瑞志》黄帝/尧/舜景星、尧五星连珠、文王五星聚房、黄帝天雾；
# 《宋史》《新唐书》《元史》追述夏仲康日食（胤征“辰弗集于房”，大衍历推为仲康五年九月庚戌朔）。
# 无绝对公元纪年，year 留空，仅保留可考的年数/月/干支/朔，便于后续推算还原。
ANCIENT_RULES = [
    # (book_key, juan, obs_type, dyn, era, era_year, month, gz_name, phase, ev_key, regex, phenomenon)
    ('史记', 100, '中星', 'SHANGGU', '帝尧', None, None, None, None, None,
     r'(日中|日永|夜中|日短)[，,]?(星[鳥鸟火虛虚昴])', None),
    ('后汉书', 20, '五星聚', 'SHANGGU', '三皇', None, None, None, None, 'SHANGGU_SANHUANG_WUXING',
     r'(?:五星如連珠[，,]?日月如合璧|日月如合璧[，,]?五星如連珠)', '五星如连珠，日月如合璧'),
    ('晋书', 17, '五星聚', 'SHANGGU', '颛顼', None, None, None, None, 'SHANGGU_ZHUANXU_WUXING',
     r'五星[㑹会會]于天历[營营]室', '五星会于天历营室'),
    ('宋书', 27, '瑞星', 'SHANGGU', '黄帝', None, None, None, None, 'SHANGGU_HUANGDI_JINGXING',
     r'名曰景星', '景星'),
    ('宋书', 27, '瑞星', 'SHANGGU', '帝尧', None, None, None, None, 'SHANGGU_YAO_JINGXING',
     r'景星出翼', '景星出翼'),
    ('宋书', 27, '瑞星', 'SHANGGU', '帝舜', None, None, None, None, 'SHANGGU_SHUN_JINGXING',
     r'景星出房', '景星出房'),
    ('宋书', 27, '五星聚', 'SHANGGU', '帝尧', None, None, None, None, 'SHANGGU_YAO_WUXING',
     r'(?:日月如合璧[，,]?五星如連珠|五星如連珠[，,]?日月如合璧)', '日月如合璧，五星如连珠'),
    ('宋书', 27, '五星聚', 'SHANGGU', '周文王', None, None, None, None, 'SHANGGU_WENWANG_WUXING',
     r'五星聚房', '五星聚房'),
    ('宋书', 27, '天变', 'SHANGGU', '黄帝', 50, 7, '庚申', None, 'SHANGGU_HUANGDI_TIANWU',
     r'天霧三日三夜晝昏|天雾三日三夜昼昏', '天雾三日三夜昼昏'),
    ('宋史', 48, '日食', 'XIA', '仲康', None, 9, None, '朔', 'XIA_ZHONGKANG_SOLAR_ECLIPSE',
     r'乃季秋月朔辰弗集于房', '季秋月朔辰弗集于房'),
    ('新唐书', 27, '日食', 'XIA', '仲康', 5, 9, '庚戌', '朔', 'XIA_ZHONGKANG_SOLAR_ECLIPSE',
     r'仲康五年癸巳[歲岁嵗]九月庚戌朔日蝕在房二度', '仲康五年九月庚戌朔日蚀在房二度'),
    ('元史', 53, '日食', 'XIA', '仲康', 5, 9, '庚戌', '朔', 'XIA_ZHONGKANG_SOLAR_ECLIPSE',
     r'仲康[^。]{0,80}?九月庚戌朔', '仲康五年九月庚戌朔'),
    ('宋史', 75, '日食', 'XIA', '仲康', 5, 9, None, None, 'XIA_ZHONGKANG_SOLAR_ECLIPSE',
     r'上自夏仲康五年九月辰弗集于房', '夏仲康五年九月辰弗集于房'),
]


def extract_ancient():
    recs = []
    book_map = {b['key']: b for b in z24.BOOKS}
    cache = {}
    for (bkey, juan, obs_type, dyn, era, era_year, month, gz_name, phase, ev_key, rx, phen) in ANCIENT_RULES:
        ck = (bkey, juan)
        if ck not in cache:
            b = book_map[bkey]
            fname = os.path.join(z24.KANRIPO, b['id'] + '-master', '%s_%03d.txt' % (b['id'], juan))
            raw = open(fname, encoding='utf-8', errors='replace').read()
            txt_orig, marks = z24.clean_with_pages(raw)
            txt = z24.norm(txt_orig)
            cache[ck] = (fname, txt_orig, txt, marks, [p for p, _ in marks])
        fname, txt_orig, txt, marks, mark_pos = cache[ck]
        pat = re.compile(rx)
        for m in pat.finditer(txt):
            pos = m.start()
            ph = phen
            if ph is None:                      # 四仲中星：由捕获组拼出「日中星鸟」等
                ph = (m.group(1) + m.group(2)).replace('鳥', '鸟').replace('虛', '虚')
            gz = GZ_LOOKUP.get(gz_name) if gz_name else None
            ey, mo, phs = era_year, month, phase
            if ev_key == 'SHANGGU_HUANGDI_TIANWU':
                # 原文：“五十年秋七月庚申，天霧三日三夜晝昏”——年数/月/干支在句前
                pre = txt[max(0, pos - 16):pos]
                mm = re.search(r'([一二三四五六七八九十]+)年[秋冬]?([正一二三四五六七八九十]+)月(' + GZ_RE.pattern + ')$', pre)
                if mm:
                    ey = parse_cn_num(mm.group(1)); mo = parse_cn_month(mm.group(2))
                    gz = GZ_LOOKUP.get(mm.group(3))
            k = bisect.bisect_right(mark_pos, pos) - 1
            pb_tag, pb_off = (marks[k][1], pos - marks[k][0]) if k >= 0 else (None, None)
            rec = dict(
                book=bkey, juan=juan, juan_title='·'.join(x for x in z24.juan_head(fname)[:7] if x)[:70].replace('¶', ''),
                kind=z24.classify_juan(fname, bkey), pos=pos, pb=pb_tag, pb_off=pb_off,
                era=era, era_year=ey, dyn=dyn, year=None, month=mo, leap=False,
                gz=gz, gz_name=(GZ60[gz] if gz is not None else None), phase=phs if phs else 'none',
                era_explicit=False, year_src='ancient', obs_type=obs_type, phenomenon=ph,
                text=text_context(txt_orig, max(0, pos - 8), 70, 34),
                ancient=True, ev_key=(ev_key or ('SHANGGU_ZHONGXING_' + m.group(2))),
            )
            recs.append(rec)
    return recs

def main():
    allrecs = []
    stats = collections.Counter()
    era_cache = z24.era_table()
    for book in z24.BOOKS:
        fs = z24.juan_files(book['id'])
        carries = {}
        for f in fs:
            juan = z24.juan_no(f)
            kind = z24.classify_juan(f, book['key'])
            if kind == '国志':
                kind = '本纪' if juan <= 4 else '列传'
            if kind in ('目录', '列传'):
                continue
            grp = 'ji' if kind in ('本纪', '世家') else 'other'
            recs, state = parse_juan(book, f, juan, kind, era_cache, stats, carries.get(grp))
            if state.get('era_start') is not None and grp == 'ji':
                carries[grp] = dict(era=state['era'], era_start=state['era_start'], era_end=state.get('era_end'), dynd=state['dynd'])
            for r in recs:
                r['ok'] = r['gz'] is not None
            allrecs.extend(recs)
            if recs:
                stats[book['key']] += len(recs)
    anc = extract_ancient()
    allrecs.extend(anc)
    stats['上古'] = len(anc)
    for r in allrecs:
        r['ok'] = (r['gz'] is not None) or (r['obs_type'] not in ('日食', '月食')) or r.get('ancient')
    good = [r for r in allrecs if r['ok']]
    for i, r in enumerate(good):
        r['id'] = 'R%04d' % (i + 1)
    json.dump(dict(records=good, stats=dict(stats)),
              open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('total matched phrases', len(allrecs), 'with ganzhi', len(good), 'no_gz', stats['no_gz'])
    for b in z24.BOOKS:
        rs = [r for r in good if r['book'] == b['key']]
        n_yr = sum(1 for r in rs if r['year'] is not None)
        print('%-6s %4d  (可定年 %4d, 无年 %3d)' % (b['key'], len(rs), n_yr, len(rs) - n_yr))


if __name__ == '__main__':
    main()
