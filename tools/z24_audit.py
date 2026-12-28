# -*- coding: utf-8 -*-
"""缺漏审计：扫描二十四史全文（与抽取器相同卷目范围），统计尚未被现有记录覆盖的天象候选词。

用法: python z24_audit.py  -> 打印分组统计与样例，写出 data/output/audit_missing.json
"""
import os, re, sys, json, bisect, collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import z24

RAW = os.path.join(z24.OUT, 'records_raw.json')
OUT = os.path.join(z24.OUT, 'audit_missing.json')

GZ60 = [z24.norm(a + b) for a in '甲乙丙丁戊己庚辛壬癸' for b in '子丑寅卯辰巳午未申酉戌亥']
GZ_RE = re.compile('|'.join(GZ60))
NUM_PAT = r'(?:廿[一二三四五六七八九]?|卅[一二三四五六七八九]?|元|十[一二三四五六七八九]?|[一二三四五六七八九]|二十[一二三四五六七八九]?|三十[一二三四五六七八九]?)'

PLANETS = '太白|熒惑|歲星|歳星|填星|鎮星|辰星'
PL = '(?:' + PLANETS + ')'

# 候选天象词（分组）
PATTERNS = [
    # ---- 行星类 ----
    ('五星聚/合', re.compile('五星(?:聚|合|連珠|连珠|並聚|并聚|聚於|聚于|合於|合于|會於|会于|聚東井|聚于東井|聚東|晨見|夕見|逆行|失行|變色)')),
    ('五星(其他)', re.compile('五星(?!聚|合|連珠|连珠|並聚|并聚|聚於|聚于|合於|合于|會於|会于|聚東井)|五星')),
    ('行星相合/相犯', re.compile(PL + '(?:與|与|及)' + PL + '(?:合|犯|斗|并|聚|相犯|相合|同舍|同度)|' + PL + '(?:合|犯|并|聚|斗)' + PL + '(?!辰)|' + PL + '(?:合|聚|相合|相犯|相去|相去若干尺)')),
    ('行星合/聚(单)', re.compile(PL + '(?:合|聚)(?:於|于|于)?')),
    ('行星見/變等', re.compile(PL + '(?:晝見|昼见|經天|经天|守|入|犯|凌|掩|逆行|退行|留|失行|出東方|出西方|出南方|出北方|出东|出西|見|见|變|变|現|现|沒|没|行|度)')),
    # ---- 日变 ----
    ('日中黑子/黑氣', re.compile('日(?:中|中有|裏|里有|內)?(?:黑子|黑氣|黑气|烏|乌|王字|有黑|生黑)')),
    ('日色變/無光', re.compile('日(?:色|赤|青|白|黃|黄|變|变|無光|无光|無色|无色|有光|光|如血|如赭|如紫|如虹|闇|暗|晦|忽變|忽变)')),
    ('日暈/珥/虹', re.compile('日(?:暈|晕|重暈|重晕|有兩珥|有兩珥|兩珥|两珥|珥|抱|背|戴|生齒|生背氣|中有道|有五色|有黃氣|有赤氣|有白氣|有青氣|有黑氣)')),
    ('白虹貫日', re.compile('(?:白)?虹(?:貫|贯|抱|繞|绕|彌|弥|見|见|出)日|虹蜺(?:貫|贯|抱|繞|绕|見|见)|(?:白)?虹蜺')),
    ('日鬥/日再中', re.compile('日(?:鬥|斗|再中|反|去而復還|去而复还|五色|變白|分為|分为|相摩|相擊|相击)')),
    # ---- 月变 ----
    ('月色變/無光/重輪', re.compile('月(?:變色|变色|赤|青|白|黃|黄|無光|无光|無色|无色|重輪|重轮|有芒角|生齒|生齿|出東|出西|出南|出北|離|离|行|掩|暈|晕|重暈|重晕|有兩珥|兩珥|两珥|珥|生背氣|有光|如盤|如盘|大如|大於|大于|小於|小于)')),
    ('月犯/掩行星', re.compile('月(?:犯|掩|食|蝕|蚀|入|淩|凌|貫|贯|經|经|當|当|逼|近)' + PL)),
    ('月犯星宿', re.compile('月(?:犯|掩|食|蝕|蚀|入|淩|凌|貫|贯|經|经|在|守)(?:角|亢|氐|房|心|尾|箕|斗|牛|女|虛|虚|危|室|壁|奎|婁|娄|胃|昴|畢|毕|觜|參|参|井|鬼|柳|星|張|张|翼|軫|轸|大角|南斗|牽牛|牵牛|織女|织女|天市|太微|紫微|軒轅|轩辕|心宿|房宿|畢宿|昴宿|箕宿|斗宿|牛宿|女宿|虛宿|危宿|室宿|壁宿|奎宿|婁宿|胃宿|觜宿|參宿|井宿|鬼宿|柳宿|張宿|翼宿|軫宿)')),
    # ---- 星变 ----
    ('星晝見/眾星', re.compile('(?:眾星|众星|列星|恒星|星)?(?:晝見|昼见)|星(?:常|多)?(?:明|見|见|隕|陨|墜|坠|搖|摇|動|动|流|變|变)')),
    ('星孛/彗(無星字)', re.compile('彗(?:出|見|见|晨見|晨见|夕見|夕见|掃|扫|犯|入|行|逆行|孛|星)|孛(?:于|於|出|見|见|犯|入|氣|气)')),
    ('瑞星/景星', re.compile('景星|瑞星|德星|景雲|景云|慶雲|庆云|含譽|含誉|周伯|格澤|格泽|歸邪|归邪')),
    ('妖星/天狗/枉矢', re.compile('天狗|枉矢|天鼓|天棓|天槍|天枪|天荊|天荆|天攙|天搀|天衝|天冲|天猾|天翼|國皇|国皇|天雞|天鸡|頓頑|顿顽|長庚|长庚|蓬星|蚩尤旗|天裂|天開|天开|天鳴|天鸣|天雨|隕石|陨石|石隕|石陨')),
    ('星隕/隕如雨', re.compile('星隕|星陨|隕星|陨星|星墜|星坠|隕如雨|陨如雨|星如雨|星隕如雨|星流|星流如雨')),
    # ---- 其他 ----
    ('天鼓/天鳴/雷', re.compile('天鼓鳴|天鼓鸣|天鳴|天鸣|天震|天裂|天開|天开|天光|天有聲|天有声|天有光|天無雲|天无云|無雲而雷|无云而雷|天火')),
    ('地震/地陷', re.compile('地震|地動|地动|地陷|地裂')),
]

# 常见占文/理论词线索（仅用于分组展示，不用于过滤）
def main():
    raw = json.load(open(RAW, encoding='utf-8'))['records']
    # 已覆盖位置：按卷
    cov = collections.defaultdict(list)
    for r in raw:
        cov[(r['book'], r['juan'])].append(r['pos'])
    for k in cov:
        cov[k].sort()

    def covered(book, juan, pos, win=10):
        arr = cov.get((book, juan))
        if not arr:
            return False
        i = bisect.bisect_left(arr, pos - win)
        return i < len(arr) and arr[i] <= pos + win

    era_cache = z24.era_table()
    era_alt = '|'.join(re.escape(n) for n in sorted(set(era_cache), key=len, reverse=True))
    GZ_TAIL = set('有大小夜晨昏星晝白長流隕彗孛客')

    result = collections.OrderedDict()
    samples = collections.defaultdict(list)
    total = collections.Counter()
    for book in z24.BOOKS:
        for f in z24.juan_files(book['id']):
            juan = z24.juan_no(f)
            kind = z24.classify_juan(f, book['key'])
            if kind == '国志':
                kind = '本纪' if juan <= 4 else '列传'
            if kind in ('目录', '列传'):
                continue
            raws = open(f, encoding='utf-8', errors='replace').read()
            txt_orig, marks = z24.clean_with_pages(raws)
            txt = z24.norm(txt_orig)
            # 日期锚点：年号年/年/月/干支
            anchors = []
            for m in re.finditer(r'(' + era_alt + r')' + NUM_PAT + r'年', txt):
                anchors.append(m.start())
            for m in re.finditer(r'(' + NUM_PAT + r')年', txt):
                anchors.append(m.start())
            for m in re.finditer(r'(?:閏|闰)?(?:正月|冬月|十一月|十二月|[二三四五六七八九十]月)', txt):
                anchors.append(m.start())
            for m in re.finditer(GZ_RE, txt):
                anchors.append(m.start())
            anchors = sorted(set(anchors))

            def anchor_ok(pos, win=14):
                k = bisect.bisect_right(anchors, pos) - 1
                return k >= 0 and (pos - anchors[k]) <= win

            for gname, pat in PATTERNS:
                last = -1
                for m in pat.finditer(txt):
                    if m.start() < last:
                        continue
                    last = m.end()
                    if covered(book['key'], juan, m.start()):
                        continue
                    total[gname] += 1
                    if len(samples[gname]) < 14 and anchor_ok(m.start()):
                        seg = re.sub(r'&KR\d+;', '', txt_orig[max(0, m.start() - 22): m.start() + 24]).replace('\n', ' ')
                        samples[gname].append('%s %s卷%d @%d：%s' % (book['key'], kind, juan, m.start(), seg))
    print('==== 未覆盖候选词统计（全部出现） ====')
    for gname, _ in PATTERNS:
        print('%-18s %5d' % (gname, total[gname]))
    print()
    for gname, _ in PATTERNS:
        print('#### %s  (共 %d)' % (gname, total[gname]))
        for s in samples[gname][:10]:
            print('   ', s)
        print()
    json.dump(dict(total=dict(total), samples={k: v for k, v in samples.items()}),
              open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
