(function(){
  "use strict";
  // 数据由 data/output/records_scored.js 注入（window.__RECORDS__），见 tools/z24_score.py
  var RAW = (typeof window.__RECORDS__ !== 'undefined') ? window.__RECORDS__ : [];
  var DATA = RAW;
  var CUR_TAB = 'table';   // 当前 tab：大表/统计用星象 KPI，勘误用勘误 KPI，关于页隐藏

  function kpiCards(arr){
    return arr.map(function(a){
      return '<div class="kpi"><div class="v"'+(a[3]?' style="color:'+a[3]+'"':'')+'>'+a[0]+'</div><div class="l">'+a[1]+' <small>'+a[2]+'</small></div></div>';
    }).join('');
  }
  function showKpis(on){ document.getElementById('kpis').style.display = on ? '' : 'none'; }

  var STATUS_CN = { '已配对':'已配对', '未配对':'未配对' };
  var DETAIL_CN = {
    local:'都城可见', same_day_invisible:'同日有食·都城不可见', adjacent_visible:'邻日有食·可见',
    adjacent:'邻日有食', repaired:'天象反推校正', no_match:'无对应天象', undated:'无法定年',
    dated:'历日可定·无星历比对', no_ephem:'无星历可比·仅纪年', ancient:'上古·待推算',
    ephem:'星历复核通过', ephem_no:'星历复核未通过'
  };
  var PLACE_ORDER = ['都城可见', '边境报告', '某城报告', '多地可见', '都城不可见'];
  var TYPE_ORDER = ['日食','月食','彗星','客星','流星','五星','五星聚','月犯星','日变','月变','妖星','天变','瑞星','星见','中星'];
  var BOOK_ORDER = ['史记','汉书','后汉书','三国志','晋书','宋书','南齐书','梁书','陈书','魏书','北齐书','周书','隋书','南史','北史','旧唐书','新唐书','旧五代史','新五代史','宋史','辽史','金史','元史','明史'];
  // 朝代按时间从早到晚（上古/夏/春秋/战国/秦…；并列政权按立国先后：北魏386→刘宋420…；辽916→宋960→金1115）
  var DYN_ORDER = ['上古','夏','商','周','春秋','战国','秦','西汉','新','更始','东汉','曹魏','蜀汉','孙吴','西晋','东晋','北魏','刘宋','南齐','南梁','东魏','西魏','北齐','南陈','北周','隋','唐','武周','后梁','后唐','后晋','后汉','后周','辽','宋','金','元','明'];
  var CN = ['零','一','二','三','四','五','六','七','八','九','十'];

  function esc(s){ if(s===null||s===undefined) return ''; return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }
  function fmtYear(y){ if(y===null||y===undefined||y==='') return '—'; return y<=0 ? '公元前'+(1-y)+'年' : ''+y; }
  function eraCn(r){ if(!r.era) return '—'; var y=r.era_year; if(!y) return r.era; var s=(y===1?'元':(y<=10?CN[y]:(y<20?'十'+CN[y-10]:(y%10===0?CN[Math.floor(y/10)]+'十':CN[Math.floor(y/10)]+'十'+CN[y%10])))); return r.era+s+'年'; }
  function monthCn(m){ if(!m) return ''; var s=(m===1?'正':(m===11?'冬':(m===12?'十二':CN[m]))); return s+'月'; }
  function visTxt(v){ return v ? '可见' : '不可见'; }
  function statusHtml(s){ var k=esc(s); return '<span class="st '+k+'">'+esc(STATUS_CN[s]||s)+'</span>'; }
  function highlight(text, q){
    if(!q) return esc(text||'');
    var t = String(text||''); var ql = q.toLowerCase();
    // 逐字定位（中文无需分词；大小写不敏感）
    var out=''; var i=0;
    while(i<t.length){
      var j = t.toLowerCase().indexOf(ql, i);
      if(j<0){ out += esc(t.slice(i)); break; }
      out += esc(t.slice(i,j)) + '<mark>' + esc(t.slice(j, j+q.length)) + '</mark>';
      i = j + q.length;
    }
    return out;
  }

  // ---------------- 填充筛选器 ----------------
  function fillSelect(el, vals, labelFn){
    vals.forEach(function(v){ var o=document.createElement('option'); o.value=v; o.textContent=labelFn?labelFn(v):v; el.appendChild(o); });
  }
  fillSelect(document.getElementById('fBook'), BOOK_ORDER.filter(function(b){ return DATA.some(function(r){return r.book===b;}); }));
  fillSelect(document.getElementById('fDyn'), DYN_ORDER.filter(function(d){ return DATA.some(function(r){return r.dyn_label===d;}); }));
  fillSelect(document.getElementById('fStatus'), Object.keys(STATUS_CN), function(k){ return STATUS_CN[k]; });
  fillSelect(document.getElementById('fCap'), Array.from(new Set(DATA.map(function(r){return r.cap;}).filter(Boolean))));
  fillSelect(document.getElementById('fType'), TYPE_ORDER.filter(function(t){ return DATA.some(function(r){return r.obs_type===t;}); }));

  // ---------------- 状态与筛选 ----------------
  var state = {q:'', book:'', type:'', dyn:'', status:'', cap:'', sort:'paired', hsort:null, page:1, size:50, open:null};
  var view = [];

  // 列取值与表头排序比较器（空值始终排最后）
  function colVal(r, k){
    switch(k){
      case 'id': return r.id;
      case 'book': return BOOK_ORDER.indexOf(r.book)*100000 + (r.juan||0)*1000 + (r.pos||0);
      case 'era': var di = DYN_ORDER.indexOf(r.dyn_label); return di < 0 ? 999 : di;
      case 'era_cn': return (r.year===null||r.year===undefined) ? null : r.year*100 + (r.era_year||0);
      case 'emperor': return r.emperor || '';
      case 'year': return (r.year===null||r.year===undefined) ? null : r.year;
      case 'gz': return (r.gz===null||r.gz===undefined) ? null : r.gz;
      case 'status': return Object.keys(STATUS_CN).indexOf(r.status);
      case 'place': var pi = PLACE_ORDER.indexOf(r.place); return pi < 0 ? null : pi;
      case 'detail': return DETAIL_CN[r.detail] || r.detail || '';
      case 'page': return r.pb || '';
      case 'text': return r.text || '';
      case 'corr': return r.corr || 0;
      case 'obs_type': return r.obs_type || '';
      case 'phenomenon': return r.phenomenon || '';
      case 'ad_year': return (r.ad_year === null || r.ad_year === undefined) ? null : r.ad_year;
      case 'ad_month': return (r.ad_month === null || r.ad_month === undefined) ? null : r.ad_month;
      case 'ad_day': return (r.ad_day === null || r.ad_day === undefined) ? null : r.ad_day;
      case 'gz_year': return (r.gz_year_idx === null || r.gz_year_idx === undefined) ? null : r.gz_year_idx;
      case 'gz_month': return r.gz_month || null;
      case 'gz_day': return r.gz_day || '';
      case 'phase_text': return r.phase_text || '';
      case 'phase_calc': return r.phase_calc || null;
      case 'dev_days': return (r.dev_days === null || r.dev_days === undefined) ? null : r.dev_days;
      case 'phase_dev': return (r.phase_dev === null || r.phase_dev === undefined) ? null : r.phase_dev;
    }
    return null;
  }
  function hsortCmp(hs){
    var s = hs.dir === 'desc' ? -1 : 1;
    return function(a, b){
      var x = colVal(a, hs.k), y = colVal(b, hs.k);
      var nx = (x === null || x === undefined), ny = (y === null || y === undefined);
      if (nx && ny) return a.id < b.id ? -1 : 1;
      if (nx) return 1;
      if (ny) return -1;
      if (typeof x === 'string') { var c = x.localeCompare(y, 'zh-Hans-CN'); if (c) return c * s; }
      else if (x !== y) return (x < y ? -1 : 1) * s;
      return a.id < b.id ? -1 : 1;
    };
  }
  function updateHeaderSort(){
    document.querySelectorAll('#tbl thead th').forEach(function(th){
      var ico = th.querySelector('.sortico'); if (!ico) return;
      var k = th.getAttribute('data-k');
      ico.className = 'sortico' + ((state.hsort && state.hsort.k === k) ? (state.hsort.dir === 'desc' ? ' desc' : ' asc') : '');
    });
  }

  function applyFilter(){
    var q = state.q.trim().toLowerCase();
    view = DATA.filter(function(r){
      if(state.book && r.book!==state.book) return false;
      if(state.type && r.obs_type!==state.type) return false;
      if(state.dyn && r.dyn_label!==state.dyn) return false;
      if(state.status && r.status!==state.status) return false;
      if(state.cap && r.cap!==state.cap) return false;
      if(q){
        var hay = [r.id, r.obs_type, r.phenomenon, r.book, r.juan, r.juan_title, r.dyn_label, r.era, r.era_cn, r.emperor, r.gz_name, r.phase, r.text, r.pb, r.cap].join(' ').toLowerCase();
        if(hay.indexOf(q)<0) return false;
      }
      return true;
    });
    var cmp = {
      paired: function(a,b){ function pv(r){ return r.status==='已配对' ? 0 : 1; } function dv(r){ return (r.dev_days===null||r.dev_days===undefined) ? 9999 : Math.abs(r.dev_days); } return (pv(a)-pv(b)) || (dv(a)-dv(b)) || (BOOK_ORDER.indexOf(a.book)-BOOK_ORDER.indexOf(b.book)) || (a.id<b.id?-1:1); },
      year: function(a,b){ var ya=(a.astro_year||a.year||99999), yb=(b.astro_year||b.year||99999); return ya-yb || (a.id<b.id?-1:1); },
      year_d: function(a,b){ var ya=(a.astro_year||a.year||-99999), yb=(b.astro_year||b.year||-99999); return yb-ya || (a.id<b.id?-1:1); },
      id: function(a,b){ return a.id<b.id?-1:1; },
      book: function(a,b){ return (BOOK_ORDER.indexOf(a.book)-BOOK_ORDER.indexOf(b.book)) || (a.juan-b.juan) || (a.pos-b.pos); }
    }[state.sort];
    if (state.hsort) view.sort(hsortCmp(state.hsort));
    else view.sort(cmp);
    updateHeaderSort();
    state.page = 1;
    renderCount();
    renderKpis(view);
    renderTable();
  }

  function renderCount(){
    document.getElementById('count').textContent = '命中 ' + view.length + ' / ' + DATA.length + ' 条';
  }

  function renderKpis(rows){
    if(CUR_TAB === 'collation' || CUR_TAB === 'events') return;   // 勘误/历史事件 tab 由各自 KPI 接管
    var n = rows.length;
    var paired = rows.filter(function(r){ return r.status==='已配对'; }).length;
    var unpaired = rows.filter(function(r){ return r.status==='未配对'; }).length;
    var zero = rows.filter(function(r){ return r.dev_days===0; }).length;
    var devsP = rows.filter(function(r){ return r.status==='已配对' && r.dev_days!==null && r.dev_days!==undefined; }).map(function(r){ return r.dev_days; });
    var mad = devsP.length ? (devsP.reduce(function(a,v){ return a + Math.abs(v); }, 0) / devsP.length) : 0;
    var pdAll = rows.filter(function(r){ return r.phase_dev!==null && r.phase_dev!==undefined; });
    var pdZero = pdAll.filter(function(r){ return r.phase_dev===0; }).length;
    var corr = rows.filter(function(r){ return (r.corr||0)>=1; }).length;
    function dCount(d){ return rows.filter(function(r){ return r.detail===d; }).length; }
    var arr = [
      [n, '当前记录数', '筛选后 / 总 ' + DATA.length, '#e6edf3'],
      [paired, '已配对', '日/月食已与推算天象配对', '#3fb950'],
      [zero, '天象偏差 0', '已配对中同日 · 占已配对 ' + (paired ? (100*zero/paired).toFixed(1) : '0') + '%', '#3fb950'],
      [pdAll.length ? (100*pdZero/pdAll.length).toFixed(1) + '%' : '—', '月相偏差 0 率', '0 值 ' + pdZero + ' / 有月相偏差 ' + pdAll.length, '#58a6ff'],
      [devsP.length ? mad.toFixed(2) + ' 天' : '—', '平均|天象偏差|·已配对', '已配对 ' + devsP.length + ' 条', '#d2a8ff'],
      [unpaired, '未配对', '未与推算天象配对（明细见 detail）', '#8b98a8'],
      [rows.filter(function(r){ return r.place==='都城可见'; }).length, '都城可见', '已配对中都城可见', '#79c0ff'],
      [dCount('no_match'), '无对应天象', 'detail · 日/月食', '#8b98a8'],
      [dCount('repaired'), '天象反推校正', 'detail · ±3~10 年强匹配', '#e3b341'],
      [dCount('dated'), '历日可定', 'detail · 无星历类干支日定到具体日期', '#56d4dd'],
      [dCount('ephem'), '星历复核通过', 'detail · 非食类星历检验命中', '#3fb950'],
      [dCount('ephem_no'), '星历复核未通过', 'detail · 非食类星历检验未命中', '#f85149'],
      [dCount('no_ephem'), '无星历可比', 'detail · 仅年号纪年', '#bc8cff'],
      [dCount('undated'), '无法定年', 'detail · 卷首/追述无年号', '#6e7681'],
      [dCount('ancient'), '上古·待推算', 'detail · 公元纪年留空', '#d2a8ff'],
      [corr, '他书互证', '同一事件另见 ≥1 部书（已并入互证）', '#e3b341'],
      [rows.filter(function(r){ return r.ver==='异'; }).length, '他本有异文', '与维基文库本对校文字有异', '#f0883a']
    ];
    document.getElementById('kpis').innerHTML = kpiCards(arr);
  }

  // ---------------- 表格 ----------------
  function rowHtml(r){
    var q = state.q.trim();
    function dash(v){ return (v === null || v === undefined || v === '') ? '—' : esc(v); }
    var dev = r.dev_days;
    var devTxt = (dev === null || dev === undefined) ? '—' : ((dev > 0 ? '+' : '') + dev);
    var devStyle = (dev === null || dev === undefined) ? ' style="color:#6b7683"' : (dev === 0 ? '' : ' style="color:#e3b341"');
    var pd = r.phase_dev;
    var pdTxt = (pd === null || pd === undefined) ? '—' : ((pd > 0 ? '+' : '') + pd);
    var pdStyle = (pd === null || pd === undefined) ? ' style="color:#6b7683"' : (pd === 0 ? '' : ' style="color:#e3b341"');
    return '<tr class="main" data-id="'+esc(r.id)+'">'+
      '<td class="num">'+esc(r.id)+'</td>'+
      '<td class="num">'+dash(r.obs_type)+'</td>'+
      '<td class="txt" style="max-width:150px"><span class="t" style="max-width:150px">'+esc(r.phenomenon||'—')+'</span></td>'+
      '<td class="num"'+devStyle+'>'+devTxt+'</td>'+
      '<td class="num">'+esc(r.book_full||r.book)+'·卷'+esc(r.juan)+'<div class="muted" style="font-size:11px">'+esc(r.kind||'')+(r.edition?' · '+esc(r.edition):'')+'</div></td>'+
      '<td class="num">'+esc(r.dyn_label||'—')+'</td>'+
      '<td class="num">'+esc(eraCn(r))+'</td>'+
      '<td class="num">'+esc(r.emperor||'—')+'</td>'+
      '<td class="num">'+dash(r.ad_year)+'</td>'+
      '<td class="num">'+dash(r.ad_month)+'</td>'+
      '<td class="num">'+dash(r.ad_day)+'</td>'+
      '<td class="num">'+dash(r.gz_year)+'</td>'+
      '<td class="num">'+dash(r.gz_month)+'</td>'+
      '<td class="num">'+dash(r.gz_day)+'</td>'+
      '<td class="num">'+dash(r.phase_text)+'</td>'+
      '<td class="num">'+dash(r.phase_calc)+'</td>'+
      '<td class="num"'+pdStyle+'>'+pdTxt+'</td>'+
      '<td>'+statusHtml(r.status)+'</td>'+
      '<td class="num">'+(r.place ? esc(r.place) : '<span class="muted">—</span>')+'</td>'+
      '<td class="page">'+esc(r.pb||'—')+(r.pb_off!==null&&r.pb_off!==undefined?'<div class="muted">第'+(r.pb_off+1)+'字</div>':'')+'</td>'+
      '<td class="txt"><span class="t">'+(q?highlight(r.text,q):esc(r.text))+'</span></td>'+
      '<td class="corr">'+(r.corr?('另见 '+r.corr+' 书'):'—')+'</td>'+
    '</tr>';
  }

  function verHtml(r){
    if(!r.ver) return '<span class="muted">—（未比对）</span>';
    if(r.ver==='同') return '<span style="color:#3fb950">同</span> <span class="muted">（他本文字一致）</span>';
    if(r.ver==='缺') return '<span style="color:#e3b341">缺</span> <span class="muted">（他本未检得对应文字）</span>';
    return '<span style="color:#f0883e;font-weight:600">异</span> <span class="muted">'+esc(r.ver_diff||'')+'</span>';
  }

  function detailHtml(r){
    var e = r.ecl;
    var months = monthCn(r.month) + (r.leap ? '（闰）' : '');
    var q = state.q.trim();
    var devN = (r.dev_days === null || r.dev_days === undefined) ? null : r.dev_days;
    var dev = (devN === null) ? '—' : ((devN > 0 ? '+' : '') + devN + ' 天');
    var pd = r.phase_dev;
    var adTxt = (r.ad_year === null || r.ad_year === undefined) ? '—' : (fmtYear(r.ad_year) + (r.ad_month ? ('-' + r.ad_month + '-' + r.ad_day) : ''));
    var isLun = (r.obs_type === '月食');
    var isEph = (r.obs_type === '日食' || r.obs_type === '月食');
    var ehtml = e ? (isLun ? (
      '<div class="kv"><b>月食类型</b><span>'+esc(e.kind || (e.umbral ? '本影食' : '半影食'))+'</span>'+
      '<b>望时(食甚)</b><span>'+esc(e.julian)+'</span>'+
      '<b>都城可见</b><span>'+esc(visTxt(e.vis))+'</span>'+
      '<b>本影食分</b><span>'+esc(e.umag)+'</span>'+
      '<b>半影食分</b><span>'+esc(e.pmag)+'</span>'+
      '<b>月亮高度</b><span>'+esc(e.alt===null||e.alt===undefined?'—':e.alt+'°')+'</span>'+
      '<b>地方日/日差</b><span>'+esc(e.day)+' / '+esc(e.day_delta)+' 天</span></div>'
    ) : (
      '<div class="kv"><b>日食时刻</b><span>'+esc(e.julian)+'</span>'+
      '<b>都城可见</b><span>'+esc(visTxt(e.vis))+'</span>'+
      '<b>食分亏分</b><span>'+esc(e.df)+' 角分</span>'+
      '<b>太阳高度</b><span>'+esc(e.alt===null||e.alt===undefined?'—':e.alt+'°')+'</span>'+
      '<b>日面距</b><span>'+esc(e.geo_sep)+'°</span>'+
      '<b>地方日/日差</b><span>'+esc(e.day)+' / '+esc(e.day_delta)+' 天</span></div>'
    )) : '<div class="muted">'+(isEph ? '该条未匹配到'+(isLun?'月食':'日食')+'目录中的对应天象。'+(devN !== null ? '偏差 '+esc(dev)+' = 干支+月相所定候选日到同类最近一次'+(isLun?'月食':'日食')+'的距离（非观测差）。' : '') : '非星历类天象，无星历可比对（按历日指纹与纪年评定）。')+'</div>';
    return '<tr class="detail"><td colspan="22"><div class="dbox">'+
      '<div class="quote">'+(q?highlight(r.text,q):esc(r.text))+'</div>'+
      '<div><h4>出处与页码</h4><div class="kv">'+
        '<b>史书·卷</b><span>'+esc(r.book_full||r.book)+' · 卷'+esc(r.juan)+' · '+esc(r.kind||'')+'</span>'+
        '<b>篇目</b><span>'+esc(r.juan_title||'—')+'</span>'+
        '<b>版本</b><span>'+esc(r.edition||'—')+(r.wiki_edition?' <span class="muted">（对照本：'+esc(r.wiki_edition)+'）</span>':'')+'</span>'+
        '<b>他本文字</b><span>'+verHtml(r)+'</span>'+
        '<b>页标</b><span style="font-family:ui-monospace,Consolas,monospace">'+esc(r.pb||'—')+'</span>'+
        '<b>页内位置</b><span>'+(r.pb_off!==null&&r.pb_off!==undefined?('第 '+(r.pb_off+1)+' 字（正文偏移 '+r.pb_off+'）'):'—')+'</span>'+
        '<b>原文偏移</b><span>'+esc(r.pos)+'</span>'+
      '</div></div>'+
      '<div><h4>纪年与帝王</h4><div class="kv">'+
        '<b>朝代</b><span>'+esc(r.dyn_label||'—')+'</span>'+
        '<b>年号纪年</b><span>'+esc(eraCn(r))+(r.ancient?' <span class="muted">上古·无绝对纪年</span>':(r.era_explicit?' <span class="muted">明示</span>':' <span class="muted">承前推得</span>'))+'</span>'+
        '<b>时任帝王</b><span>'+esc(r.emperor||'—')+'</span>'+
        '<b>公元日期</b><span>'+esc(adTxt)+(r.ad_year!==null&&r.ad_year!==undefined&&r.ad_year<=0?' <span class="muted">（负数=公元前）</span>':'')+'</span>'+
        '<b>干支日期</b><span>'+esc((r.gz_year||'—')+'年 '+(r.gz_month||'—')+'月 '+(r.gz_day||'—')+'日')+'</span>'+
        '<b>自述年</b><span>'+esc(fmtYear(r.year))+'（天文纪年 '+esc(r.year)+'）</span>'+
        '<b>定位年/偏移</b><span>'+(r.astro_year===null||r.astro_year===undefined?'—':esc(fmtYear(r.astro_year))+'（年偏移 '+(r.drift>0?'+':'')+r.drift+' 年）')+'</span>'+
        '<b>天象偏差值</b><span>'+esc(dev)+'</span>'+
        '<b>地点</b><span>'+(r.place?esc(r.place)+'（可见：'+esc(r.vis_cities||'—')+'）':'—')+'</span>'+
        '<b>观测都城</b><span>'+esc(r.cap||'—')+'</span>'+
      '</div></div>'+
      '<div><h4>天象与历日</h4><div class="kv">'+
        '<b>类型/断言</b><span>'+esc(r.obs_type||'—')+' · '+esc(r.phenomenon||'—')+'</span>'+
        '<b>月/月相</b><span>'+esc(months||'—')+' · 记「'+esc(r.phase_text||'—')+'」/ 推「'+esc(r.phase_calc||'—')+'」</span>'+
        '<b>月相偏差值</b><span>'+esc(pd===null||pd===undefined?'—':((pd>0?'+':'')+pd+' 天'))+'</span>'+
        '<b>干支日</b><span>'+esc(r.gz_day||r.gz_name||'—')+'</span>'+
        '<b>候选日</b><span>'+esc(r.julian||'—')+'（JDN '+esc(r.jdn===null||r.jdn===undefined?'—':r.jdn)+'）</span>'+
        '<b>日序/距朔</b><span>月内第 '+esc(r.dom===null||r.dom===undefined?'—':r.dom)+' 日 · 距下朔 '+esc(r.to_next===null||r.to_next===undefined?'—':r.to_next)+' 天</span>'+
        '<b>月相自洽</b><span>'+(r.phase_ok===null||r.phase_ok===undefined?'—':(r.phase_ok?'是':'否'))+'</span>'+
        '<b>月序(中气)</b><span>'+(r.month_label===null||r.month_label===undefined?'—':monthCn(r.month_label))+' · '+(r.month_ok===null||r.month_ok===undefined?'无法判定':(r.month_ok?'相符':'不符'))+'</span>'+
        '<b>状态</b><span>'+statusHtml(r.status)+' <span class="muted">（'+esc(DETAIL_CN[r.detail]||r.detail||'—')+'）</span></span>'+
      '</div></div>'+
      '<div><h4>'+(r.obs_type==='月食'?'月食匹配':(r.obs_type==='日食'?'日食匹配':'星历比对'))+'</h4>'+ehtml+'</div>'+
      '<div><h4>互证</h4><div class="kv">'+
        '<b>文本互证</b><span>'+(r.corr?('同一事件另见 '+esc(r.corr)+' 部书（已并入互证）：'+esc(typeof r.corr_books==='string' ? r.corr_books : ((r.corr_books||[]).join('、')))):'无他书互证')+'</span>'+
      '</div></div>'+
      '<div class="quote" style="font-size:12px"><b class="muted">篇目全称：</b>'+esc(r.juan_title||'—')+'</div>'+
    '</div></td></tr>';
  }

  function renderTable(){
    var tb = document.getElementById('tbody');
    var start = (state.page-1)*state.size, end = Math.min(start+state.size, view.length);
    var parts = [];
    for(var i=start;i<end;i++){
      var r = view[i];
      parts.push(rowHtml(r));
      if(state.open===r.id) parts.push(detailHtml(r));
    }
    tb.innerHTML = parts.join('');
    renderPager();
  }

  function renderPager(){
    var pages = Math.max(1, Math.ceil(view.length/state.size));
    if(state.page>pages) state.page=pages;
    var el = document.getElementById('pager');
    var html = '<button id="pFirst" '+(state.page<=1?'disabled':'')+'>« 首页</button>'+
      '<button id="pPrev" '+(state.page<=1?'disabled':'')+'>‹ 上一页</button>'+
      '<span class="info">第 '+state.page+' / '+pages+' 页 · 每页 '+state.size+' 条</span>'+
      '<button id="pNext" '+(state.page>=pages?'disabled':'')+'>下一页 ›</button>'+
      '<button id="pLast" '+(state.page>=pages?'disabled':'')+'>末页 »</button>'+
      '<select id="pSize" style="background:#141a22;color:#e6edf3;border:1px solid #334155;border-radius:5px;padding:4px 8px">'+
        [25,50,100,200].map(function(s){return '<option value="'+s+'"'+(s===state.size?' selected':'')+'>'+s+' 条/页</option>';}).join('')+
      '</select>';
    el.innerHTML = html;
    document.getElementById('pFirst').onclick = function(){ state.page=1; renderTable(); };
    document.getElementById('pPrev').onclick = function(){ if(state.page>1){state.page--; renderTable();} };
    document.getElementById('pNext').onclick = function(){ if(state.page<pages){state.page++; renderTable();} };
    document.getElementById('pLast').onclick = function(){ state.page=pages; renderTable(); };
    document.getElementById('pSize').onchange = function(){ state.size=parseInt(this.value,10); state.page=1; renderTable(); };
  }

  // 行点击展开
  document.getElementById('tbody').addEventListener('click', function(ev){
    var tr = ev.target.closest('tr.main');
    if(!tr) return;
    var id = tr.getAttribute('data-id');
    state.open = (state.open===id) ? null : id;
    renderTable();
    if(state.open){
      var el = document.querySelector('tr.detail');
      if(el) el.scrollIntoView({block:'nearest'});
    }
  });

  // 筛选事件
  document.getElementById('q').addEventListener('input', function(){ state.q=this.value; applyFilter(); });
  ['fBook','fType','fDyn','fStatus','fCap','sort'].forEach(function(id){
    document.getElementById(id).addEventListener('change', function(){
      if(id==='fBook') state.book=this.value;
      else if(id==='fType') state.type=this.value;
      else if(id==='fDyn') state.dyn=this.value;
      else if(id==='fStatus') state.status=this.value;
      else if(id==='fCap') state.cap=this.value;
      else { state.sort=this.value; state.hsort=null; }
      applyFilter();
    });
  });
  document.getElementById('reset').onclick = function(){
    state.q=''; state.book=''; state.type=''; state.dyn=''; state.status=''; state.cap=''; state.sort='paired'; state.hsort=null; state.open=null;
    ['q','fBook','fType','fDyn','fStatus','fCap','sort'].forEach(function(id){ document.getElementById(id).value = (id==='sort'?'paired':''); });
    applyFilter();
  };
  // 表头排序：每一列均可点击，双三角指示升/降序
  document.querySelectorAll('#tbl thead th').forEach(function(th){
    var k = th.getAttribute('data-k');
    if (!k) return;
    if (!th.querySelector('.sortico')) th.insertAdjacentHTML('beforeend', '<span class="sortico"><i class="up"></i><i class="down"></i></span>');
    th.addEventListener('click', function(){
      if (state.hsort && state.hsort.k === k) state.hsort.dir = (state.hsort.dir === 'asc' ? 'desc' : 'asc');
      else state.hsort = {k: k, dir: (k === 'corr') ? 'desc' : 'asc'};
      applyFilter();
    });
  });

  // ---------------- 统计 ----------------
  function countBy(rows, fn){ var m={}; rows.forEach(function(r){ var k=fn(r); if(k===null||k===undefined) k='（无）'; m[k]=(m[k]||0)+1; }); return m; }
  function barsHtml(obj, order, colorFn){
    var keys = order || Object.keys(obj).sort(function(a,b){ return obj[b]-obj[a]; });
    var max = Math.max.apply(null, keys.map(function(k){ return obj[k]||0; }).concat([1]));
    return keys.map(function(k){
      var v=obj[k]||0; var c=colorFn?colorFn(k):'#58a6ff';
      return '<div class="hbar"><div>'+esc(STATUS_CN[k]||k)+'</div><div class="track"><div class="fill" style="width:'+(100*v/max).toFixed(1)+'%;background:'+c+'"></div></div><div style="text-align:right">'+v+'</div></div>';
    }).join('');
  }
  // ---------------- 统计 tab 小表（每列可排序） ----------------
  var MINI = {book: {sort: {k: 'ord', dir: 'asc'}, cols: null, rows: null, total: null},
              dyn:  {sort: {k: 'ord', dir: 'asc'}, cols: null, rows: null, total: null}};
  function drawMini(name){
    var st = MINI[name], cont = document.getElementById(name === 'book' ? 'stBook' : 'stDyn');
    if (!st.rows) return;
    var cols = st.cols, rows = st.rows, s = st.sort.dir === 'desc' ? -1 : 1;
    rows = rows.slice().sort(function(a, b){
      var x = a[st.sort.k], y = b[st.sort.k];
      var nx = (x === null || x === undefined), ny = (y === null || y === undefined);
      if (nx && ny) return 0;
      if (nx) return 1;
      if (ny) return -1;
      if (typeof x === 'string') return x.localeCompare(y, 'zh-Hans-CN') * s;
      return (x - y) * s;
    });
    var h = '<table class="mini"><thead><tr>';
    cols.forEach(function(c){
      var cls = 'sortico' + ((st.sort.k === c.k) ? (st.sort.dir === 'desc' ? ' desc' : ' asc') : '');
      h += '<th class="sortth" data-k="' + c.k + '">' + esc(c.label) + '<span class="' + cls + '"><i class="up"></i><i class="down"></i></span></th>';
    });
    h += '</tr></thead><tbody>';
    rows.forEach(function(r){ h += '<tr>' + cols.map(function(c){ return '<td' + (c.num ? ' class="num"' : '') + '>' + c.html(r) + '</td>'; }).join('') + '</tr>'; });
    if (st.total) h += '<tr style="font-weight:700;border-top:1px solid #334155">' + cols.map(function(c){ return '<td' + (c.num ? ' class="num"' : '') + '>' + c.html(st.total) + '</td>'; }).join('') + '</tr>';
    h += '</tbody></table>';
    cont.innerHTML = h;
    cont.querySelectorAll('th.sortth').forEach(function(th){
      th.onclick = function(){
        var k = th.getAttribute('data-k');
        if (st.sort.k === k) st.sort.dir = (st.sort.dir === 'asc' ? 'desc' : 'asc');
        else { st.sort.k = k; st.sort.dir = (typeof st.rows[0][k] === 'string') ? 'asc' : 'desc'; }
        drawMini(name);
      };
    });
  }
  function buildMiniTables(){
    function devStat(rs){
      var paired = rs.filter(function(r){ return r.status === '已配对'; }).length;
      var zero = rs.filter(function(r){ return r.dev_days === 0; }).length;
      var devs = rs.filter(function(r){ return r.status === '已配对' && r.dev_days !== null && r.dev_days !== undefined; }).map(function(r){ return r.dev_days; });
      var mad = devs.length ? devs.reduce(function(s, v){ return s + Math.abs(v); }, 0) / devs.length : null;
      var pdAll = rs.filter(function(r){ return r.phase_dev !== null && r.phase_dev !== undefined; });
      var pdZero = pdAll.filter(function(r){ return r.phase_dev === 0; }).length;
      var pmad = pdAll.length ? pdAll.reduce(function(s, r){ return s + Math.abs(r.phase_dev); }, 0) / pdAll.length : null;
      return {paired: paired, zero: zero, zr: paired ? Math.round(100 * zero / paired) : 0, mdev: mad,
              ppr: pdAll.length ? Math.round(100 * pdZero / pdAll.length) : null, pmdev: pmad};
    }
    var books = BOOK_ORDER.filter(function(b){ return DATA.some(function(r){ return r.book === b; }); });
    var bookRows = books.map(function(b, i){
      var rs = DATA.filter(function(r){ return r.book === b; });
      var n = rs.length;
      var rep = rs.filter(function(r){ return r.detail === 'repaired'; }).length;
      var nm = rs.filter(function(r){ return r.detail === 'no_match'; }).length;
      var un = rs.filter(function(r){ return r.detail === 'undated'; }).length;
      var loc = rs.filter(function(r){ return r.place === '都城可见'; }).length;
      var co = rs.filter(function(r){ return (r.corr || 0) >= 1; }).length;
      var p = devStat(rs);
      return {ord: i, book: b, n: n, paired: p.paired, zero: p.zero, zr: p.zr, mdev: p.mdev,
              ppr: p.ppr, pmdev: p.pmdev, loc: loc, rep: rep, nm: nm, un: un,
              cor: n ? Math.round(100 * co / n) : 0};
    });
    MINI.book.cols = [
      {k: 'book', label: '史书', html: function(r){ return esc(r.book); }},
      {k: 'n', label: '记录', num: true, html: function(r){ return r.n; }},
      {k: 'paired', label: '已配对', num: true, html: function(r){ return r.paired; }},
      {k: 'zero', label: '天象偏差0', num: true, html: function(r){ return r.zero; }},
      {k: 'zr', label: '偏差0率', num: true, html: function(r){ return r.zr + '%'; }},
      {k: 'mdev', label: '平均|天象偏差|(天)', num: true, html: function(r){ return r.mdev === null ? '—' : r.mdev.toFixed(2); }},
      {k: 'ppr', label: '月相偏差0率', num: true, html: function(r){ return r.ppr === null ? '—' : r.ppr + '%'; }},
      {k: 'pmdev', label: '平均|月相偏差|(天)', num: true, html: function(r){ return r.pmdev === null ? '—' : r.pmdev.toFixed(2); }},
      {k: 'loc', label: '都城可见', num: true, html: function(r){ return r.loc; }},
      {k: 'rep', label: '反推校正', num: true, html: function(r){ return r.rep; }},
      {k: 'nm', label: '无匹配', num: true, html: function(r){ return r.nm; }},
      {k: 'un', label: '无法定年', num: true, html: function(r){ return r.un; }},
      {k: 'cor', label: '互证率', num: true, html: function(r){ return r.cor + '%'; }}
    ];
    var allRs = DATA;
    var pAll = devStat(allRs);
    var tot = {ord: -1, book: '合计', n: allRs.length,
               paired: pAll.paired, zero: pAll.zero, zr: pAll.zr, mdev: pAll.mdev,
               ppr: pAll.ppr, pmdev: pAll.pmdev,
               loc: allRs.filter(function(r){ return r.place === '都城可见'; }).length,
               rep: allRs.filter(function(r){ return r.detail === 'repaired'; }).length,
               nm: allRs.filter(function(r){ return r.detail === 'no_match'; }).length,
               un: allRs.filter(function(r){ return r.detail === 'undated'; }).length,
               cor: allRs.length ? Math.round(100 * allRs.filter(function(r){ return (r.corr || 0) >= 1; }).length / allRs.length) : 0};
    MINI.book.rows = bookRows;
    MINI.book.total = tot;
    drawMini('book');

    var dyns = DYN_ORDER.filter(function(d){ return DATA.some(function(r){ return r.dyn_label === d; }); });
    var extra = [];
    DATA.forEach(function(r){ if (r.dyn_label && dyns.indexOf(r.dyn_label) < 0 && extra.indexOf(r.dyn_label) < 0) extra.push(r.dyn_label); });
    dyns = dyns.concat(extra);
    var dynRows = dyns.map(function(d, i){
      var rs = DATA.filter(function(r){ return r.dyn_label === d; });
      var n = rs.length;
      var co = rs.filter(function(r){ return (r.corr || 0) >= 1; }).length;
      var p = devStat(rs);
      return {ord: i, dyn: d, n: n, paired: p.paired, zero: p.zero, zr: p.zr, mdev: p.mdev,
              ppr: p.ppr, pmdev: p.pmdev,
              cor: n ? Math.round(100 * co / n) : 0};
    });
    MINI.dyn.cols = [
      {k: 'dyn', label: '朝代', html: function(r){ return esc(r.dyn); }},
      {k: 'n', label: '记录', num: true, html: function(r){ return r.n; }},
      {k: 'paired', label: '已配对', num: true, html: function(r){ return r.paired; }},
      {k: 'zero', label: '天象偏差0', num: true, html: function(r){ return r.zero; }},
      {k: 'zr', label: '偏差0率', num: true, html: function(r){ return r.zr + '%'; }},
      {k: 'mdev', label: '平均|天象偏差|(天)', num: true, html: function(r){ return r.mdev === null ? '—' : r.mdev.toFixed(2); }},
      {k: 'ppr', label: '月相偏差0率', num: true, html: function(r){ return r.ppr === null ? '—' : r.ppr + '%'; }},
      {k: 'pmdev', label: '平均|月相偏差|(天)', num: true, html: function(r){ return r.pmdev === null ? '—' : r.pmdev.toFixed(2); }},
      {k: 'cor', label: '互证率', num: true, html: function(r){ return r.cor + '%'; }}
    ];
    MINI.dyn.rows = dynRows;
    MINI.dyn.total = null;
    drawMini('dyn');
  }

  function devBins(rows, field, bins){
    var out = {}; bins.forEach(function(b){ out[b[2]] = 0; });
    rows.forEach(function(r){
      var v = r[field];
      if (v === null || v === undefined) { out['无'] = (out['无']||0) + 1; return; }
      var a = Math.abs(v);
      for (var i = 0; i < bins.length; i++) {
        if (a >= bins[i][0] && a <= bins[i][1]) { out[bins[i][2]]++; return; }
      }
      out['其他'] = (out['其他']||0) + 1;
    });
    return out;
  }
  function renderStats(){
    var devC = devBins(DATA, 'dev_days', [[0,0,'0（完全匹配）'],[1,1,'±1'],[2,10,'±2~±10'],[11,30,'±11~±30'],[31,60,'±31~±60'],[61,90,'±61~±90'],[91,100000,'±91以上']]);
    var pdC = devBins(DATA, 'phase_dev', [[0,0,'0（完全匹配）'],[1,1,'±1'],[2,5,'±2~±5'],[6,15,'±6~±15'],[16,100000,'±16以上']]);
    var devOrder = ['0（完全匹配）','±1','±2~±10','±11~±30','±31~±60','±61~±90','±91以上','无','其他'];
    var pdOrder = ['0（完全匹配）','±1','±2~±5','±6~±15','±16以上','无','其他'];
    function devCol(k){ return k.indexOf('0（') === 0 ? '#3fb950' : (k === '无' || k === '其他' ? '#6b7683' : '#e3b341'); }
    document.getElementById('stMatch').innerHTML =
      '<div class="muted" style="margin-bottom:4px">天象偏差值（天；已配对为食日与记载干支日的差，未配对为候选日到最近同类食日的距离；0 = 完全匹配）</div>' + barsHtml(devC, devOrder, devCol) +
      '<div class="muted" style="margin:12px 0 4px">月相偏差值（天；记载定位日 − 月相推算日，0 = 完全匹配；无 = 未记月相或无定位）</div>' + barsHtml(pdC, pdOrder, devCol);
    var stC = countBy(DATA, function(r){ return r.status; });
    var detC = countBy(DATA, function(r){ return DETAIL_CN[r.detail] || r.detail; });
    document.getElementById('stStatus').innerHTML =
      '<div class="muted" style="margin-bottom:4px">状态（是否与实际推算天象配对）</div>' + barsHtml(stC, ['已配对','未配对'], function(k){ return k === '已配对' ? '#3fb950' : '#8b98a8'; }) +
      '<div class="muted" style="margin:12px 0 4px">明细（detail · 旧状态细分）</div>' + barsHtml(detC, null, function(){ return '#58a6ff'; }) +
      '<div class="muted" style="margin:12px 0 4px">地点（已配对日/月食按可见城市判定）</div>' + barsHtml(countBy(DATA.filter(function(r){ return r.place; }), function(r){ return r.place; }), PLACE_ORDER, function(){ return '#d2a8ff'; });

    buildMiniTables();

    // 高频年号
    var eraC = countBy(DATA.filter(function(r){ return r.era; }), function(r){ return r.era; });
    var top = Object.keys(eraC).sort(function(a,b){ return eraC[b]-eraC[a]; }).slice(0,20);
    document.getElementById('stEra').innerHTML = barsHtml(eraC, top);
    renderDynChart();
    renderTimeChart();
  }

  // ---------------- 图表：按朝代堆叠柱 / 时间段折线 ----------------
  var ST_TYPE = '全部';
  function statsRows(){ return ST_TYPE === '全部' ? DATA : DATA.filter(function(r){ return r.obs_type === ST_TYPE; }); }
  var LV_ORDER = ['已配对','未配对'];
  var LV_COL = {'已配对':'#3fb950','未配对':'#6b7683'};
  var LV_DESC = {'已配对':'已配对（与推算天象配对）','未配对':'未配对'};
  var BUCKET = 25;
  var tipEl = null;

  function niceStep(max, n){
    var raw = (max || 1) / (n || 5);
    var p = Math.pow(10, Math.floor(Math.log10(raw || 1)));
    var f = raw / p, nf;
    if (f <= 1) nf = 1; else if (f <= 2) nf = 2; else if (f <= 2.5) nf = 2.5; else if (f <= 5) nf = 5; else nf = 10;
    var st = nf * p;
    if (max <= 8 && st < 1) st = 1;
    return st;
  }
  function fmtYAxis(v){ return (v === Math.round(v)) ? String(v) : v.toFixed(1); }
  function axisYear(y){ return y <= 0 ? (1 - y) + ' BC' : '' + y; }
  function chartWidth(box){ return Math.max(820, Math.round(box.clientWidth || 900)); }
  function ensureTip(){
    if (!tipEl) { tipEl = document.createElement('div'); tipEl.className = 'tip'; tipEl.hidden = true; document.body.appendChild(tipEl); }
    return tipEl;
  }

  function renderDynChart(){
    var box = document.getElementById('dynChart');
    if (!box) return;
    var RD = statsRows();
    var present = {};
    RD.forEach(function(r){ if (r.dyn_label) present[r.dyn_label] = true; });
    var dyns = DYN_ORDER.filter(function(d){ return present[d]; });
    Object.keys(present).forEach(function(d){ if (dyns.indexOf(d) < 0) dyns.push(d); });
    var rows = dyns.map(function(d){
      var rs = RD.filter(function(r){ return r.dyn_label === d; });
      var c = {'已配对':0,'未配对':0};
      rs.forEach(function(r){ c[r.status] = (c[r.status]||0) + 1; });
      return {dyn:d, n:rs.length, c:c};
    });
    var W = chartWidth(box), H = 350;
    var m = {l:40, r:12, t:24, b:72};
    var pw = W - m.l - m.r, ph = H - m.t - m.b;
    var max = Math.max.apply(null, rows.map(function(r){ return r.n; }).concat([1]));
    var step = niceStep(max, 5), ymax = Math.max(step, Math.ceil(max / step) * step);
    var slot = pw / Math.max(1, rows.length);
    var bw = Math.max(4, Math.min(38, slot * 0.7));
    var s = [];
    for (var t = 0; t <= ymax + 1e-9; t += step) {
      var y = m.t + ph - ph * t / ymax;
      s.push('<line x1="' + m.l + '" y1="' + y.toFixed(1) + '" x2="' + (W - m.r) + '" y2="' + y.toFixed(1) + '" stroke="' + (t === 0 ? '#334155' : '#1f2a36') + '" stroke-width="1"/>');
      s.push('<text x="' + (m.l - 6) + '" y="' + (y + 4).toFixed(1) + '" text-anchor="end" fill="#8b98a8" font-size="11">' + fmtYAxis(t) + '</text>');
    }
    rows.forEach(function(r, i){
      var xc = m.l + slot * (i + 0.5);
      var acc = 0;
      LV_ORDER.forEach(function(lv){
        var v = r.c[lv]; if (!v) return;
        var h = ph * v / ymax;
        var y = m.t + ph - ph * (acc + v) / ymax;
        acc += v;
        s.push('<rect class="seg" x="' + (xc - bw / 2).toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + Math.max(0.8, h).toFixed(1) + '" fill="' + LV_COL[lv] + '"><title>' + esc(r.dyn) + ' · ' + lv + ' · ' + v + ' 条（共 ' + r.n + ' 条）</title></rect>');
      });
      if (r.n) s.push('<text x="' + xc.toFixed(1) + '" y="' + (m.t + ph - ph * r.n / ymax - 5).toFixed(1) + '" text-anchor="middle" fill="#c9d4df" font-size="11">' + r.n + '</text>');
      s.push('<text x="' + xc.toFixed(1) + '" y="' + (m.t + ph + 12) + '" fill="#9fb3c8" font-size="11" text-anchor="end" transform="rotate(-40 ' + xc.toFixed(1) + ' ' + (m.t + ph + 12) + ')">' + esc(r.dyn) + '</text>');
    });
    box.innerHTML = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="100%" height="' + H + '">' + s.join('') + '</svg>';
    document.getElementById('dynLegend').innerHTML =
      LV_ORDER.map(function(lv){ return '<span><i style="background:' + LV_COL[lv] + '"></i>' + LV_DESC[lv] + '</span>'; }).join('') +
      '<span class="muted">鼠标悬停柱段查看该朝代配对构成</span>';
  }

  function renderTimeChart(){
    var box = document.getElementById('timeChart');
    if (!box) return;
    var RD = statsRows();
    var seriesList = [];
    if (ST_TYPE === '全部') seriesList = [window.__ECL_SERIES__, window.__LUNAR_SERIES__];
    else if (ST_TYPE === '日食') seriesList = [window.__ECL_SERIES__];
    else if (ST_TYPE === '月食') seriesList = [window.__LUNAR_SERIES__];
    seriesList = seriesList.filter(Boolean);
    var ys = RD.map(function(r){ return (r.astro_year !== null && r.astro_year !== undefined) ? r.astro_year : r.year; })
                 .filter(function(y){ return y !== null && y !== undefined; });
    if (!ys.length) ys = [0];
    var minY = Math.min.apply(null, ys), maxY = Math.max.apply(null, ys);
    seriesList.forEach(function(ss){ minY = Math.min(minY, ss.min_year); maxY = Math.max(maxY, ss.max_year); });
    var b = BUCKET;
    var n = Math.max(1, Math.ceil((maxY - minY + 1) / b));
    var recC = new Array(n).fill(0), calC = new Array(n).fill(0);
    ys.forEach(function(y){ var k = Math.floor((y - minY) / b); if (k >= 0 && k < n) recC[k]++; });
    seriesList.forEach(function(ss){
      for (var yy = ss.min_year; yy <= ss.max_year; yy++) {
        var v = ss.vis[yy - ss.min_year]; if (!v) continue;
        var k = Math.floor((yy - minY) / b); if (k >= 0 && k < n) calC[k] += v;
      }
    });
    var W = chartWidth(box), H = 330;
    var m = {l:46, r:16, t:24, b:40};
    var pw = W - m.l - m.r, ph = H - m.t - m.b;
    var vmax = Math.max.apply(null, recC.concat(calC).concat([1]));
    var step = niceStep(vmax, 5), ytop = Math.max(step, Math.ceil(vmax / step) * step);
    function xOf(k){ return m.l + pw * (k + 0.5) / n; }
    function yOf(v){ return m.t + ph - ph * v / ytop; }
    var s = [];
    for (var t = 0; t <= ytop + 1e-9; t += step) {
      var y = yOf(t);
      s.push('<line x1="' + m.l + '" y1="' + y.toFixed(1) + '" x2="' + (W - m.r) + '" y2="' + y.toFixed(1) + '" stroke="' + (t === 0 ? '#334155' : '#1f2a36') + '" stroke-width="1"/>');
      s.push('<text x="' + (m.l - 6) + '" y="' + (y + 4).toFixed(1) + '" text-anchor="end" fill="#8b98a8" font-size="11">' + fmtYAxis(t) + '</text>');
    }
    var nt = Math.min(n, 9);
    for (var i = 0; i < nt; i++) {
      var kk = (nt === 1) ? 0 : Math.round(i * (n - 1) / (nt - 1));
      var xx = xOf(kk);
      var yr = minY + kk * b;
      s.push('<line x1="' + xx.toFixed(1) + '" y1="' + (m.t + ph) + '" x2="' + xx.toFixed(1) + '" y2="' + (m.t + ph + 4) + '" stroke="#334155"/>');
      s.push('<text x="' + xx.toFixed(1) + '" y="' + (m.t + ph + 17) + '" text-anchor="middle" fill="#8b98a8" font-size="11">' + esc(axisYear(yr)) + '</text>');
    }
    function poly(vals, color, name){
      var pts = [];
      for (var k = 0; k < n; k++) pts.push(xOf(k).toFixed(1) + ',' + yOf(vals[k]).toFixed(1));
      var out = '<polyline fill="none" stroke="' + color + '" stroke-width="' + (n > 400 ? 1.1 : 1.8) + '" stroke-linejoin="round" stroke-linecap="round" points="' + pts.join(' ') + '"/>';
      if (n <= 140) {
        for (var k2 = 0; k2 < n; k2++) out += '<circle cx="' + xOf(k2).toFixed(1) + '" cy="' + yOf(vals[k2]).toFixed(1) + '" r="2.4" fill="' + color + '"/>';
      }
      return out;
    }
    if (seriesList.length) s.push(poly(calC, '#58a6ff', '推算'));
    s.push(poly(recC, '#e3b341', '记载'));
    // 悬停热区
    for (var k3 = 0; k3 < n; k3++) {
      s.push('<rect class="hit" data-k="' + k3 + '" x="' + (m.l + pw * k3 / n).toFixed(2) + '" y="' + m.t + '" width="' + (pw / n).toFixed(2) + '" height="' + ph + '" fill="transparent"/>');
    }
    box.innerHTML = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="100%" height="' + H + '">' + s.join('') + '</svg>';
    var recTot = recC.reduce(function(a, c){ return a + c; }, 0);
    var calTot = calC.reduce(function(a, c){ return a + c; }, 0);
    var typeLabel = ST_TYPE === '全部' ? '日食+月食' : ST_TYPE;
    document.getElementById('timeLegend').innerHTML =
      '<span><span class="ln" style="border-top-color:#e3b341"></span>史书记载 · ' + esc(ST_TYPE === '全部' ? '全部类型' : ST_TYPE) + '（条）</span>' +
      (seriesList.length
        ? '<span><span class="ln" style="border-top-color:#58a6ff"></span>星历推算 · 都城可见 · ' + esc(typeLabel) + '（次）</span>'
        : '<span class="muted">该类型无星历推算（仅史书记载）</span>') +
      '<span class="muted">共 ' + n + ' 段 × ' + b + ' 年 · 记载合计 ' + recTot + ' 条' + (seriesList.length ? ' · 推算合计 ' + calTot + ' 次' : '') + '</span>';

    var tip = ensureTip();
    box.querySelectorAll('rect.hit').forEach(function(el){
      el.addEventListener('mousemove', function(ev){
        var k = parseInt(el.getAttribute('data-k'), 10);
        var y0 = minY + k * b, y1 = Math.min(maxY, y0 + b - 1);
        var ratio = seriesList.length && calC[k] ? (recC[k] / calC[k] * 100).toFixed(0) + '%' : '—';
        tip.innerHTML = '<b>' + esc(axisYear(y0)) + ' – ' + esc(axisYear(y1)) + '</b>（' + b + ' 年段）<br>' +
          '<span style="color:#e3b341">● 记载 ' + recC[k] + ' 条</span>' + (seriesList.length ? '　<span style="color:#58a6ff">● 推算 ' + calC[k] + ' 次</span>' : '') + '<br>' +
          (seriesList.length ? '<span class="muted">记载/推算 = ' + ratio + '</span>' : '<span class="muted">该类型无星历推算</span>');
        tip.hidden = false;
        var tw = tip.offsetWidth || 180;
        tip.style.left = Math.max(6, Math.min(window.innerWidth - tw - 8, ev.clientX + 14)) + 'px';
        tip.style.top = Math.max(6, ev.clientY - 52) + 'px';
      });
      el.addEventListener('mouseleave', function(){ tip.hidden = true; });
    });
  }

  // 分段尺度控件（1–1000 年，对数滑杆 + 数字框 + 快捷按钮）
  function bucketToLog(b){ return Math.round(Math.log(Math.max(1, Math.min(1000, b))) / Math.log(1000) * 1000); }
  function logToBucket(v){ return Math.max(1, Math.min(1000, Math.round(Math.pow(1000, v / 1000)))); }
  function setBucket(b){
    BUCKET = Math.max(1, Math.min(1000, Math.round(b || 1)));
    var num = document.getElementById('bucketNum'), log = document.getElementById('bucketLog');
    if (num) num.value = BUCKET;
    if (log) log.value = bucketToLog(BUCKET);
    document.querySelectorAll('#bucketPresets .btn').forEach(function(el){ el.classList.toggle('on', parseInt(el.getAttribute('data-b'), 10) === BUCKET); });
    renderTimeChart();
  }
  (function initBucketControls(){
    var pv = document.getElementById('bucketPresets');
    if (!pv) return;
    [1, 5, 10, 25, 50, 100, 250, 500, 1000].forEach(function(b){
      var el = document.createElement('button'); el.className = 'btn'; el.setAttribute('data-b', b); el.textContent = b + '年';
      el.onclick = function(){ setBucket(b); };
      pv.appendChild(el);
    });
    document.getElementById('bucketLog').addEventListener('input', function(){ setBucket(logToBucket(parseFloat(this.value))); });
    document.getElementById('bucketNum').addEventListener('change', function(){ var v = parseInt(this.value, 10); setBucket(isFinite(v) ? v : BUCKET); });
    document.getElementById('bucketNum').value = BUCKET;
    document.getElementById('bucketLog').value = bucketToLog(BUCKET);
  })();
  var rzTimer = null;
  window.addEventListener('resize', function(){
    clearTimeout(rzTimer);
    rzTimer = setTimeout(function(){
      var st = document.getElementById('tab-stats');
      if (st && !st.hidden) { renderDynChart(); renderTimeChart(); }
    }, 200);
  });

  // ---------------- 四库全书勘误 tab ----------------
  var COLL = (typeof window.__COLLATION__ !== 'undefined') ? window.__COLLATION__ : {auto: [], public: []};
  var CSTAT = {q:'', book:'', cat:'key', src:'all', batch:'all', sort:{k:'id', dir:'asc'}, page:1, size:100, rows:null, folded:true, expanded:{}};
  var CAT_ORDER = ['改字','异文','他本多字','四库脱字','字形异体'];
  function buildCollRows(){
    var rows = [];
    if(COLL.rows){
      COLL.rows.forEach(function(a, i){
        rows.push({id:'C'+(i+1), ord:i, src:'自动', batch:a[7]||'维基文库', book:(a[0]<0?'（各书通用）':COLL.books[a[0]]), juan:a[1], cat:a[2],
                   siku:a[3], wiki:a[4], ctx:a[5], n:a[6], srcnote:'出现 '+(a[6]||1)+' 次'});
      });
    }
    (COLL.pub||[]).forEach(function(e, i){
      rows.push({id:e.id, ord:-100000+i, src:'公开', batch:e.batch||'维基文库', book:e.book, juan:e.juan, cat:e.cat, siku:e.siku, wiki:e.wiki,
                 ctx:e.note, n:1, srcnote:e.src});
    });
    return rows;
  }
  var CALL = null;
  function collFilter(){
    if(!CALL) CALL = buildCollRows();
    var q = CSTAT.q.trim().toLowerCase();
    var out = CALL.filter(function(r){
      if(CSTAT.src==='auto' && r.src!=='自动') return false;
      if(CSTAT.src==='pub' && r.src!=='公开') return false;
      if(CSTAT.cat==='pub'){ if(r.src!=='公开') return false; }
      else if(CSTAT.cat==='key'){ if(r.cat==='字形异体') return false; }
      else if(CSTAT.cat){ if(r.cat!==CSTAT.cat) return false; }
      if(CSTAT.batch!=='all' && r.batch!==CSTAT.batch) return false;
      if(CSTAT.book && r.book!==CSTAT.book && (r.srcnote||'').indexOf(CSTAT.book)<0 && (r.book||'').indexOf(CSTAT.book)<0) return false;
      if(q){
        var hay = [r.id, r.book, r.juan, r.cat, r.siku, r.wiki, r.ctx, r.srcnote, r.batch].join(' ').toLowerCase();
        if(hay.indexOf(q)<0) return false;
      }
      return true;
    });
    var k = CSTAT.sort.k, dir = CSTAT.sort.dir==='desc' ? -1 : 1;
    out.sort(function(a,b){
      var x = k==='srcnote' ? r0(a) : a[k], y = k==='srcnote' ? r0(b) : b[k];
      function r0(o){ return o.srcnote||''; }
      x = (x===null||x===undefined)?'':x; y = (y===null||y===undefined)?'':y;
      if(k==='id'){ return ((a.ord||0)-(b.ord||0)) * dir; }
      return String(x).localeCompare(String(y),'zh-Hans-CN') * dir;
    });
    return out;
  }
  function collKey(r){ return (r.batch||'维基文库') + '\u0001' + r.cat + '\u0001' + (r.siku||'') + '\u0001' + (r.wiki||''); }
  function collRowHtml(r, cls){
    return '<tr class="'+cls+'">' +
      '<td class="num">'+esc(r.id)+'</td>' +
      '<td class="num">'+esc(r.src)+'</td>' +
      '<td class="num">'+esc(r.batch||'维基文库')+'</td>' +
      '<td class="num">'+esc(r.book)+'</td>' +
      '<td class="num">'+esc(r.juan)+'</td>' +
      '<td class="num">'+esc(r.cat)+'</td>' +
      '<td class="txt"><span class="t" style="max-width:240px">'+esc(r.siku||'—')+'</span></td>' +
      '<td class="txt"><span class="t" style="max-width:240px">'+esc(r.wiki||'—')+'</span></td>' +
      '<td class="txt"><span class="t" style="max-width:260px">'+esc(r.ctx||'—')+'</span></td>' +
      '<td class="txt"><span class="t" style="max-width:200px">'+esc(r.srcnote||'—')+'</span></td>' +
    '</tr>';
  }
  function foldColl(rows){
    // 仅折叠自动校勘中 (类别, 四库字, 他本字) 完全一致且 ≥2 条的行；公开记录永不折叠
    var groups = new Map();
    rows.forEach(function(r){
      if(r.src !== '自动') return;
      var k = collKey(r);
      if(!groups.has(k)) groups.set(k, []);
      groups.get(k).push(r);
    });
    var seen = new Set(), units = [];
    rows.forEach(function(r){
      if(r.src !== '自动'){ units.push({single: r}); return; }
      var k = collKey(r), g = groups.get(k);
      if(g.length < 2){ units.push({single: r}); return; }
      if(seen.has(k)) return;   // 已并入前面创建的组
      seen.add(k);
      var totalN = g.reduce(function(a, x){ return a + (x.n || 1); }, 0);
      var books = [], juans = [];
      g.forEach(function(x){ if(books.indexOf(x.book) < 0) books.push(x.book); if(juans.indexOf(x.juan) < 0) juans.push(x.juan); });
      units.push({group: true, key: k, members: g, rep: g[0],
        bookTxt: books.length > 1 ? '多书（' + books.length + ' 部）' : books[0],
        juanTxt: juans.length > 1 ? '多卷（' + juans.length + ' 卷）' : juans[0],
        totalN: totalN});
    });
    return units;
  }
  // 勘误 tab 顶部卡片：随当前筛选（书/类别/来源/批次/搜索）与折叠状态更新
  function renderCollKpis(rows, units){
    if(CUR_TAB !== 'collation') return;
    function cCount(cat){ return rows.filter(function(r){ return r.cat === cat; }).length; }
    var books = {};
    rows.forEach(function(r){ if(r.book && r.book !== '（各书通用）') books[r.book] = 1; });
    var arr = [
      [rows.length, '当前勘误条数', '筛选后 / 总 ' + CALL.length, '#e6edf3'],
      [units.length, CSTAT.folded ? '折叠组数' : '当前条数', CSTAT.folded ? '折叠开 · 同字替换合并为组' : '折叠关 · 逐条显示', '#58a6ff'],
      [rows.filter(function(r){ return r.src === '自动'; }).length, '自动校勘', '程序逐字对校', '#3fb950'],
      [rows.filter(function(r){ return r.src === '公开'; }).length, '公开记录', '人工校勘公开条目', '#e3b341'],
      [Object.keys(books).length, '涉及书数', '不含各书通用字形异体', '#79c0ff'],
      [cCount('异文'), '异文', '同位文字不同', '#f0883a'],
      [cCount('改字'), '改字', '文字被替换', '#d2a8ff'],
      [cCount('改字·违碍避讳'), '避讳改字', '避讳改字（如元→玄）', '#bc8cff'],
      [cCount('他本多字'), '他本多字', '四库本缺字', '#56d4dd'],
      [cCount('四库脱字'), '四库脱字', '他本缺字', '#56d4dd'],
      [cCount('字形异体'), '字形异体', '仅异体字形不同', '#8b98a8'],
      [rows.filter(function(r){ return (r.batch||'维基文库') === '维基文库'; }).length, '维基文库批次', '第一批 · 对维基文库本', '#58a6ff'],
      [rows.filter(function(r){ return r.batch === '永乐大典'; }).length, '永乐大典批次', '第二批 · 对永乐大典残本', '#3fb950']
    ];
    document.getElementById('kpis').innerHTML = kpiCards(arr);
  }
  function drawColl(){
    var rows = collFilter();
    var units = CSTAT.folded ? foldColl(rows) : rows.map(function(r){ return {single: r}; });
    renderCollKpis(rows, units);
    var pages = Math.max(1, Math.ceil(units.length/CSTAT.size));
    if(CSTAT.page>pages) CSTAT.page = pages;
    var start = (CSTAT.page-1)*CSTAT.size, end = Math.min(start+CSTAT.size, units.length);
    var parts = [];
    for(var i=start;i<end;i++){
      var u = units[i];
      if(!u.group){ parts.push(collRowHtml(u.single, u.single.src==='公开' ? 'coll-pub' : '')); continue; }
      var open = !!CSTAT.expanded[u.key];
      var first = u.members[0];
      parts.push('<tr class="coll-group" data-key="'+esc(u.key)+'">' +
        '<td class="num">'+(open ? '▾ ' : '▸ ') + esc(first.id)+'</td>' +
        '<td class="num">自动</td>' +
        '<td class="num">'+esc(first.batch||'维基文库')+'</td>' +
        '<td class="num">'+esc(u.bookTxt)+'</td>' +
        '<td class="num">'+esc(u.juanTxt)+'</td>' +
        '<td class="num">'+esc(first.cat)+'</td>' +
        '<td class="txt"><span class="t" style="max-width:240px">'+esc(first.siku||'—')+'</span></td>' +
        '<td class="txt"><span class="t" style="max-width:240px">'+esc(first.wiki||'—')+'</span></td>' +
        '<td class="txt"><span class="t" style="max-width:260px">共 '+u.members.length+' 条 · 出现 '+u.totalN+' 次'+(open ? '' : '（点击展开明细）')+'</span></td>' +
        '<td class="txt"><span class="t" style="max-width:200px">'+(open ? '已展开' : '折叠 '+u.members.length+' 条')+'</span></td>' +
      '</tr>');
      if(open){
        u.members.forEach(function(m){ parts.push(collRowHtml(m, 'coll-child')); });
      }
    }
    document.getElementById('cbColl').innerHTML = parts.join('');
    document.querySelectorAll('#cbColl tr.coll-group').forEach(function(tr){
      tr.onclick = function(){
        var k = tr.getAttribute('data-key');
        if(CSTAT.expanded[k]) delete CSTAT.expanded[k]; else CSTAT.expanded[k] = true;
        drawColl();
      };
    });
    document.getElementById('cCount').textContent = CSTAT.folded
      ? ('共 ' + rows.length + ' 条 · 折叠为 ' + units.length + ' 组')
      : ('共 ' + rows.length + ' 条');
    var pg = document.getElementById('cPager');
    var html = '<button id="cFirst" '+(CSTAT.page<=1?'disabled':'')+'>« 首页</button>' +
      '<button id="cPrev" '+(CSTAT.page<=1?'disabled':'')+'>‹ 上一页</button>' +
      '<span class="info">第 '+CSTAT.page+' / '+pages+' 页 · 每页 '+CSTAT.size+' '+(CSTAT.folded ? '组' : '条')+'</span>' +
      '<button id="cNext" '+(CSTAT.page>=pages?'disabled':'')+'>下一页 ›</button>' +
      '<button id="cLast" '+(CSTAT.page>=pages?'disabled':'')+'>末页 »</button>' +
      '<select id="cSize" style="background:#141a22;color:#e6edf3;border:1px solid #334155;border-radius:5px;padding:4px 8px">' +
      [50,100,200,500].map(function(n){ return '<option value="'+n+'"'+(n===CSTAT.size?' selected':'')+'>'+n+' 条/页</option>'; }).join('')+'</select>';
    pg.innerHTML = html;
    function go(p){ CSTAT.page = p; drawColl(); window.scrollTo({top:0,behavior:'smooth'}); }
    document.getElementById('cFirst').onclick = function(){ go(1); };
    document.getElementById('cPrev').onclick = function(){ go(Math.max(1,CSTAT.page-1)); };
    document.getElementById('cNext').onclick = function(){ go(Math.min(pages,CSTAT.page+1)); };
    document.getElementById('cLast').onclick = function(){ go(pages); };
    document.getElementById('cSize').onchange = function(){ CSTAT.size = parseInt(this.value,10); CSTAT.page = 1; drawColl(); };
  }
  (function initColl(){
    if(!document.getElementById('tblColl')) return;
    var books = COLL.books || BOOK_ORDER;
    fillSelect(document.getElementById('cBook'), books);
    document.getElementById('cBook').onchange = function(){ CSTAT.book = this.value; CSTAT.page = 1; CSTAT.expanded = {}; drawColl(); };
    document.getElementById('cCat').onchange = function(){ CSTAT.cat = this.value; CSTAT.page = 1; CSTAT.expanded = {}; drawColl(); };
    document.getElementById('cSrc').onchange = function(){ CSTAT.src = this.value; CSTAT.page = 1; CSTAT.expanded = {}; drawColl(); };
    document.getElementById('cBatch').onchange = function(){ CSTAT.batch = this.value; CSTAT.page = 1; CSTAT.expanded = {}; drawColl(); };
    document.getElementById('cq').oninput = function(){ CSTAT.q = this.value; CSTAT.page = 1; CSTAT.expanded = {}; drawColl(); };
    document.getElementById('cReset').onclick = function(){
      CSTAT.q=''; CSTAT.book=''; CSTAT.cat='key'; CSTAT.src='all'; CSTAT.batch='all'; CSTAT.page=1; CSTAT.sort={k:'id',dir:'asc'}; CSTAT.expanded={};
      CSTAT.folded = true; document.getElementById('cFold').textContent = '折叠同字替换：开';
      document.getElementById('cq').value=''; document.getElementById('cBook').value='';
      document.getElementById('cCat').value='key'; document.getElementById('cSrc').value='all'; document.getElementById('cBatch').value='all';
      drawColl();
    };
    document.querySelectorAll('#tblColl th').forEach(function(th){
      th.onclick = function(){
        var k = th.getAttribute('data-ck');
        if(CSTAT.sort.k===k) CSTAT.sort.dir = (CSTAT.sort.dir==='asc'?'desc':'asc');
        else CSTAT.sort = {k:k, dir: k==='id' ? 'asc' : 'asc'};
        document.querySelectorAll('#tblColl th').forEach(function(x){ x.classList.remove('asc','desc'); });
        th.classList.add(CSTAT.sort.dir);
        drawColl();
      };
    });
    document.getElementById('cFold').onclick = function(){
      CSTAT.folded = !CSTAT.folded; CSTAT.page = 1; CSTAT.expanded = {};
      this.textContent = '折叠同字替换：' + (CSTAT.folded ? '开' : '关');
      drawColl();
    };
    drawColl();
  })();

  // ---------------- 历史事件（按朝代分片懒加载） ----------------
  var EV_IDX = (typeof window.__EVENTS_INDEX__ !== 'undefined') ? window.__EVENTS_INDEX__ : null;
  var EV_CACHE = {};      // shard id -> 解码后的行数组
  var EV_LOADING = {};    // shard id -> true
  var EV_DYN_LABEL = { SHANGGU:'上古', XIA:'夏', SHANG:'商', ZHOU:'周', CHUNQIU:'春秋', ZHANGUO:'战国', QIN:'秦',
    XI_HAN:'西汉', XIN:'新', GENG_SH:'更始', DONG_HAN:'东汉',
    SAN_GUO_WEI:'曹魏', SAN_GUO_SHU:'蜀汉', SAN_GUO_WU:'孙吴', XI_JIN:'西晋',
    DONG_JIN:'东晋', LIU_SONG:'刘宋', NAN_QI:'南齐', NAN_LIANG:'南梁', CHEN:'南陈',
    BEI_WEI:'北魏', DONG_WEI:'东魏', BEI_QI:'北齐', XI_WEI:'西魏', BEI_ZHOU:'北周',
    SUI:'隋', TANG:'唐', WU_ZHOU:'武周', HOU_LIANG:'后梁', HOU_TANG:'后唐',
    HOU_JIN:'后晋', HOU_HAN:'后汉', HOU_ZHOU:'后周', SONG:'宋', LIAO:'辽',
    JIN_DYNASTY:'金', XI_XIA:'西夏', YUAN:'元', MING:'明' };
  // 史书 -> 所属分片（与 tools/z24_events.py 的 SHARDS 对应）
  var BOOK_SHARDS = { '史记':['early','zhanguo','xihan','antiquity'], '汉书':['xihan'], '后汉书':['donghan','antiquity'],
    '三国志':['sanguo'], '晋书':['xijin','nanchang'], '宋书':['nanchang'], '南齐书':['nanchang'],
    '梁书':['nanchang'], '陈书':['nanchang'], '魏书':['beichao'], '北齐书':['beichao'],
    '周书':['beichao'], '隋书':['sui'], '南史':['nanchang'], '北史':['beichao'],
    '旧唐书':['tang'], '新唐书':['tang'], '旧五代史':['wudai'], '新五代史':['wudai'],
    '宋史':['song'], '辽史':['liaojin'], '金史':['liaojin'], '元史':['yuan'], '明史':['ming'],
    '竹书纪年':['antiquity'], '帝王世纪':['antiquity'], '云笈七签':['antiquity'], '路史':['antiquity'],
    '吕氏春秋':['antiquity'], '年表(t.xlsx)':['antiquity'], '帝王列表.md':['antiquity'], '黄帝纪年.md':['antiquity'] };
  var EV = { q:'', book:'', dyn:'', cat:'', prec:'', corrOnly:false, conflictOnly:false,
             yMin:'', yMax:'', sort:'year', page:1, size:50, view:[], inited:false };

  function evDecode(t){
    return { id:t[0], book:t[1], juan:t[2], dyn:t[3], era:t[4], era_year:t[5], year:t[6],
             month:t[7], leap:!!t[8], gz:t[9], precision:t[10], cat:t[11], date_text:t[12],
             text:t[13], corr:(t[14] ? t[14].split(',') : []), ev_key:t[15], conflict:!!t[16],
             emperor:t[17], pb:t[18], hz:(t.length > 19 ? t[19] : null), gzfull:(t.length > 20 ? t[20] : null) };
  }
  function fmtHz(hz){
    if (hz === null || hz === undefined) return '—';
    if (hz === 1) return '元年';
    if (hz > 1) return hz + '年';
    return '前' + (-hz) + '年';
  }
  function evLoadShard(sid, cb){
    if (EV_CACHE[sid]) { cb && cb(); return; }
    if (EV_LOADING[sid]) { EV_LOADING[sid+'_wait'] = (EV_LOADING[sid+'_wait'] || []).concat(cb || []); return; }
    EV_LOADING[sid] = true;
    var sh = EV_IDX.shards.filter(function(s){ return s.id === sid; })[0];
    var sc = document.createElement('script');
    sc.src = 'data/output/' + sh.file;
    sc.onload = function(){
      var raw = window['__EVENTS_' + sid.toUpperCase() + '__'] || [];
      EV_CACHE[sid] = raw.map(evDecode);
      delete EV_LOADING[sid];
      var waits = EV_LOADING[sid+'_wait'] || []; delete EV_LOADING[sid+'_wait'];
      waits.concat(cb || []).forEach(function(f){ f && f(); });
    };
    sc.onerror = function(){ delete EV_LOADING[sid]; cb && cb(); };
    document.head.appendChild(sc);
  }
  function evRequiredShards(){
    if (EV.dyn && EV_IDX.shards.some(function(s){ return s.dyns && s.dyns.indexOf(EV.dyn) >= 0; }))
      return EV_IDX.shards.filter(function(s){ return s.dyns && s.dyns.indexOf(EV.dyn) >= 0; }).map(function(s){ return s.id; });
    if (EV.book && BOOK_SHARDS[EV.book]) return BOOK_SHARDS[EV.book];
    return EV_IDX.shards.map(function(s){ return s.id; });
  }
  function evEnsureAndDraw(done){
    var need = evRequiredShards().filter(function(id){ return !EV_CACHE[id]; });
    var countEl = document.getElementById('eCount');
    if (need.length) {
      countEl.textContent = '分片加载中… 已载入 ' + Object.keys(EV_CACHE).length + ' / ' + EV_IDX.shards.length;
      var pending = need.length;
      need.forEach(function(id){ evLoadShard(id, function(){ if(--pending <= 0) drawEvents(); }); });
    } else {
      drawEvents();
    }
    if (done) done();
  }
  function evDateCn(r){
    var parts = [];
    if (r.era) parts.push(eraCn({era:r.era, era_year:r.era_year}));
    if (r.leap && r.month) parts.push('闰');
    if (r.month) parts.push(monthCn(r.month));
    if (r.gz) parts.push(r.gz + '日');
    return parts.join(' ') || '—';
  }
  function evFilter(){
    var q = EV.q.trim().toLowerCase();
    var yMin = EV.yMin === '' ? null : parseInt(EV.yMin, 10);
    var yMax = EV.yMax === '' ? null : parseInt(EV.yMax, 10);
    var pool = [];
    evRequiredShards().forEach(function(id){ if (EV_CACHE[id]) pool = pool.concat(EV_CACHE[id]); });
    var out = pool.filter(function(r){
      if (EV.dyn && r.dyn !== EV.dyn) return false;
      if (EV.book && r.book !== EV.book) return false;
      if (EV.cat && r.cat !== EV.cat) return false;
      if (EV.prec && r.precision !== EV.prec) return false;
      if (EV.corrOnly && !r.corr.length) return false;
      if (EV.conflictOnly && !r.conflict) return false;
      if (yMin !== null && !isNaN(yMin) && (r.year === null || r.year < yMin)) return false;
      if (yMax !== null && !isNaN(yMax) && (r.year === null || r.year > yMax)) return false;
      if (q && (r.text + ' ' + (r.era || '') + ' ' + (r.emperor || '') + ' ' + r.book + ' ' + (r.gz || '') + ' ' + (r.gzfull || '') + ' ' + r.date_text).toLowerCase().indexOf(q) < 0) return false;
      return true;
    });
    out.sort(function(a, b){
      var ka, kb;
      if (EV.sort === 'year' || EV.sort === 'year_d') {
        ka = a.year === null ? Infinity : a.year; kb = b.year === null ? Infinity : b.year;
        if (ka !== kb) return EV.sort === 'year' ? ka - kb : kb - ka;
      } else if (EV.sort === 'book') {
        ka = BOOK_ORDER.indexOf(a.book) * 100000 + (a.juan || 0); kb = BOOK_ORDER.indexOf(b.book) * 100000 + (b.juan || 0);
        if (ka !== kb) return ka - kb;
      }
      return a.id < b.id ? -1 : 1;
    });
    return out;
  }
  function renderEvKpis(pool, view){
    if (CUR_TAB !== 'events') return;
    var corrN = pool.filter(function(r){ return r.corr.length; }).length;
    var evKeys = {};
    pool.forEach(function(r){ if (r.ev_key) evKeys[r.ev_key] = 1; });
    var dated = pool.filter(function(r){ return r.year !== null; }).length;
    document.getElementById('kpis').innerHTML = kpiCards([
      [EV_IDX.total.toLocaleString(), '事件总条数', '全部 ' + EV_IDX.shards.length + ' 分片'],
      [pool.length.toLocaleString(), '已载入事件', '已载 ' + Object.keys(EV_CACHE).length + ' / ' + EV_IDX.shards.length + ' 分片'],
      [view.length.toLocaleString(), '当前筛选', ''],
      [corrN.toLocaleString(), '互证记录', Object.keys(evKeys).length.toLocaleString() + ' 个互证组'],
      [pool.filter(function(r){ return r.conflict; }).length.toLocaleString(), '时间冲突记录', '独立成行待考'],
      [pool.length ? Math.round(dated * 100 / pool.length) + '%' : '—', '已定公元年率', dated.toLocaleString() + ' / ' + pool.length.toLocaleString()],
      [new Set(pool.map(function(r){ return r.book; })).size, '覆盖史书', ''],
      [new Set(pool.map(function(r){ return r.cat; })).size, '事件类型', ''],
    ]);
  }
  function drawEvents(){
    if (!EV_IDX) return;
    var rows = evFilter();
    EV.view = rows;
    var pool = [];
    evRequiredShards().forEach(function(id){ if (EV_CACHE[id]) pool = pool.concat(EV_CACHE[id]); });
    renderEvKpis(pool, rows);
    var pages = Math.max(1, Math.ceil(rows.length / EV.size));
    if (EV.page > pages) EV.page = pages;
    var start = (EV.page - 1) * EV.size, end = Math.min(start + EV.size, rows.length);
    var parts = [];
    for (var i = start; i < end; i++) {
      var r = rows[i];
      var flags = [];
      if (r.conflict) flags.push('<span class="ev-conf">⚠ 时间冲突</span>');
      if (r.corr.length) flags.push('<span class="ev-corr">互证：' + esc(r.corr.join('、')) + '</span>');
      parts.push('<tr>' +
        '<td class="num">' + esc(r.id) + '</td>' +
        '<td class="num">' + esc(fmtYear(r.year)) + '</td>' +
        '<td class="num">' + esc(fmtHz(r.hz)) + '</td>' +
        '<td class="ev-date">' + esc(r.gzfull || '—') + '</td>' +
        '<td class="ev-date">' + esc(evDateCn(r)) + '</td>' +
        '<td class="num">' + esc(r.book) + (r.juan ? '·卷' + r.juan : '') + '</td>' +
        '<td>' + esc(EV_DYN_LABEL[r.dyn] || r.dyn || '—') + '</td>' +
        '<td>' + esc(r.emperor || '—') + '</td>' +
        '<td class="ev-cat">' + esc(r.cat) + '</td>' +
        '<td class="ev-date">' + esc(r.date_text || '—') + '</td>' +
        '<td class="ev-text"><span class="t" title="' + esc(r.text) + '">' + esc(r.text) + '</span></td>' +
        '<td>' + (r.corr.length ? '<span class="ev-corr">' + esc(r.corr.map(function(b){ return '《' + b + '》'; }).join(' ')) + '</span>' : '<span class="muted">—</span>') + '</td>' +
        '<td>' + (flags.length ? flags.join(' ') : '<span class="muted">—</span>') + '</td>' +
      '</tr>');
    }
    document.getElementById('evBody').innerHTML = parts.join('') || '<tr><td colspan="13" class="ev-loading">无符合条件的记录（或分片尚未加载）。</td></tr>';
    document.getElementById('eCount').textContent =
      '共 ' + rows.length.toLocaleString() + ' 条 · 已载分片 ' + Object.keys(EV_CACHE).length + ' / ' + EV_IDX.shards.length;
    var pg = document.getElementById('ePager');
    var html = '<button id="eFirst" ' + (EV.page <= 1 ? 'disabled' : '') + '>« 首页</button>' +
      '<button id="ePrev" ' + (EV.page <= 1 ? 'disabled' : '') + '>‹ 上一页</button>' +
      '<span class="info">第 ' + EV.page + ' / ' + pages + ' 页 · 每页 ' + EV.size + ' 条</span>' +
      '<button id="eNext" ' + (EV.page >= pages ? 'disabled' : '') + '>下一页 ›</button>' +
      '<button id="eLast" ' + (EV.page >= pages ? 'disabled' : '') + '>末页 »</button>' +
      '<select id="eSize" style="background:var(--panel);color:var(--fg);border:1px solid var(--line2);border-radius:5px;padding:4px 8px">' +
      [50, 100, 200].map(function(n){ return '<option value="' + n + '"' + (n === EV.size ? ' selected' : '') + '>' + n + ' 条/页</option>'; }).join('') + '</select>';
    pg.innerHTML = html;
    function go(p){ EV.page = p; drawEvents(); }
    document.getElementById('eFirst').onclick = function(){ go(1); };
    document.getElementById('ePrev').onclick = function(){ go(Math.max(1, EV.page - 1)); };
    document.getElementById('eNext').onclick = function(){ go(Math.min(pages, EV.page + 1)); };
    document.getElementById('eLast').onclick = function(){ go(pages); };
    document.getElementById('eSize').onchange = function(){ EV.size = parseInt(this.value, 10); EV.page = 1; drawEvents(); };
  }
  function initEvents(){
    if (EV.inited) { evEnsureAndDraw(); return; }
    EV.inited = true;
    if (!EV_IDX) return;
    fillSelect(document.getElementById('eBook'), EV_IDX.books || BOOK_ORDER);
    fillSelect(document.getElementById('eDyn'), (EV_IDX.dyns || []).slice().sort(function(a, b){
      return DYN_ORDER.indexOf(EV_DYN_LABEL[a] || '') - DYN_ORDER.indexOf(EV_DYN_LABEL[b] || '');
    }), function(d){ return EV_DYN_LABEL[d] || d; });
    fillSelect(document.getElementById('eCat'), EV_IDX.cats || []);
    document.getElementById('eq').addEventListener('input', function(){ EV.q = this.value; EV.page = 1; evEnsureAndDraw(); });
    document.getElementById('eBook').addEventListener('change', function(){ EV.book = this.value; EV.page = 1; evEnsureAndDraw(); });
    document.getElementById('eDyn').addEventListener('change', function(){ EV.dyn = this.value; EV.page = 1; evEnsureAndDraw(); });
    document.getElementById('eCat').addEventListener('change', function(){ EV.cat = this.value; EV.page = 1; evEnsureAndDraw(); });
    document.getElementById('ePrec').addEventListener('change', function(){ EV.prec = this.value; EV.page = 1; evEnsureAndDraw(); });
    document.getElementById('eCorrOnly').addEventListener('change', function(){ EV.corrOnly = this.checked; EV.page = 1; evEnsureAndDraw(); });
    document.getElementById('eConflictOnly').addEventListener('change', function(){ EV.conflictOnly = this.checked; EV.page = 1; evEnsureAndDraw(); });
    document.getElementById('eYMin').addEventListener('change', function(){ EV.yMin = this.value; EV.page = 1; evEnsureAndDraw(); });
    document.getElementById('eYMax').addEventListener('change', function(){ EV.yMax = this.value; EV.page = 1; evEnsureAndDraw(); });
    document.getElementById('eSort').addEventListener('change', function(){ EV.sort = this.value; EV.page = 1; evEnsureAndDraw(); });
    document.getElementById('eReset').onclick = function(){
      EV.q = ''; EV.book = ''; EV.dyn = ''; EV.cat = ''; EV.prec = ''; EV.corrOnly = false;
      EV.conflictOnly = false; EV.yMin = ''; EV.yMax = ''; EV.sort = 'year'; EV.page = 1;
      ['eq', 'eBook', 'eDyn', 'eCat', 'ePrec', 'eYMin', 'eYMax', 'eSort'].forEach(function(id){ document.getElementById(id).value = ''; });
      document.getElementById('eSort').value = 'year';
      document.getElementById('eCorrOnly').checked = false;
      document.getElementById('eConflictOnly').checked = false;
      evEnsureAndDraw();
    };
    document.getElementById('eLoadAll').onclick = function(){ EV.book = ''; EV.dyn = ''; document.getElementById('eBook').value = ''; document.getElementById('eDyn').value = ''; EV.page = 1; evEnsureAndDraw(); };
    evEnsureAndDraw();
  }

  // ---------------- 诗句时间尺度（懒加载 data/output/poems.js） ----------------
  var PO = null;             // window.__POEMS__（加载后非空）
  var PO_LOADING = false;
  var PO_WAIT = [];
  var PO_TIER_ORDER = ['实指', '年号纪年', '虚指(强尺度)', '虚指'];
  var PO_STATE = { q:'', tier:'', dyn:'', book:'', siku:false, mixed:false, sort:'id', page:1, size:50, view:[], inited:false };

  function poDecode(t){
    return { id:t[0], tier:t[1], text:t[2], expr:t[3], anchor:t[4], author:t[5], dynasty:t[6],
             poem:t[7], siku:!!t[8], mixed:!!t[9], vnote:t[10],
             srcs:(t[11] || []).map(function(s){ return { book:s[0], vol:s[1], siku:!!s[2] }; }) };
  }
  function poRows(){ return (PO && PO.rows ? PO.rows : []).map(poDecode); }
  function poLoad(cb){
    if (PO) { cb && cb(); return; }
    if (PO_LOADING) { PO_WAIT.push(cb || null); return; }
    PO_LOADING = true;
    var sc = document.createElement('script');
    sc.src = 'data/output/poems.js';
    sc.onload = function(){
      PO = (typeof window.__POEMS__ !== 'undefined') ? window.__POEMS__ : null;
      PO_LOADING = false;
      var waits = PO_WAIT.slice(); PO_WAIT = [];
      waits.concat(cb || []).forEach(function(f){ f && f(); });
    };
    sc.onerror = function(){
      PO_LOADING = false;
      var waits = PO_WAIT.slice(); PO_WAIT = [];
      document.getElementById('poemMeta').textContent = '数据文件 data/output/poems.js 加载失败（请运行 python3 tools/z24_poems.py 生成）。';
      waits.concat(cb || []).forEach(function(f){ f && f(); });
    };
    document.head.appendChild(sc);
  }
  function poFilter(){
    var q = PO_STATE.q.trim().toLowerCase();
    var out = poRows().filter(function(r){
      if (PO_STATE.tier && r.tier !== PO_STATE.tier) return false;
      if (PO_STATE.dyn && r.dynasty !== PO_STATE.dyn) return false;
      if (PO_STATE.siku && !r.siku) return false;
      if (PO_STATE.mixed && !r.mixed) return false;
      if (PO_STATE.book && !r.srcs.some(function(s){ return s.book === PO_STATE.book; })) return false;
      if (q) {
        var hay = (r.text + ' ' + r.expr + ' ' + r.anchor + ' ' + r.author + ' ' + r.dynasty + ' ' +
                   r.poem + ' ' + r.srcs.map(function(s){ return s.book; }).join(' ') + ' ' + r.vnote).toLowerCase();
        if (hay.indexOf(q) < 0) return false;
      }
      return true;
    });
    out.sort(function(a, b){
      if (PO_STATE.sort === 'tier') {
        var ta = PO_TIER_ORDER.indexOf(a.tier), tb = PO_TIER_ORDER.indexOf(b.tier);
        if (ta !== tb) return ta - tb;
      } else if (PO_STATE.sort === 'author') {
        var aa = a.author || '　', ab = b.author || '　';
        if (aa !== ab) return aa < ab ? -1 : 1;
      } else if (PO_STATE.sort === 'dyn') {
        var da = a.dynasty || '　', db = b.dynasty || '　';
        if (da !== db) return da < db ? -1 : 1;
      }
      return a.id < b.id ? -1 : 1;
    });
    return out;
  }
  function renderPoKpis(rows){
    if (CUR_TAB !== 'poems' || !PO) return;
    var c = (PO.meta || {}).counts || {};
    document.getElementById('kpis').innerHTML = kpiCards([
      [PO.total.toLocaleString(), '诗句总条数', '生成于 ' + ((PO.meta || {}).generated || '—')],
      [rows.length.toLocaleString(), '当前筛选', ''],
      [((c.tiers || {})['实指'] || 0).toLocaleString(), '实指', '可指王朝长度/确切年数'],
      [((c.tiers || {})['年号纪年'] || 0).toLocaleString(), '年号纪年', '断代参考'],
      [((c.tiers || {})['虚指(强尺度)'] || 0).toLocaleString(), '虚指·强尺度', '千年/万年等大数'],
      [((c.tiers || {})['虚指'] || 0).toLocaleString(), '虚指', '兴亡/古今语境'],
      [(c.siku_only || 0).toLocaleString(), '仅见四库本', '篡改风险较高'],
      [(c.author_filled || 0).toLocaleString(), '作者已考', '余 ' + (c.author_still_unknown || 0).toLocaleString() + ' 条待考'],
    ]);
  }
  function poSrcTxt(r){
    return r.srcs.map(function(s){
      return '《' + s.book + '》' + (s.vol ? ' ' + s.vol.replace(/^#+\s*/, '') : '') + (s.siku ? ' <span class="muted">(四库)</span>' : '');
    }).join('<br>');
  }
  function drawPoems(){
    if (!PO) return;
    var rows = poFilter();
    PO_STATE.view = rows;
    renderPoKpis(rows);
    var pages = Math.max(1, Math.ceil(rows.length / PO_STATE.size));
    if (PO_STATE.page > pages) PO_STATE.page = pages;
    var start = (PO_STATE.page - 1) * PO_STATE.size, end = Math.min(start + PO_STATE.size, rows.length);
    var parts = [];
    for (var i = start; i < end; i++) {
      var r = rows[i];
      var ver = [];
      if (r.siku) ver.push('<span class="ev-conf">仅四库本</span>');
      if (r.mixed) ver.push('<span class="ev-corr">版本对照</span>');
      if (r.vnote) ver.push('<span class="muted">' + esc(r.vnote) + '</span>');
      parts.push('<tr>' +
        '<td class="num">' + esc(r.id) + '</td>' +
        '<td>' + esc(r.tier) + '</td>' +
        '<td class="ev-text"><span class="t" title="' + esc(r.text) + '">' + highlight(r.text, PO_STATE.q.trim()) + '</span></td>' +
        '<td class="num">' + esc(r.expr) + '</td>' +
        '<td>' + esc(r.anchor) + '</td>' +
        '<td>' + esc(r.author || '—') + '</td>' +
        '<td>' + esc(r.dynasty || '—') + '</td>' +
        '<td>' + esc(r.poem || '—') + '</td>' +
        '<td>' + poSrcTxt(r) + '</td>' +
        '<td>' + (ver.length ? ver.join(' ') : '<span class="muted">—</span>') + '</td>' +
      '</tr>');
    }
    document.getElementById('poemBody').innerHTML = parts.join('') || '<tr><td colspan="10" class="ev-loading">无符合条件的记录。</td></tr>';
    document.getElementById('pCount').textContent = '共 ' + rows.length.toLocaleString() + ' 条 / 全部 ' + PO.total.toLocaleString() + ' 条';
    var pg = document.getElementById('pPager');
    var html = '<button id="pmFirst" ' + (PO_STATE.page <= 1 ? 'disabled' : '') + '>« 首页</button>' +
      '<button id="pmPrev" ' + (PO_STATE.page <= 1 ? 'disabled' : '') + '>‹ 上一页</button>' +
      '<span class="info">第 ' + PO_STATE.page + ' / ' + pages + ' 页 · 每页 ' + PO_STATE.size + ' 条</span>' +
      '<button id="pmNext" ' + (PO_STATE.page >= pages ? 'disabled' : '') + '>下一页 ›</button>' +
      '<button id="pmLast" ' + (PO_STATE.page >= pages ? 'disabled' : '') + '>末页 »</button>' +
      '<select id="pmSize" style="background:var(--panel);color:var(--fg);border:1px solid var(--line2);border-radius:5px;padding:4px 8px">' +
      [50, 100, 200].map(function(n){ return '<option value="' + n + '"' + (n === PO_STATE.size ? ' selected' : '') + '>' + n + ' 条/页</option>'; }).join('') + '</select>';
    pg.innerHTML = html;
    function go(p){ PO_STATE.page = p; drawPoems(); }
    document.getElementById('pmFirst').onclick = function(){ go(1); };
    document.getElementById('pmPrev').onclick = function(){ go(Math.max(1, PO_STATE.page - 1)); };
    document.getElementById('pmNext').onclick = function(){ go(Math.min(pages, PO_STATE.page + 1)); };
    document.getElementById('pmLast').onclick = function(){ go(pages); };
    document.getElementById('pmSize').onchange = function(){ PO_STATE.size = parseInt(this.value, 10); PO_STATE.page = 1; drawPoems(); };
  }
  function poEnsureAndDraw(){
    var countEl = document.getElementById('pCount');
    if (PO) { drawPoems(); return; }
    countEl.textContent = '数据加载中…';
    poLoad(function(){ if (PO) drawPoems(); });
  }
  function initPoems(){
    if (PO_STATE.inited) { poEnsureAndDraw(); return; }
    PO_STATE.inited = true;
    poLoad(function(){
      if (!PO) return;
      var meta = PO.meta || {};
      var tierDesc = meta.tiers || {};
      var sub = document.getElementById('poemSub');
      if (meta.title) sub.textContent = '（' + meta.title + (meta.generated ? ' · 生成于 ' + meta.generated : '') + '）';
      var m = [];
      m.push('<b>层级</b>：' + PO_TIER_ORDER.map(function(t){ return '<b>' + esc(t) + '</b>（' + esc(tierDesc[t] || '') + '）'; }).join('；') + '。');
      if (meta.methodology && meta.methodology.length) {
        m.push('<b>方法</b>：' + meta.methodology.map(esc).join('；') + '。');
      }
      if (meta.version_note) m.push('<b>版本</b>：' + esc(meta.version_note) + '。');
      if (meta.corpus && meta.corpus.lib) m.push('<b>语料</b>：' + esc(meta.corpus.lib) + '。');
      document.getElementById('poemMeta').innerHTML = m.join('<br>');
      fillSelect(document.getElementById('pTier'), PO_TIER_ORDER, function(t){ return t + '（' + (((PO.meta || {}).counts || {}).tiers || {})[t] + '）'; });
      fillSelect(document.getElementById('pDyn'), PO.dyns || []);
      fillSelect(document.getElementById('pBook'), PO.books || []);
    });
    document.getElementById('pq').addEventListener('input', function(){ PO_STATE.q = this.value; PO_STATE.page = 1; poEnsureAndDraw(); });
    document.getElementById('pTier').addEventListener('change', function(){ PO_STATE.tier = this.value; PO_STATE.page = 1; poEnsureAndDraw(); });
    document.getElementById('pDyn').addEventListener('change', function(){ PO_STATE.dyn = this.value; PO_STATE.page = 1; poEnsureAndDraw(); });
    document.getElementById('pBook').addEventListener('change', function(){ PO_STATE.book = this.value; PO_STATE.page = 1; poEnsureAndDraw(); });
    document.getElementById('pSiku').addEventListener('change', function(){ PO_STATE.siku = this.checked; PO_STATE.page = 1; poEnsureAndDraw(); });
    document.getElementById('pMixed').addEventListener('change', function(){ PO_STATE.mixed = this.checked; PO_STATE.page = 1; poEnsureAndDraw(); });
    document.getElementById('pSort').addEventListener('change', function(){ PO_STATE.sort = this.value; PO_STATE.page = 1; poEnsureAndDraw(); });
    document.getElementById('pReset').onclick = function(){
      PO_STATE.q = ''; PO_STATE.tier = ''; PO_STATE.dyn = ''; PO_STATE.book = '';
      PO_STATE.siku = false; PO_STATE.mixed = false; PO_STATE.sort = 'id'; PO_STATE.page = 1;
      ['pq', 'pTier', 'pDyn', 'pBook', 'pSort'].forEach(function(id){ document.getElementById(id).value = ''; });
      document.getElementById('pSort').value = 'id';
      document.getElementById('pSiku').checked = false;
      document.getElementById('pMixed').checked = false;
      poEnsureAndDraw();
    };
    poEnsureAndDraw();
  }

  // 右上角：日夜切换 + 三挡字号
  (function initTopctl(){
    var btn = document.getElementById('themeBtn');
    var fsBtns = Array.prototype.slice.call(document.querySelectorAll('.fsbtn'));
    function sync(){
      var light = document.documentElement.dataset.theme === 'light';
      btn.textContent = light ? '☀️ 日' : '🌙 夜';
      var cur = document.documentElement.dataset.fontSize || 'm';
      fsBtns.forEach(function(b){ b.classList.toggle('on', b.getAttribute('data-fs') === cur); });
    }
    btn.onclick = function(){
      var next = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light';
      if (next === 'dark') delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = 'light';
      try { localStorage.setItem('hanlab-theme', next); } catch (e) {}
      sync();
    };
    fsBtns.forEach(function(b){
      b.onclick = function(){
        var fs = b.getAttribute('data-fs');
        if (fs === 'm') delete document.documentElement.dataset.fontSize; else document.documentElement.dataset.fontSize = fs;
        try { localStorage.setItem('hanlab-font', fs); } catch (e) {}
        sync();
      };
    });
    sync();
  })();

  // tabs
  document.querySelectorAll('#tabs button').forEach(function(b){
    b.onclick = function(){
      document.querySelectorAll('#tabs button').forEach(function(x){ x.classList.remove('on'); });
      b.classList.add('on');
      ['table','stats','events','poems','collation','about'].forEach(function(t){ document.getElementById('tab-'+t).hidden = (t!==b.getAttribute('data-tab')); });
      CUR_TAB = b.getAttribute('data-tab');
      if(CUR_TAB === 'about'){ showKpis(false); }
      else if(CUR_TAB === 'collation'){ showKpis(true); drawColl(); }
      else if(CUR_TAB === 'events'){ showKpis(true); initEvents(); }
      else if(CUR_TAB === 'poems'){ showKpis(true); initPoems(); }
      else { showKpis(true); renderKpis(view); if(CUR_TAB === 'stats') renderStats(); }
    };
  });

  (function initStType(){
    var el = document.getElementById('stType');
    if (!el) return;
    fillSelect(el, ['全部'].concat(TYPE_ORDER.filter(function(t){ return DATA.some(function(r){ return r.obs_type === t; }); })));
    el.addEventListener('change', function(){ ST_TYPE = this.value; renderDynChart(); renderTimeChart(); });
  })();

  // 初始化
  applyFilter();
  renderStats();
  var hashTab = (location.hash || '').replace('#', '');
  if (/^R\d+$/.test(hashTab)) {
    var idx = -1;
    for (var i = 0; i < view.length; i++) if (view[i].id === hashTab) { idx = i; break; }
    if (idx >= 0) { state.page = Math.floor(idx / state.size) + 1; state.open = hashTab; renderTable(); }
  }
  if (hashTab === 'stats' || hashTab === 'about' || hashTab === 'collation' || hashTab === 'events' || hashTab === 'poems') {
    var tb = document.querySelector('#tabs button[data-tab="' + hashTab + '"]');
    if (tb) tb.click();
  }
})();
