# 历史与历法研究工具

把《二十四史》里记载的天象（日食、月食、彗星、流星、五星、月犯星……共十五类）全部抽出来，
逐条做天文推算核验：能不能跟真实天象对上、差几天、月相合不合，再把同一事件在多部史书里的
重复记载合并成一条（选最可靠/最早的作主记录，其余书名列进「互证」）。

- 数据规模：**24 部史书、9632 条原始抽取 → 去重后 8081 条**
- 研究结论：**干支纪年在所考察的两汉记载中不存在日偏置 x 或年偏置 Δ**（详见 `docs/report.html`），
  所谓“干支纪年比公元纪年长数十年到数百年”的假设不成立；天象记录也都对应东亚（长安/洛阳等）可见天象，而非罗马。
- 版本校勘：主表底本为 Kanripo 四库全书本，另抓取中文维基文库二十四史（点校本／百衲本等非四库本）全文作对照：
  记录级标注每条记载与他本文字「同／异／缺」，逐卷字符级对校得 411,438 处差异事件，汇总为 **154,071 条差异条目**（另收录 14 条已公开报道/研究著录的四库篡改识别记录），见「四库全书勘误」标签页
- 交互界面：项目根目录 `index.html`，本地服务 `serve.py`

![大表](docs/screenshots/webui_main.png)

---

## 快速开始

```bash
# 1. 安装依赖（Python 3.10+）
pip install -r requirements.txt

# 2. 启动 WebUI（默认 http://127.0.0.1:8765/）
python serve.py            # 加 --open 自动打开浏览器；--port 9000 换端口
```

仓库中已包含跑好的数据产物（`data/output/`），只启动网页不需要重跑流水线。

> 注：原始外部数据源 `data/sources/`（Kanripo 全文、维基文库转储缓存、vendored 年号表仓库，共约 314 MB）未提交进 git，本地保留。重新生成流水线前需按「数据源」表自行拉取/抓取。

### 重新生成数据（可选）

```bash
python tools/z24_extract.py     # 扫描二十四史全文 → data/output/records_raw.json
python tools/z24_score.py       # 天文核验 + 去重互证 → data/output/records_scored.{json,csv,js}
python tools/z24_series.py      # 逐年推算日食/月食序列 → data/output/{ecl,lunar}_series.js

# 版本校勘（非四库对照本）：可选，仓库已含产物
python tools/ws_build.py            # 按需从维基文库转储抓取二十四史 → data/sources/wikisource/pages_{raw,clean}.json
python tools/z24_version.py         # 逐卷对校 + 记录级比对 → records_scored.*（增补 edition/ver/ver_diff）、collation.json
python tools/z24_collation_build.py # 汇总整理 → data/output/collation_ui.json / collation.js / collation.csv
```

## 永乐大典批次（四库全书本 vs 永乐大典残本）：可选，仓库已含产物

对照源为 huaxia-center-beta 项目的 `lib`（只读扫描，不写入该项目）：其中
`子/类书/永乐大典残本/` 为《永乐大典》残本 OCR 文本（对照方），带「钦定四库全书」
题名的 MD 为四库全书本（被校方）；`史/目录/` 下两本《永乐大典》书目著录不作正文。

```bash
.venv/bin/python tools/yongle_norm.py          # 只读归一化 → data/yongle_work/（gitignore）
.venv/bin/python tools/yongle_collation_build.py prep
gcc -O2 -o /tmp/yongle_anchor tools/yongle_anchor.c
/tmp/yongle_anchor index data/yongle_work/siku_files.txt data/yongle_work/index.bin
/tmp/yongle_anchor sort  data/yongle_work/index.bin data/yongle_work/index.sorted.bin
/tmp/yongle_anchor query data/yongle_work/index.sorted.bin data/yongle_work/yongle_files.txt data/yongle_work/hits.csv
.venv/bin/python tools/yongle_collation_build.py diff   # 锚定分段对齐 → data/output/yongle_collation.json
.venv/bin/python tools/z24_collation_build.py           # 合并批次 → collation_ui.json / collation.js / collation.csv
```

方法：8 字片段锚定（C 程序建索引）→ 偏移一致分段 → 窗口逐字对齐（ratio ≥ 0.85、
事件 ≤ 8 字、佐证阈值 ≥ 2~3 次）→ 与维基文库批次按（史书 + 类别 + 四库字 + 他本字）去重。
前端勘误表「批次」列可筛选：维基文库 / 永乐大典。

> 注意：永乐残本与四库本均源自 OCR 转录，误识/漏字/错字会产生假阳性异文，
> 该批次中相当一部分「识别出的篡改」实际只是 OCR 误差。已用质量与佐证阈值过滤
> 但仍有残留，视为待复核线索，后续逐条人工核对逐步修正。

其余可按需运行的研究脚本见下文「工具脚本」。

---

## 目录结构

```
han_lab/
├─ index.html            前端单页（大表 / 统计分析 / 四库全书勘误 / 方法说明），纯静态
├─ serve.py              本地静态服务启动脚本（ThreadingHTTPServer，默认 8765 端口）
├─ requirements.txt      Python 依赖
├─ README.md
├─ tools/                生成数据的脚本
│   ├─ z24.py            公共库：史书元数据、文本清洗、年号归一化、都城坐标
│   ├─ z24_extract.py    全文抽取十五类天象（含上古/夏追述规则）
│   ├─ z24_score.py      天文核验（配对/天象偏差值/月相偏差值/地点）+ 去重与互证
│   ├─ z24_series.py     日食/月食逐年序列（折线图用）
│   ├─ z24_catalog.py    日食目录 + 城市可见性（data/catalog_solar.csv）
│   ├─ z24_catalog_lunar.py 月食目录（data/catalog_lunar.csv）
│   ├─ z24_offset.py     E 级天象“年代指纹”偏置实验（已剔出 UI，脚本保留）
│   ├─ z24_audit.py      抽取漏检审计（audit_missing.json）
│   ├─ ws_fetch.py       维基文库 multistream 转储按需抓取库（HTTP Range + bz2 流缓存）
│   ├─ ws_build.py       抓取并清洗维基文库二十四史全文（非四库对照本）
│   ├─ z24_version.py    四库本 vs 他本：逐卷字符级对校 + 记录级异文比对
│   ├─ z24_collation_build.py  校勘条目汇总（合并计数、违碍避讳标记、公开记录并入）
│   ├─ cal.py / ephem_tools.py / emperors.py  历法换算、星历封装、年号—帝王查表
│   └─ ephem_ext.py      非食类星历复核（五星/月犯星/五星聚/星见，PyEphem）
│   └─ legacy/           早期验证偏置假说的一次性分析脚本（归档，不再维护）
├─ data/
│   ├─ eras.json          年号—公元年对照表（构建产物）
│   ├─ catalog_solar.csv  日食目录（-900…1660）+ 12 城及罗马可见性
│   ├─ catalog_lunar.csv  月食目录 + 13 城可见性
│   ├─ output/            流水线产物：records_raw / records_scored.{json,csv,js} / *_series.js / offset_exp.* / audit_missing.json
│   │                      + 校勘：collation_ui.json / collation.js / collation.csv
│   ├─ collation_public.json  14 条已公开的四库篡改/讳改识别记录（人工整理，均注出处）
│   └─ sources/           外部数据源（见下）
└─ docs/
   ├─ report.html         第一阶段研究报告：偏置假说的检验与否决
   └─ screenshots/        WebUI 截图
```

---

## 数据源

| 目录 | 来源 | 用途 |
|---|---|---|
| `data/sources/kanripo/` | Kanripo 四库全书本《二十四史》全文（KR2a0001…KR2a0038，带 `<pb:>` 页码标记；《史记》底本为 tls 非四库，已单独标注） | 天象记载原文、卷次、页码位置；校勘底本 |
| `data/sources/wikisource/` | 中文维基文库二十四史（点校本／百衲本系统，`pages_clean.json` 为清洗后纯文本，`pages_index.json`/`offsets.bin`/`pages_raw.json` 为抓取缓存） | 校勘对照本（非四库系统） |
| `data/sources/era_src/Linqiyu-0921_ChronoChina-main` | ChronoChina 年号表 | `data/eras.json` 年号—公元年对照 |
| `data/sources/era_src/frankslin_cn-era-main` | cn-era 中国历代年号 | 年号校补、时任帝王 |
| 天文计算 | `ephem`（PyEphem，内置星历） | 朔望、日月食、行星位置、月相 |

页码标记规则：Kanripo 文本中的 `<pb:…>` 在清洗阶段转成页码位置（`page` 字段），保留原书卷次与叶面。

---

## WebUI 功能

四个标签页：

1. **大表**：8081 条记录、23 个字段。支持全文搜索（原文/天象/年号/帝王/书名…），按史书、类型、朝代、
   状态、都城筛选，所有列可点表头排序（▲▼ 双三角），详情弹窗含原文前后文、互证书名、月相对照，右上角可下载 CSV。
   支持深链 `#R0001` 直达某条记录。
2. **统计分析**：
   - KPI 卡片（记录数、已配对、天象偏差 0、月相偏差 0 率、平均|偏差|、未配对明细、他书互证、上古待推算等）；
   - 天象偏差值 / 月相偏差值分段分布条形图；状态 / 明细 / 地点分布；各朝代天象数量柱状图（按已配对 / 未配对分色）；
   - 不同时间段各类天象数量折线图：「史书记载」与「天文推算」两条线，粒度 1 年 ~ 1000 年可调
     （日食/月食有星历推算线；其余十三类无星历，仅显示记载线）。
3. **四库全书勘误**：不限于天象的全书异文对照表。四库全书本（Kanripo）vs 他本（维基文库本），两本归一化简体并合并异体字形后逐字对校，
   按 改字 / 改字·违碍避讳 / 异文 / 他本多字 / 四库脱字 / 字形异体 分类；支持全文搜索、按史书与类别筛选、点表头排序、分页；
   默认视图列出全部自动校勘异文（隐藏「字形异体」）并置顶 14 条公开识别记录（来源标注于出处）。数据见 `collation.js` / `collation.csv`。
   另有第二批「永乐大典」：四库全书本（huaxia lib 只读扫描）vs《永乐大典》残本，批次列可筛选，折叠按批次分开聚合。
4. **方法说明**：十五类天象判据、版本与校勘、流水线、字段含义、去重规则、已知局限。

### 大表字段（24 列）

| 字段 | 说明 |
|---|---|
| `id` 编号 | 去重后的稳定编号（`R0001`…，按成书先后、卷次、位置重排） |
| `obs_type` 类型 | 日食 / 月食 / 彗星 / 客星 / 流星 / 五星 / 五星聚 / 月犯星 / 日变 / 月变 / 妖星 / 天变 / 瑞星 / 星见 / 中星 |
| `phenomenon` 天象 | 从原文提取的关键断言（如「日有食之」「荧惑守心」「五星聚于东方」） |
| `dev_days` 天象偏差值(天) | 有符号数，0 = 完全匹配（推算食日与记载干支日同日）；已配对仅 ±1 / 0，未配对为候选日到最近同类食日的距离（可为 ±89 天） |
| `phase_dev` 月相偏差值(天) | 有符号数，0 = 完全匹配（记载定位日与月相推算日同日）；未记月相或无定位为空 |
| `book` 史书·卷 | 主记录来源（去重后只保留最早/最可靠的一部书及其卷次） |
| `era` 朝代 | 上古、夏、春秋、战国、秦、西汉……明（下拉框按时间从早到晚） |
| `era_cn` 年号纪年 | 春秋写「鲁桓公三年」等（避免诸侯国歧义）；上古写「黄帝五十年」 |
| `emperor` 时任帝王 | 年号对应帝王（秦/上古等无年号者取纪年名称） |
| `ad_year/month/day` | 公元年（负数为公元前，排序友好）、月、日 |
| `gz_year/month/day` | 干支年、干支月、干支日（拆三列） |
| `phase_text` 月相(记) | 原文记载的月相：朔 / 晦 / 弦 / 望 / 先晦一日… 可空 |
| `phase_calc` 月相(推) | 天文推算的月相 |
| `status` 状态 | 已配对 / 未配对（是否与实际推算天象配对）；未配对为其余全部 |
| `detail` 明细 | 旧状态细分，见下表（都城可见 / 同日不可见 / 邻日 / 反推校正 / 无对应 / 历日可定 / 无星历可比 / 无法定年 / 上古） |
| `place` 地点 | 已配对日/月食按可见城市判定：都城可见 / 边境报告 / 某城报告 / 多地可见 / 都城不可见；未配对为空 |
| `vis_cities` 可见城市 | 推算食在各城市的可见列表（含罗马/马德里/华盛顿/贝尔格莱德等标志城市，供未来时空偏置分析） |
| `page` 页码位置 | 原书卷次与叶面（Kanripo 页标） |
| `text` 原文 | 抽取到的原文句子（含前后文，便于核对） |
| `corr` 互证 | 同一事件另见的史书数量（`另见 N 书`） |
| `corr_books` 互证书名 | 另见的书名列表（按成书先后） |
| `edition` 版本 | 该条原文所据底本：`四库全书本`；《史记》为 `Kanripo 本（非四库）` |
| `wiki_edition` 对照本 | 他本所据版本（维基文库点校本／百衲本等） |
| `ver` 他本文字 | `同` 文字一致 / `异` 有异文 / `缺` 他本未检得对应文字 |
| `ver_diff` 异文摘要 | 如「四库『景』→他本『丙』；四库多…；四库少…」（仅 `异` 时有值） |

（`book` 史书·卷 在界面上以「类型 · 版本」形式标注，如 `本纪 · 四库全书本`。）

### 状态（`status`）与明细（`detail`）含义

| 状态 | 条数 | 含义 |
|---|---|---|
| 已配对 | 1573 | 日/月食已与实际推算天象配对（同日/邻日，或反推校正），或非食类星历复核命中（五星/月犯星/五星聚/星见，detail=ephem 621 条） |
| 未配对 | 6508 | 未配上推算天象（明细见下） |
| **合计** | **8081** | |

`detail` 明细（旧状态细分）：

| detail | 条数 | 含义 |
|---|---|---|
| dated 历日可定·无星历比对 | 2941 | 干支/月相能与历日对上，但该类天象无逐日星历可比 |
| no_ephem 无星历可比·仅纪年 | 1867 | 只有年月日或仅纪年，无星历可比 |
| ephem 星历复核通过 | 621 | 非食类（五星/月犯星/五星聚/星见）星历复核命中 |
| ephem_no 星历复核未通过 | 891 | 非食类星历复核未命中（候选日窗口内无对应天象） |
| local 都城可见 | 613 | 日/月食：推算日与记载日吻合，且都城可见 |
| undated 无法定年 | 535 | 年号缺失/残损，无法定年 |
| no_match 无对应天象 | 261 | 可定年但该日无对应天象（史误、传抄、推算误差或非天象） |
| same_day_invisible 同日有食·都城不可见 | 213 | 当日在都城不可见（可能为异地奏报） |
| repaired 天象反推校正 | 66 | 以天象位置反推校正纪年（±3–10 年） |
| adjacent 邻日有食 | 41 | 前后 1 日有食 |
| adjacent_visible 邻日有食·可见 | 19 | 邻日有食且可见 |
| ancient 上古·待推算 | 13 | 上古/夏追述记载，无绝对纪年，公元纪年留空待推算 |

其它统计：天象偏差值 0 共 1438 条；月相偏差值 0 共 552 条；
地点分布：都城可见 650、都城不可见 200、多地可见 57、边境报告 29、某城报告 16；
有他书互证 718 条（最多另见 4 书）。

### 去重与互证规则（`z24_score.dedupe_records`）

1. 分组键：
   - 上古/夏 → 事件键（同一事件跨书归并，如仲康日食：新唐书为主，互证宋史、元史）；
   - 日食/月食 → 若能定出儒略日（`jdn`）按同日同类型归组；否则按（类型, 朝代, 年, 月, 干支）或（类型, 朝代, 年, 月）；
   - 其余天象 → 按（类型, 朝代, 年, 月, 干支）归组，组内再按现象目标聚类
     （星官/五星/方位 token），避免把「月掩毕」和「月入壁中」误并。
2. 选主记录优先级：detail 可靠性（可见/正常 > 邻日 > 校正 …）→ 成书先后（史记→明史）→ 体裁（本纪 > 表 > 世家 > 志 > 载记）→ 卷次 → 位置。
3. 主记录保留 `book`/`juan` 等字段，其余书的书名写入 `corr_books`，数量写入 `corr`。
4. 最后按（成书先后, 卷次, 位置）重排并重新编号 `R0001…`。

### 上古/夏记载（13 条）

无绝对纪年者 `ad_year/month/day` 留空、detail 为「上古·待推算」，后续可用天文推算反演年代：

- 《史记·五帝本纪》尧典四仲中星 4 条（日中星鸟 / 日永星火 / 夜中星虚 / 日短星昴）
- 《后汉书·天文志》三皇「五星如连珠，日月如合璧」
- 《晋书·律历志》颛顼「五星会于天历营室」
- 《宋书·符瑞志》黄帝景星、帝尧景星出翼、帝舜景星出房、帝尧日月如合璧五星如连珠、文王五星聚房、黄帝五十年秋七月庚申天雾
- 《新唐书·历志》引仲康五年癸巳九月庚戌朔日食（夏，互证宋史、元史）

---

## 工具脚本

| 脚本 | 作用 | 输出 |
|---|---|---|
| `tools/z24_extract.py` | 扫描 Kanripo 二十四史全文 + 上古规则 | `data/output/records_raw.json` |
| `tools/z24_score.py` | 天文核验、月相对照、去重互证 | `data/output/records_scored.{json,csv,js}` |
| `tools/z24_series.py` | 逐年可见/全部日月食次数 | `data/output/{ecl,lunar}_series.js` |
| `tools/z24_catalog.py` / `z24_catalog_lunar.py` | 构建日/月食目录（-900…1660，12 城及罗马可见性） | `data/catalog_solar.csv` / `catalog_lunar.csv` |
| `tools/z24_offset.py` | E 级天象偏置实验（日偏置 x、年偏置 Δ，含 60 年整甲子脱漏检验） | `data/output/offset_exp.{json,js}` |
| `tools/z24_audit.py` | 抽取漏检审计 | `data/output/audit_missing.json` |
| `tools/ws_fetch.py` / `ws_build.py` | 从维基文库 multistream 转储按需抓取、清洗二十四史全文 | `data/sources/wikisource/pages_*.json` |
| `tools/z24_version.py` | 逐卷字符级对校 + 记录级 `ver/ver_diff` 比对 | `collation.json`、`records_scored.*` |
| `tools/z24_collation_build.py` | 校勘条目汇总（合并计数、违碍避讳标记、公开记录并入） | `collation_ui.json` / `collation.js` / `collation.csv` |
| `tools/legacy/` | 初期验证偏置假设的分析/绘图/报告脚本（归档） | — |

---

## 已知局限

- 星历精度：`ephem` 在公元前 900 年附近的 ΔT、食带与行星位置有分钟~小时级不确定性，边界的「邻日」「不可见」判定属正常误差。
- 抽取基于规则与年号状态机，志书里追述前代的记载（如《汉书·五行志》引《春秋》）按所引公年归朝代，个别残卷/缺字（`&KRxxxx;`）无法定年。
- 非食类天象（彗星、流星、五星等）很多史书只给年月或年月日，无星历可比时保留记载但不给配对/偏差。
- 去重为字符串规则聚类，极少数同月同干支但不同星官的记载可能被保守地分列。
- 上古 13 条没有绝对纪年，公元纪年字段留空是刻意为之（待推算反演）。

### 版本校勘的已知局限

- 对照本取维基文库整理的点校本／百衲本系统文本（经清洗去今人校勘记与标点），并非影印善本；四库本取 Kanripo 转录，二者都存在转录用字差异。
- 异体字形（如 寛/宽、懐/怀）已尽量归一（OpenCC 繁简 + 人工异体表），仍不能完全覆盖的归入「字形异体」类，不计为篡改。
- 逐卷对校依赖四库本卷次切分：部分书四库转录将多卷合抄（如《三国志》四库 29 卷 vs 维基 65 篇、《新唐书》85 vs 248），未匹配的篇章不参与逐卷对校；《史记》Kanripo 底本非四库（tls）故不参与逐卷对校，仅作记录级比对。
- 「改字·违碍避讳」是按字表（胡虏夷狄戎蕃酋伪贼犬羌羯氐；景/丙、宏/弘、元/玄、宁/寧、储/儲）筛出的单字替换候选，包含避讳改字与违碍字改易，也可能是底本异文，是否为馆臣有意改窜须结合史源与文意判断。
- 记录级比对为锚点片段匹配（4 字锚 + 窗口比对，相似度 ≥0.95 判同、≥0.55 判异），极短记载或他本改动较大时可能落入「缺」；当前 8081 条中 同 2543 / 异 5498 / 缺 40。
- 14 条公开识别记录系据公开报道与研究文献整理（陈垣《旧五代史辑本发覆》、中华读书报、光明日报、南方周末、钱云论文等），未逐条回核本库原文，仅作线索与出处提示。

## 结论回顾

初期假设「干支纪年与公元纪年相差 x 天、且干支纪年偏长数十年到数百年」经西汉/东汉日食月食“年代指纹”检验：
- x = 0、Δy = 0 处误差最小且无其它峰（详见 `docs/report.html` 与 `tools/z24_offset.py` 的 E 级实验）；
- 记载天象对应长安/洛阳（东亚）可见天象，假定在罗马则无法吻合；
- 因此史书干支链与编年本身是连续的，不存在整段甲子脱漏或历法偏置。
