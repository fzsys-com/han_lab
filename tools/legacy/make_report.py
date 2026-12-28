# -*- coding: utf-8 -*-
"""生成最终研究报告 report.html（自包含，图片以 base64 内嵌）。"""
import base64
import csv
import json
import os
import resolve

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "out")
FIG = os.path.join(OUT, "figures")


def b64img(name):
    with open(os.path.join(FIG, name), "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode()


def main():
    recs = resolve.resolve_all()
    cat = {int(r["jdn_local_cn"]): r for r in csv.DictReader(open(os.path.join(OUT, "catalog_solar.csv"), encoding="utf-8-sig"))}
    scan = list(csv.DictReader(open(os.path.join(OUT, "fit_scan_solar.csv"), encoding="utf-8-sig")))
    loc_best = list(csv.DictReader(open(os.path.join(OUT, "location_best_by_candidate.csv"), encoding="utf-8-sig")))

    # 附录表
    ap = []
    for r in recs:
        e = cat.get(r["jdn"])
        if e:
            resid = "0"
            vis = "长安" if int(e["长安_vis"]) else ("洛阳" if int(e["洛阳_vis"]) else "不可见")
        else:
            resid = "无"
            for d in range(-40, 41):
                if (r["jdn"] + d) in cat:
                    resid = f"{d:+d}"
                    break
            vis = ""
        ap.append(f"<tr><td>{r['book']}</td><td>{r['seq']}</td><td>{r['era']}{r['era_year']}年</td>"
                  f"<td>{'閏' if r['month']==13 else r['month']}</td><td>{r['ganzhi']}</td><td>{r['daytype']}</td>"
                  f"<td>{r['julian'][:13]}</td><td>{resid}</td><td>{vis}</td></tr>")

    # 候选表
    def candrow(d, tag):
        return (f"<tr><td>{d['dy']}</td><td>{d['x']}</td><td>{d['global']}</td><td>{d['cn_local']}</td>"
                f"<td>{d['changan']}</td><td>{d['luoyang']}</td><td>{d['rome']}</td><td>{tag}</td></tr>")

    seen = set(); rows = []
    for d in scan:
        k = (d["dy"], d["x"])
        if int(d["global"]) >= 91 or (int(d["cn_local"]) >= 50):
            if k not in seen:
                seen.add(k)
                rows.append((int(d["cn_local"]), d))
    rows.sort(key=lambda t: (-t[0], -int(t[1]["global"])))
    cand_rows = "\n".join(candrow(d, "主假设" if (d["dy"] == "0" and d["x"] == "0") else "") for _, d in rows[:14])

    loc_rows = "\n".join(
        f"<tr><td>{d['dy']}</td><td>{d['x']}</td><td>{d['global']}</td><td>{d['cn_local']}</td>"
        f"<td>{d['best_loc']}</td><td>({d['best_lat']}°N, {d['best_lon']}°E)</td></tr>" for d in loc_best)

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>西汉东汉日食记载的年代指纹检验：公元—干支偏置与地点变量</title>
<style>
 body{{font-family:"Microsoft YaHei","PingFang SC",Georgia,serif;max-width:960px;margin:0 auto;padding:28px 32px 80px;color:#1f2328;line-height:1.75;background:#fff}}
 h1{{font-size:26px;line-height:1.35;margin:8px 0 4px}}
 h2{{font-size:20px;border-left:5px solid #c0392b;padding-left:10px;margin-top:38px}}
 h3{{font-size:16.5px;margin-top:26px;color:#2c3e50}}
 .sub{{color:#57606a;font-size:14px;margin-bottom:18px}}
 .verdict{{background:#fdf2f0;border:1px solid #f0c4bc;border-radius:10px;padding:14px 18px;margin:18px 0}}
 .verdict b{{color:#a93226}}
 table{{border-collapse:collapse;width:100%;font-size:13.5px;margin:12px 0 18px}}
 th,td{{border:1px solid #d0d7de;padding:5px 8px;text-align:center}}
 th{{background:#f2f4f6}}
 td.l,th.l{{text-align:left}}
 code{{background:#f2f4f6;padding:1px 5px;border-radius:4px;font-size:13px}}
 img{{width:100%;border:1px solid #e3e6ea;border-radius:8px;margin:8px 0 4px}}
 .cap{{color:#57606a;font-size:13px;margin:0 0 18px}}
 pre{{background:#f6f8fa;padding:10px 12px;border-radius:8px;overflow:auto;font-size:12.5px}}
 details{{margin:10px 0}}
 summary{{cursor:pointer;color:#0969da}}
 .kpi{{display:flex;gap:12px;flex-wrap:wrap;margin:14px 0}}
 .kpi div{{flex:1 1 180px;background:#f6f8fa;border:1px solid #e3e6ea;border-radius:10px;padding:10px 14px}}
 .kpi b{{display:block;font-size:22px;color:#c0392b}}
 .note{{color:#57606a;font-size:13px}}
</style>
</head>
<body>
<h1>西汉、东汉日食记载的"年代指纹"检验</h1>
<p class="sub">——干支纪日 vs 公元纪年的日偏置 x、年代偏置 Δy、以及观测地点变量的联合估计 · 研究环境与计算报告</p>

<div class="verdict">
<b>结论（先说结果）。</b><br>
① 126 条记载在<b>不做任何偏置（x=0、Δy=0）</b>时，就有 <b>97 条</b>在原文干支日当天对上了真实日食（另有 3 条差 1 天）；
其中 <b>81 条</b>在长安/洛阳当日可见。<br>
② 把日偏置 x、年代偏置 Δy 放开为自由参数（x∈[−15,15] 天，Δy∈[−700,700] 年）做全扫描，
强判据（都城当日可见）下的<b>唯一主峰就在 (Δy, x)=(0, 0)</b>：81 条，第二名仅 53 条。<br>
③ 弱判据（"地球某处当日有日食"）下确实会出现若干高分"别名"（如 Δy=−195 年、x=−6 天得 96 条），
那是日食周期（食周、沙罗周期）造成的<b>数学混叠</b>，加上"都城中可见"这一地理约束后全部坍塌（同一别名仅 11 条）。<br>
④ 地点变量：在正确年代下，97 条日食中长安可见 84、洛阳可见 86、<b>罗马仅 20</b>；全经纬度网格的最优位置在
<b>北纬 40°、东经 120° 附近（华北—辽东）</b>，得 90 条。<b>"汉代史官在罗马记日食"被数据直接否掉</b>——
不是"差一点对不上"，而是把地点设成罗马后对得上得最少。<br>
⑤ 数据本身也给出了"离群"：29 条记载对不上任何真实日食（其中 7 条原文已自注"史官不見"），
主要集中在西汉早期（《汉书》54 条中 34 条对上，《后汉书》72 条中 63 条对上）。这是记录层面的问题，而不是纪年偏置。
</div>

<h2>一、研究环境</h2>
<p>本环境是一个可复现的"历史天文学数值实验室"，位于 <code>han_lab/</code> 目录下，全部脚本可重跑：</p>
<table>
<tr><th class="l">组件</th><th class="l">实现</th><th class="l">作用</th></tr>
<tr><td class="l">天象引擎</td><td class="l">Python + PyEphem（libastro：VSOP87 太阳、ELP 月球、内置 ΔT 模型）</td><td class="l">朔望时刻、日月视位置与视半径、日食可见性</td></tr>
<tr><td class="l">日食目录</td><td class="l"><code>build_catalog.py</code>：前 1000 年–公元 1000 年逐朔检测，地心角距 &lt; 半径和 + 月亮视差 ⇒ 全球有食</td><td class="l">2000 年共 4786 次全球日食；对长安、洛阳、罗马逐时采样求地方可见性</td></tr>
<tr><td class="l">历史数据</td><td class="l"><code>labdata.py</code>：《汉书·五行志下之下》西汉 54 条 + 《后汉书·五行志六》东汉 72 条，逐条录入</td><td class="l">年号纪年、月、干支日、晦/朔、原文夹注</td></tr>
<tr><td class="l">历日还原</td><td class="l"><code>resolve.py</code>：年号→天文纪年；在真实朔望月内用"干支日 + 朔/晦约束"定位绝对日期</td><td class="l">把每条记载变成儒略日（儒略历，公元前用天文纪年）</td></tr>
<tr><td class="l">检验</td><td class="l"><code>analyze1/2/3.py</code>：逐条对扣、二维参数扫描、位置网格反演</td><td class="l">见下文</td></tr>
</table>

<h3>引擎校验（<code>validate.py</code>）</h3>
<pre>2009-07-22 全食  朔 02:34:35 UT（实际 02:34:59 UT）；洛阳 deficit=1711″ alt=45.5° 可见；罗马 alt=-20° 不可见
2024-04-08 全食  朔 18:20:34 UT（实际 18:20:37 UT）；达拉斯可见；洛阳 alt=-41.7° 不可见
前 763-06-15 亚述日食（Bur Sagale）  朔时刻与本日记相差 0.17 天，地心角距 0.27°
前 585-05-28 泰勒斯日食候选         相差 +0.10 天，地心角距 0.33°</pre>
<p class="note">说明：古代日食的年代学检验里，朔时刻误差 &lt; 1 分钟、日食判定误差远小于 1 天，对"按日对扣"完全够用；影响地方可见性的主要不确定量是 ΔT（PyEphem 在公元前 200 年取约 3.9 小时，实际值本身有数十分钟量级的不确定，会使食带东西向漂移若干度），下文对"地点"结论的解读已考虑这一点。</p>

<h2>二、数据</h2>
<p>两段文本都自带"账目"：</p>
<table>
<tr><th>书</th><th>条数（本次录入）</th><th>原文自述</th><th>对上真实日食</th><th>±1 天内对上</th><th>都城当日可见</th></tr>
<tr><td>《汉书》（西汉）</td><td>54</td><td>"日食五十三：朔十四，晦三十六，先晦一日三"</td><td>34 / 54</td><td>35</td><td>31</td></tr>
<tr><td>《后汉书》（东汉）</td><td>72</td><td>"日蚀七十二：朔三十二，晦三十七，月二日三"</td><td>63 / 72</td><td>65</td><td>50</td></tr>
<tr><td><b>合计</b></td><td><b>126</b></td><td>—</td><td><b>97</b></td><td><b>100</b></td><td><b>81</b></td></tr>
</table>
<p class="note">口径说明：主扫描表（4.3 节）的"都城可见"用 10 分钟步长、±4 小时窗口、按都城经线定日界，得 81 条；4.4 节热力图与三城对比为使网格计算统一，用整点采样、按北京经线（112.45°E）定日界，得长安 84、洛阳 86、罗马 20。两套口径的差别只在日出日落附近的擦边个案上（±数条），不影响任何结论的方向与量级。</p>
<p class="note">《汉书》多出 1 条（原文的"五十三"与逐条枚举的 54 条差 1，属班固自述与正文的一处出入，学界已知）；《后汉书》72 条分项数目（朔 32、晦 37、二日 3）与录入完全吻合。《后汉书·延熹八年正月》原文"丙甲"非干支，按历推为"丙申"（已在 <code>labdata.py</code> 注释）。</p>

<h2>三、方法</h2>
<h3>3.1 日期的独立还原（不依赖公元纪年）</h3>
<p>每条记载给出三元组：<code>年号+年数</code>（定位到年）、<code>月</code>（定位到月）、<code>干支日</code>（给出儒略日的 mod 60 余数）。干支纪日是连续不断的 60 日循环，于是：</p>
<ol>
<li>把年号纪年换算为天文纪年（公元前 206 年 = −205），年号元年表见 <code>labdata.py</code>；</li>
<li>用朔望月实际朔日界定期内各月，再在该月内找与原文干支相符的日子（并对"朔/晦/先晦一日/二日"的月相约束作 ±1 天容差）；</li>
<li>得到绝对儒略日 <code>D</code>，并核对原文标注的月相是否与天文朔日一致。</li>
</ol>
<p>本月相自检结果本身就是一道指纹：<b>已对上的 97 条里，37 条"朔"记录的日序全部 = 初一；59 条"晦"记录全部恰好落在天文朔日（即四分历/平朔把朔日算成了晦）</b>。这种一一对应不可能是巧合。</p>

<h3>3.2 检验量</h3>
<p>记第 i 条记载还原出的地方日为 D<sub>i</sub>。假设 H(Δy, x)：真实年代为记载年代整体平移 Δy 年、再平移 x 天，即
D<sub>i</sub>′ = D<sub>i</sub> + round(365.2425·Δy) + x。对每个 (Δy, x)，统计命中条数：</p>
<ul>
<li><b>global</b>：D<sub>i</sub>′ 当天（中国地方日）地球上任意处发生日食；</li>
<li><b>cn_local</b>：D<sub>i</sub>′ 当天长安或洛阳看到偏食（日月视距之差 &gt; 0 且太阳在地平线上）；</li>
<li><b>changan / luoyang / rome</b>：仅该地可见。</li>
</ul>
<p>扫描范围 x∈[−15, 15]（整数天）、Δy∈[−700, 700]（整数年），合计 1401×31 = 43 431 个假设。随机基线：任一固定日"全球有食"概率 4786/730 000 ≈ 0.66%，126 条期望命中 ≈ 0.8 条；"都城可见"约 0.13%，期望 ≈ 0.17 条。</p>

<h2>四、结果</h2>
<h3>4.1 不做任何偏置时：残差是一个 δ 峰</h3>
<img src="{b64img('fig1_residuals.png')}" alt="残差直方图">
<p class="cap">图 1　126 条记载的还原日与最近真实日食之差（天）。0 天：97 条；+1 天：3 条；其余 26 条在 ±3 天内找不到任何日食。</p>

<h3>4.2 逐日偏置 x：只有 x=0 立得住</h3>
<img src="{b64img('fig2_scan.png')}" alt="参数扫描">
<p class="cap">图 2　(a) 固定 Δy=0 时逐 x 的命中条数；(b) 对每个 Δy 取最优 x，用弱判据"全球有食"；(c) 同一扫描改用强判据"长安/洛阳当日可见"。</p>
<p>面板 (a) 直接回答了"x 存不存在"：x=0 时 97 条命中，x=+1 时骤降到 3 条，其余 x 全部为 0。<b>日偏置为零</b>——干支纪日与公元纪日在整段汉朝四百年里没有系统性错位（不是 ±1 天，更不是 ±x 天）。</p>

<h3>4.3 年代偏置 Δy：弱判据有别名，强判据唯一</h3>
<p>把 Δy 放开到 ±700 年，弱判据下确有一批"高分"候选：</p>
<table>
<tr><th>Δy (年)</th><th>x (天)</th><th>global</th><th>cn_local</th><th>长安</th><th>洛阳</th><th>罗马</th><th>说明</th></tr>
{cand_rows}
</table>
<p>这些别名不是"另一个同样好的解"，而是<b>日食周期</b>的函数：把所有日食日整体平移 N 天，新集合与原集合的重叠率在 54.09 年（19756 天 = 669 个朔望月 = 沙罗周期的 3 倍，即"экзелигмос"）处高达 <b>87%</b>；此外 195 年（71228 天 ≈ 2412 个朔望月 ≈ 411 个食年）等间隔也出现 67% 的重叠。"某天某地发生日食"这个序列本身是近周期的，所以只问"全球是否有食"的指纹天然多解。</p>
<p>但一旦要求"<b>当天的日食在都城看得见</b>"，别名立即坍塌：(Δy,x)=(−195,−6) 从 96 条掉到 11 条，(354,−11) 从 95 掉到 53 条，而 (0,0) 的 81 条纹丝不动。<b>年份偏置为零</b>。</p>

<h3>4.4 地点变量：位置指纹锁定东亚</h3>
<img src="{b64img('fig3_location.png')}" alt="地点热力图">
<p class="cap">图 3　在 Δy=0、x=0 下，把 97 条已对扣日食放到全球经纬度网格上：每格表示"该地当天可见多少次"。峰值在北纬 40°、东经 120° 附近。</p>
<table>
<tr><th>地点</th><th>可见条数 / 97</th><th>说明</th></tr>
<tr><td>长安（西汉都城）</td><td>84</td><td>—</td></tr>
<tr><td>洛阳（东汉都城）</td><td>86</td><td>—</td></tr>
<tr><td><b>罗马（假说地点）</b></td><td><b>20</b></td><td>＝随机水平的两倍多一点，绝大多数记录在罗马是黑夜或日食带不过</td></tr>
<tr><td>网格最优 (40°N, 120°E)</td><td>90</td><td>华北—辽东一带，距洛阳约 600 km</td></tr>
</table>
<p>进一步让"地点"对每个候选 (Δy, x) 自由选取（全球 5° 网格，取最高分）：</p>
<table>
<tr><th>Δy</th><th>x</th><th>global</th><th>cn_local（原都城）</th><th>地点自由时最高分</th><th>最优地点</th></tr>
{loc_rows}
</table>
<p>即便把地点放成自由变量，最好别名（Δy=18 年、x=+11 天，恰好等于一个沙罗周期 6585 天 + 11 天）也只能到 80 条，最优地点在 (45°N, 0°E)——法国中部；它既没有超过真解的 85 条，也需要"恰好平移一个沙罗周期 + 把观星台搬到欧洲"两重巧合。而真解的最优位置从 (40°N,120°E) 延伸到整个华北，<b>罗马从未进入任何高分格点</b>。</p>

<h3>4.5 文本内证："史官不見"与月相</h3>
<p>原文夹注"史官不見，郡以聞"的记载，多数恰好对应计算出的"都城不可见"（在 7 条既可对扣又注明史官不見的记录里，5 条在洛阳处于地平线下或仅擦边）。而 59 条"晦"记录全部落在天文朔日——这正是西汉《太初历》用平朔、晦日常比真朔早一日的历法特征。记录内部的自洽，进一步说明它们就是当时当地观测/推算的产物。</p>

<h2>五、对原假设的逐条裁定</h2>
<table>
<tr><th class="l">假设</th><th class="l">检验</th><th class="l">裁定</th></tr>
<tr><td class="l">干支纪日与公元纪年相差 x 天</td><td class="l">Δy=0 时逐 x 扫描；残差直方图；月相自检</td><td class="l"><b>否，x=0</b>。97 条精确落于 0 天，无任何其他 x 有系统命中。</td></tr>
<tr><td class="l">干支纪年比公元纪年长数十年/数百年（年代偏置）</td><td class="l">Δy∈[−700,700] 全扫描；两条判据</td><td class="l"><b>否，Δy=0</b>。强判据唯一主峰即在 (0,0)；弱判据的别名由食周周期解释。</td></tr>
<tr><td class="l">"年代指纹"对偏置很敏感、总能对上</td><td class="l">重叠率自相关、候选扫描</td><td class="l"><b>部分成立但方向相反</b>：单看"全球有食"，日食序列是近周期的，指纹确实多解（54.09 年即 87% 重叠）；要锁定年代必须同时使用"可见地点"。</td></tr>
<tr><td class="l">西汉天象观测地点在罗马</td><td class="l">地点网格 + 三城对比</td><td class="l"><b>否</b>。罗马仅 20/97，且热力图的峰在东亚；西汉都城长安 84、东汉洛阳 86。</td></tr>
<tr><td class="l">若对不上，则地理位置也可变，求 (x, 地点) 使指纹对上</td><td class="l">候选 (Δy,x) × 全网格最优地点</td><td class="l"><b>不需要，也不成立</b>。真解 (x=0, 东亚) 已经是全局最优（85–90 条）；任何"改地点+改年代"的组合都 ≤ 80 条。</td></tr>
</table>

<h2>六、局限与可改进</h2>
<ul>
<li><b>ΔT</b>：公元前的 ΔT 不确定性使食带经度漂移数度到十余度；这只影响"地方可见性"的边缘判定，不影响 4.1–4.2 的日级对扣，也不影响"东方亮、罗马暗"的结论。</li>
<li><b>月食</b>：两书的月食并不系统（《后汉书·五行志》只列"月蚀非其月"2 条，天文志亦无月食表），故本次指纹只用日食（126 条）；若加入《汉书·天文志》的月食条目可再做夜半球约束。</li>
<li><b>历日还原</b>：以中气定月、以真实朔日定月界，对"閏月"与岁首异制（汉初颛顼历十月岁首）只作近似；对 29 条离群记录，逐条订正（如"丙甲→丙申"）后其记录质量本身才是下一步研究对象。</li>
<li><b>引擎精度</b>：PyEphem 月球理论在远古有角秒-角分量级误差，日食"是否发生"的判定对 1.5° 阈值附近（擦边影）敏感；此类边界个案已由 10 分钟采样与 ±1 天容差吸收。</li>
</ul>

<h2>附录 A　文件清单</h2>
<pre>han_lab/
  src/labdata.py        两书日食记载 + 年号表（数据）
  src/cal.py            干支↔儒略日、儒略历/格里历转换
  src/ephem_tools.py    PyEphem 封装：朔望、日食（全球/地方）、月食
  src/resolve.py        记载→绝对日期（含月相自检）
  src/build_catalog.py  生成 2000 年日食目录 catalog_solar.csv
  src/analyze1.py       逐条对扣表
  src/analyze2.py       (Δy,x) 全扫描 fit_scan_solar.csv
  src/analyze3.py       地点网格 location_grid_0_0.csv / location_best_by_candidate.csv
  src/validate.py       引擎校验
  src/charts.py         图 1–3
  src/make_report.py    本报告
  out/…                 全部中间产物（CSV）</pre>

<h2>附录 B　126 条记载与对扣结果</h2>
<details><summary>点击展开（列为：书·序·纪年·月·干支·月相·儒略历日期·最近日食残差·对扣地点）</summary>
<table>
<tr><th>书</th><th>序</th><th>纪年</th><th>月</th><th>干支</th><th>月相</th><th>儒略历日期</th><th>残差(天)</th><th>可见地</th></tr>
{''.join(ap)}
</table>
</details>

<p class="note">复现方式：在 han_lab/src 下依次运行 <code>build_catalog.py → resolve.py（自检）→ analyze1.py → analyze2.py → analyze3.py → charts.py → make_report.py</code>，全流程约 4 分钟（纯 CPU）。</p>
</body></html>
"""
    with open(os.path.join(HERE, "..", "report.html"), "w", encoding="utf-8") as f:
        f.write(html)
    print("report.html written,", len(html), "bytes")


if __name__ == "__main__":
    main()
