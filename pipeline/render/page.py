"""HTML 渲染：把抓取+计算的结果拼成单页。纯 CSS，无 JS 依赖（PE 面板用 radio 切换）。"""
import datetime
import html

import config

CSS = """
:root{color-scheme:light;--page:#f3f6f9;--surface:#fff;--ink:#172b3a;--ink2:#526778;--muted:#788a98;--border:#e1e8ee;--grid:#f1f5f7;--accent:#167b70;--accent-soft:#e8f5f2;--pos:#16845c;--neg:#c64d52;--shadow:0 8px 28px rgba(29,55,72,.055)}
@media(prefers-color-scheme:dark){:root{color-scheme:dark;--page:#101820;--surface:#18232d;--ink:#e8f0f4;--ink2:#c1d0d9;--muted:#90a2ae;--border:#2b3a45;--grid:#202e38;--accent:#70c8b6;--accent-soft:#203c3a;--pos:#67d2a1;--neg:#f08d91;--shadow:0 8px 28px rgba(0,0,0,.16)}}
*{box-sizing:border-box}
body{margin:0;background:radial-gradient(ellipse at 50% -18%,rgba(40,130,120,.09),transparent 46%),var(--page);color:var(--ink);font:14px/1.65 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}
.wrap{max-width:1240px;margin:auto;padding:42px 30px 72px;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:18px;align-items:start}
h1,.sub,footer{grid-column:1/-1}
h1{font-size:31px;line-height:1.25;margin:0;letter-spacing:-.8px}
h1:before{content:"US EQUITY · MARKET BRIEFING";display:block;margin-bottom:10px;color:var(--accent);font-size:10px;font-weight:750;letter-spacing:1.55px}
h2{font-size:18px;line-height:1.35;margin:0}
h2:before{content:"";display:inline-block;width:7px;height:7px;margin:0 9px 2px 0;border-radius:3px;background:var(--accent);box-shadow:0 0 0 4px var(--accent-soft)}
h3{font-size:16px;margin:0 0 10px}
h4{font-size:12px;margin:22px 0 8px;color:var(--ink2);font-weight:650;letter-spacing:.2px}
.sub{font-size:12px;color:var(--muted);margin:0 0 4px;padding-bottom:18px;border-bottom:1px solid var(--border)}
.card{position:relative;min-width:0;background:var(--surface);border:1px solid var(--border);border-radius:18px;padding:22px 24px;box-shadow:var(--shadow);margin:0;transition:box-shadow .2s ease,border-color .2s ease}
.card:hover{border-color:color-mix(in srgb,var(--accent) 23%,var(--border));box-shadow:0 12px 32px rgba(29,55,72,.085)}
.wrap>section.card:nth-of-type(1),.wrap>section.card:nth-of-type(6){grid-column:1/-1}
.wrap>section.card:nth-of-type(1){border-top:3px solid var(--accent);padding-top:21px}
.section-head{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:14px}
.section-head>span{font-size:10px;color:var(--muted);background:var(--grid);padding:4px 9px;border-radius:20px}
.section-head>.updated{font-size:12px;color:var(--accent);background:var(--accent-soft);padding:6px 10px;border-radius:10px;font-weight:700;line-height:1.5;white-space:normal;max-width:100%}
.breadth-date{display:block;margin:2px 0 0;font-size:9px;white-space:normal;line-height:1.25;color:var(--muted)}
table{width:100%;border-collapse:separate;border-spacing:0;font-size:12px}
th,td{padding:9px 10px;text-align:left;border-bottom:1px solid var(--border);vertical-align:middle}
th{font-size:10px;color:var(--muted);font-weight:650;white-space:nowrap;background:var(--grid)}
thead th:first-child{border-radius:8px 0 0 8px}thead th:last-child{border-radius:0 8px 8px 0}
tbody tr:last-child td{border-bottom:none}
tbody tr{transition:background .15s ease}tbody tr:hover{background:var(--grid)}
td small{display:inline-block;margin-left:3px}
.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;font-feature-settings:"tnum"}
.pos{color:var(--pos);font-weight:650}.neg{color:var(--neg);font-weight:650}
.muted{color:var(--muted)}
.small{font-size:10px}
.table-scroll{overflow-x:auto;border-radius:9px;scrollbar-width:thin;scrollbar-color:var(--border) transparent}
.quote-panels{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 18px}
.quote-panel{min-width:0}
.quote-panel h4{margin-top:12px}
.quote-panel.sector-panel{grid-column:1/-1}
.sector-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 18px}
.sector-table{font-size:11px}
.sector-table th,.sector-table td{padding:7px 7px}
a{color:var(--accent);text-underline-offset:3px;text-decoration-thickness:1px}
a:hover{color:var(--ink)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(128px,1fr));gap:10px;margin:14px 0}
.cell{min-width:0;padding:13px 14px;border:1px solid var(--border);border-radius:12px;background:linear-gradient(145deg,var(--surface),var(--grid))}
.cell span{display:block;font-size:10px;color:var(--muted);margin-bottom:5px}
.cell strong{font-size:20px;line-height:1.2;font-variant-numeric:tabular-nums;letter-spacing:-.3px}
.cell small{margin-left:4px}
.verdict{background:var(--accent-soft);border-left:3px solid var(--accent);padding:13px 16px;border-radius:8px;font-size:13px;margin:0 0 16px;line-height:1.75}
.tag{display:inline-block;font-size:10px;padding:3px 9px;border-radius:20px;background:var(--accent-soft);color:var(--accent);font-weight:650}
details{margin-top:12px;border-top:1px solid var(--border);padding-top:8px}
summary{cursor:pointer;font-size:11px;color:var(--accent);padding:5px 0;font-weight:600}
details p,details li{font-size:11px;color:var(--muted);line-height:1.7}
.pe-tabs{display:flex;gap:7px;flex-wrap:wrap;margin:0 0 14px}
.pe-tabs input{position:absolute;opacity:0;pointer-events:none}
.pe-tabs label{padding:6px 13px;border:1px solid var(--border);border-radius:20px;font-size:11px;cursor:pointer;color:var(--muted);transition:all .15s ease}
.pe-tabs label:hover{border-color:var(--accent);color:var(--accent)}
.pe-panes{position:relative}
.pe-pane{display:none}
.pe-pane .grid{margin:0 0 10px}
.bar{position:relative;height:9px;border-radius:20px;background:linear-gradient(90deg,#178866 0%,#75b779 30%,#d7b64d 57%,#df8750 78%,#c54d52 100%);margin:14px 0 5px;box-shadow:inset 0 1px 2px rgba(0,0,0,.12)}
.bar i{position:absolute;top:-5px;width:3px;height:19px;background:var(--ink);border:1px solid var(--surface);border-radius:3px;transform:translateX(-50%);box-shadow:0 0 0 2px rgba(23,43,58,.12)}
.scale{display:flex;justify-content:space-between;font-size:9px;color:var(--muted)}
.valuation-group{grid-column:1/-1;min-width:0}
.valuation-heading{margin:4px 0 4px;font-size:20px}
.valuation-intro{margin:0 0 12px;color:var(--ink2);font-size:12px}
.valuation-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;align-items:stretch}
.valuation-grid .card{padding:18px 20px}
.valuation-grid h3{font-size:16px;margin:0 0 5px;line-height:1.4}
.indicator-kind{font-size:12px;color:var(--ink2);margin:0 0 5px}
.indicator-number{font-size:25px;line-height:1.2;font-weight:750;letter-spacing:-.4px;font-variant-numeric:tabular-nums;margin:4px 0 8px}
.indicator-meta{font-size:12px;line-height:1.65;color:var(--ink2);margin:0}
.indicator-meta strong{color:var(--ink)}
.indicator-state{display:inline-block;font-size:12px;font-weight:700;line-height:1.45;padding:3px 8px;border-radius:7px;background:var(--accent-soft);color:var(--accent);margin-top:8px}
.indicator-state.warn{background:#fff2dc;color:#865100}
@media(prefers-color-scheme:dark){.indicator-state.warn{background:#513c21;color:#ffd189}}
.valuation-grid details{margin-top:9px}
.valuation-grid details p{font-size:12px;color:var(--ink2)}
.ps-candidate{margin-top:12px;padding:12px 14px;border:1px solid var(--border);border-radius:12px;background:var(--grid)}
.ps-candidate .indicator-number{margin:3px 0 5px}
.ps-reference{margin-top:12px;padding-top:10px;border-top:1px solid var(--border)}
.ps-reference-row{font-size:12px;line-height:1.6;color:var(--ink2);margin:7px 0}
.ps-reference-row strong{color:var(--ink)}
.valuation-diagnostic{margin-top:14px}
.valuation-diagnostic .small{font-size:12px;color:var(--ink2)}
footer{margin-top:4px;padding-top:16px;border-top:1px solid var(--border);font-size:10px;color:var(--muted);line-height:1.8}
@media(max-width:920px){.quote-panels{grid-template-columns:minmax(0,1fr)}}
@media(max-width:760px){.wrap{grid-template-columns:minmax(0,1fr);gap:14px;padding:30px 20px 52px}.wrap>section.card:nth-of-type(1),.wrap>section.card:nth-of-type(6){grid-column:auto}.valuation-group{grid-column:auto}.valuation-grid{grid-template-columns:minmax(0,1fr)}h1{font-size:27px}}
@media(max-width:520px){.wrap{padding:24px 14px 42px;gap:12px}h1{font-size:24px}.sub{font-size:11px;padding-bottom:14px}.card{padding:17px 16px;border-radius:15px}.wrap>section.card:nth-of-type(1){padding-top:16px}.section-head{align-items:flex-start}.section-head>span{max-width:100%;line-height:1.5}th,td{padding:8px 7px;font-size:11px}.small{font-size:9px}.grid{grid-template-columns:repeat(auto-fit,minmax(108px,1fr));gap:8px}.cell{padding:11px 12px}.cell strong{font-size:18px}.sector-grid{grid-template-columns:minmax(0,1fr)}}
"""


def esc(s):
    return html.escape(str(s if s is not None else ''))


def fetch_badge(meta, name, detail=''):
    info = ((meta or {}).get('fetches') or {}).get(name) or {}
    stamp = info.get('updated_at')
    label = (f"{'缓存 · 上次抓取' if info.get('stale') else '抓取时间'}：{stamp}（北京时间）"
             if stamp else '抓取时间未知')
    detail_html = f'<br>{esc(detail)}' if detail else ''
    return f"<span class='updated'>{esc(label)}{detail_html}</span>"


def source_time_cn(stamp):
    """有时区的 ISO 时间或 Unix 毫秒转成北京时间；无时区时不猜测。"""
    if stamp is None or stamp == '':
        return '时间未知'
    try:
        tz = datetime.timezone(datetime.timedelta(hours=8))
        if isinstance(stamp, (int, float)):
            seconds = stamp / 1000 if abs(stamp) >= 100_000_000_000 else stamp
            dt = datetime.datetime.fromtimestamp(seconds, tz)
        else:
            dt = datetime.datetime.fromisoformat(str(stamp).replace('Z', '+00:00'))
            if dt.tzinfo is None:
                return f'{stamp}（来源时区未知）'
            dt = dt.astimezone(tz)
        return dt.strftime('%Y-%m-%d %H:%M:%S') + '（北京时间）'
    except (ValueError, TypeError, OSError, OverflowError):
        return f'{stamp}（来源格式未识别）'


def pct_class(v):
    if v is None:
        return ''
    return 'neg' if v < 0 else ('pos' if v > 0 else '')


def fmt_pct(v, digits=2, sign=True):
    if v is None:
        return '—'
    return f'{v:+.{digits}f}%' if sign else f'{v:.{digits}f}%'


def quote_time_cell(q):
    """保留对应市场的交易日期，收盘时间统一换算为北京时间。"""
    from fetchers.quotes import classify_quote_time
    stamp = q.get('time') or q.get('date') or '时间未知'
    phase = q.get('phase') or classify_quote_time(stamp)
    market_label = '欧洲' if q.get('symbol') == 'STOXX' else '美股'
    source = esc(q.get('source') or '来源未知')
    try:
        from zoneinfo import ZoneInfo
        dt = datetime.datetime.fromisoformat(str(stamp).replace('Z', '+00:00'))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo('America/New_York'))
        bjt = dt.astimezone(ZoneInfo('Asia/Shanghai'))
        time_text = bjt.strftime('%Y-%m-%d %H:%M')
        session_day = q.get('date') or dt.astimezone(ZoneInfo('America/New_York')).date().isoformat()
        if phase == '收盘':
            return (f"{esc(phase)}<br>交易日 {esc(session_day)}（{market_label}）"
                    f"<br>{esc(time_text)} 北京时间<br>来源：{source}")
        return f"{esc(phase)}<br>{esc(time_text)} 北京时间<br>来源：{source}"
    except (ValueError, TypeError, OverflowError):
        return f"{esc(phase)}<br>北京时间未知<br>来源：{source}"


# ---------- 各面板 ----------
def render_header(meta):
    return (f"<h1>美股专题 · 技术分析</h1>"
            f"<p class='sub'>乖离率 · 市场宽度 · 情绪 · 波动率 · 估值 · 信用 ｜ 生成 {esc(meta['generated_at'])}</p>")


def render_quotes(q, meta=None):
    if not q:
        return ''
    index_rows = ''.join(
        f"<tr><td>{esc(x['label'])}<small class='muted'> {esc(x['symbol'])}</small></td>"
        f"<td class='num'>{x['close']:,.2f}</td>"
        f"<td class='num {pct_class(x['pct'])}'>{fmt_pct(x['pct'])}</td>"
        f"<td class='small muted'>{quote_time_cell(x)}</td></tr>"
        for x in q['indices'])
    macro_rows = ''.join(
        f"<tr><td>{esc(x['label'])}</td><td class='num'>{x['close']:,.2f}</td>"
        f"<td class='num {pct_class(x['pct'])}'>{fmt_pct(x['pct'])}</td>"
        f"<td class='small muted'>{quote_time_cell(x)}</td></tr>"
        for x in q['macro'])
    ranked_sectors = list(enumerate(q['sectors'], 1))
    sector_columns = (ranked_sectors[::2], ranked_sectors[1::2])
    sector_tables = ''.join(
        "<div class='table-scroll'><table class='sector-table'><thead><tr>"
        "<th class='num'>#</th><th>板块</th><th class='num'>单日涨跌</th>"
        "<th>交易日（对应市场）/ 时间（北京时间）</th></tr></thead><tbody>" +
        ''.join(
            f"<tr><td class='num small muted'>{rank:02d}</td><td>{esc(x['label'])}</td>"
            f"<td class='num {pct_class(x['pct'])}'>{fmt_pct(x['pct'])}</td>"
            f"<td class='small muted'>{quote_time_cell(x)}</td></tr>"
            for rank, x in column) + "</tbody></table></div>"
        for column in sector_columns)
    snapshot = q.get('asof') or max(
        (x.get('date', '') for group in ('indices', 'macro', 'sectors') for x in q.get(group, [])),
        default='日期未知')
    status_notes = ''.join(
        f"<p class='small muted'><strong>来源/覆盖说明：</strong>{esc(x['status_note'])}</p>"
        for x in q.get('indices', []) if x.get('status_note'))
    return (f"<section class='card'><div class='section-head'><h2>行情</h2>"
            f"{fetch_badge(meta, 'daily_quotes', f'最近美股交易日 {snapshot}')}</div>"
            f"<div class='quote-panels'>"
            f"<div class='quote-panel'><h4>指数</h4><div class='table-scroll'><table><thead><tr><th>指数</th><th class='num'>收盘价</th><th class='num'>单日涨跌</th><th>交易日（对应市场）/ 时间（北京时间）</th></tr></thead><tbody>{index_rows}</tbody></table></div></div>"
            f"<div class='quote-panel'><h4>宏观资产</h4><div class='table-scroll'><table><thead><tr><th>标的</th><th class='num'>收盘价</th><th class='num'>单日涨跌</th><th>交易日（对应市场）/ 时间（北京时间）</th></tr></thead><tbody>{macro_rows}</tbody></table></div></div>"
            f"<div class='quote-panel sector-panel'><h4>板块（按单日涨跌排序）</h4>"
            f"<div class='sector-grid'>{sector_tables}</div></div></div>"
            f"<p class='small muted'>纳斯达克、道琼斯、ETF 与板块优先使用 AkShare 日线；若最新日线早于最近已结束美股交易日上限，则回退 Yahoo Finance 日线。标普500与罗素2000使用 Yahoo Finance 真实指数日线（非 ETF 代理）；STOXX Europe 600 的 Yahoo 日线若滞后，则回退到 Investing.com 有日期的历史行。行内交易日保留对应市场日期，收盘时刻统一换算为北京时间；美股标的显示各自最近可用的完整收盘，STOXX 按欧洲交易日显示。盘中和盘后实时价不参与行情展示、单日涨跌或日线统计；数据源没有更新时保留原始数据日，不伪造为最新交易日。</p>"
            f"{status_notes}"
            f"<p class='small muted'>行情源：AkShare 美股日线（日期滞后时用 Yahoo Finance 兜底） · Yahoo Finance 真实指数日线 · <a href='https://www.investing.com/indices/stoxx-600-historical-data' target='_blank' rel='noopener noreferrer'>Investing.com STOXX 历史日线 ↗</a></p></section>")


def render_deviation(dev_rows, meta=None):
    if not dev_rows:
        return ''
    meta = meta or {}
    updated_at = meta.get('deviation_updated_at') or '更新时间未知'
    asof = max((str(x.get('asof') or '')[:10] for x in dev_rows), default='') or '日期未知'
    body = ''
    for x in dev_rows:
        body += (f"<tr><td><b>{esc(x['name'])}</b><small class='muted'> {x['close']:,.2f}</small></td>"
                 f"<td class='num'><strong>{fmt_pct(x['dev60'])}</strong><small class='muted'> {x['p60']} 分位</small></td>"
                 f"<td class='num'><strong>{fmt_pct(x['dev200'])}</strong><small class='muted'> {x['p200']} 分位</small></td>"
                 f"<td class='small muted'>{esc(x['start'][:4])}年起<br>截至 {esc(x['asof'])}</td></tr>")
    return (f"<section class='card'><div class='section-head'><h2>价格位置与乖离率</h2>"
            f"<span class='updated'>计算更新：{esc(updated_at)}（北京时间）<br>数据截至：{esc(asof)}（美东收盘）</span></div>"
            f"<div class='table-scroll'><table><thead><tr><th>标的</th><th class='num'>60日乖离 / 分位</th>"
            f"<th class='num'>200日乖离 / 分位</th><th>历史范围</th></tr></thead><tbody>{body}</tbody></table></div>"
            f"<details><summary>计算口径</summary><p>乖离率＝(价格/均线−1)×100%；分位＝历史中低于当前值的比例，"
            f"不是上涨概率。各标的用各自可用历史，均线用更早数据预热。</p></details></section>")


def render_breadth(b, meta=None):
    if not b:
        return ''
    body = ''
    for market, d in b.items():
        cells = ''
        dates = d.get('dates') or []
        for i, (v, code, lim) in enumerate(zip(d['values'], d['codes'], config.BREADTH_PANIC_LIMITS)):
            label = f'{v:.2f}%' if isinstance(v, (int, float)) else '待核实'
            date = dates[i] if i < len(dates) else d.get('date')
            date_label = f'数据日 {esc(date)}' if date else '日期未知'
            hit = ' style="background:var(--grid);font-weight:650"' if isinstance(v, (int, float)) and v < lim else ''
            cells += (f"<td class='num'{hit}><a href='https://eoddata.com/stockquote/INDEX/{esc(code)}.htm' "
                      f"target='_blank' rel='noopener noreferrer'>{label}<small class='breadth-date'>{date_label}</small></a></td>")
        from fetchers.breadth import panic_status
        body += (f"<tr><td>{esc(market)}</td>{cells}"
                 f"<td><strong>{panic_status(d['values'])}</strong></td></tr>")
    return (f"<section class='card'><div class='section-head'><h2>市场宽度</h2>"
            f"{fetch_badge(meta, 'breadth', '均线上方成分股占比')}</div>"
            f"<div class='table-scroll'><table><thead><tr><th>市场</th><th class='num'>20日</th>"
            f"<th class='num'>50日</th><th class='num'>200日</th><th>联合条件</th></tr></thead><tbody>{body}</tbody></table></div>"
            f"<p class='small muted'><strong>判定规则：</strong>20日占比 &lt; 25%、50日 &lt; 15%、200日 &lt; 45% 三项须同时满足才标为“恐慌之极”（阈值为严格小于）；部分满足显示“x/3 项达标”，0 项满足显示“无信号”，有效数据不足三项显示“待核实”。浅灰底表示该项低于对应阈值。</p>"
            f"<p class='small muted'>点击数值查看 EODData 原始页。日终数据，美国冬令时约北京 06:00–08:00 更新。</p></section>")


def render_sentiment(cnn, meta=None):
    if not cnn:
        return ''
    from fetchers.sentiment import component_close_status, rating_cn
    rows = []
    for c in cnn.get('components', []):
        stamp = c.get('timestamp')
        complete, reason = component_close_status(stamp)
        source_time = esc(source_time_cn(stamp))
        if complete:
            score = f"{c['score']:.1f}"
            status = esc(rating_cn(c.get('rating', '')))
        else:
            score = '暂无'
            status = f'待核实：{esc(reason)}'
        rows.append(
            f"<tr><td>{esc(c['label'])}</td><td class='num'>{score}</td>"
            f"<td class='muted'>{status}</td>"
            f"<td class='small muted'>{source_time}</td></tr>")
    comps = ''.join(rows)
    return (f"<section class='card'><div class='section-head'><h2>CNN 恐惧贪婪</h2>"
            f"{fetch_badge(meta, 'cnn', '总指数数据时间：' + source_time_cn(cnn.get('timestamp')))}</div>"
            f"<div class='grid'><div class='cell'><span>当前</span><strong>{cnn['score']:.1f}</strong>"
            f"<small class='muted'> {esc(rating_cn(cnn['rating']))}</small></div>"
            f"<div class='cell'><span>前收</span><strong>{cnn.get('previous_close') or '—'}</strong></div>"
            f"<div class='cell'><span>一周前</span><strong>{round(cnn.get('previous_1_week') or 0, 1)}</strong></div>"
            f"<div class='cell'><span>一月前</span><strong>{round(cnn.get('previous_1_month') or 0, 1)}</strong></div></div>"
            f"<div class='table-scroll'><table><thead><tr><th>分项</th><th class='num'>评分</th><th>状态</th><th>来源时间（北京时间）</th></tr></thead>"
            f"<tbody>{comps}</tbody></table></div>"
            f"<p class='small muted'>分项仅在其来源时间达到对应美东交易日实际收盘后显示评分；常规收盘为16:00，提前收盘日按当日收盘时间。休市日、时间/时区缺失或交易日程无法确认均显示“暂无/待核实”。总指数仍展示CNN原始来源时间，不据此推定交易日。</p>"
            f"<p class='small muted'><a href='https://www.cnn.com/markets/fear-and-greed' target='_blank' rel='noopener noreferrer'>CNN 原图 ↗</a></p></section>")


def render_volatility(v, meta=None, latest_close_date=None):
    if not v:
        return ''
    from compute.indicators import term_structure
    rows = ''
    for key in ('VIX', 'VIX3M', 'VXN'):
        d = v.get(key)
        if not d:
            continue
        close = d['close']
        prev = d.get('prev')
        chg_txt = fmt_pct((close / prev - 1) * 100 if prev else None)
        source = esc(d.get('source') or 'CBOE 官方历史 CSV')
        pct, count = d.get('percentile'), d.get('sample_count')
        percentile = (f"{pct:.1f}%<small class='muted'> {count:,}日</small>"
                      if d.get('percentile_status') == 'ok' and pct is not None and count
                      else '暂无/待核实')
        rows += (f"<tr><td>{key}</td><td class='num'>{close:.2f}</td>"
                 f"<td class='num'>{chg_txt}</td><td class='small muted'>{esc(d['date'])}</td>"
                 f"<td class='num'>{percentile}</td><td class='small muted'>{source}</td></tr>")
    vix = (v.get('VIX') or {}).get('close')
    v3m = (v.get('VIX3M') or {}).get('close')
    vix_day = (v.get('VIX') or {}).get('date')
    v3m_day = (v.get('VIX3M') or {}).get('date')
    ts = term_structure(vix, v3m) if vix_day and vix_day == v3m_day else None
    ts_note = ''
    if ts:
        vix_date = (v.get('VIX') or {}).get('date') or '未知'
        v3m_date = (v.get('VIX3M') or {}).get('date') or '未知'
        date_note = f'VIX {vix_date} / VIX3M {v3m_date}'
        if vix_date != v3m_date:
            date_note += '（日期不同）'
        ts_note = (f"<div class='cell'><span>期限比 VIX/VIX3M</span><strong>{ts}</strong>"
                   f"<small class='muted'> {'正挂' if ts < 1 else '倒挂'}</small>"
                   f"<span>{esc(date_note)}</span></div>")
    status_note = v.get('status_note') or ''
    vix_date = (v.get('VIX') or {}).get('date') or ''
    if (not status_note and latest_close_date and vix_date
            and str(vix_date) < str(latest_close_date)):
        status_note = (f"CBOE 官方 VIX 历史 CSV 最新完整收盘为 {vix_date}，早于最近完整美股收盘日 "
                       f"{latest_close_date}；保留该官方收盘，不以非项目指定来源的同日读数替代。")
    status_html = (f"<p class='small muted'><strong>来源/覆盖说明：</strong>{esc(status_note)}</p>"
                   if status_note else '')
    return (f"<section class='card'><div class='section-head'><h2>波动率</h2>"
            f"{fetch_badge(meta, 'volatility', '来源与数据日见表')}</div>"
            f"<div class='grid'>{ts_note}</div>"
            f"<div class='table-scroll'><table><thead><tr><th>指标</th><th class='num'>收盘</th>"
            f"<th class='num'>涨跌</th><th>数据日</th><th>全历史收盘分位</th><th>来源</th></tr></thead><tbody>{rows}</tbody></table></div>"
            f"<p class='small muted'>涨跌幅按相邻完整日收盘计算；分位为CSV中严格低于当前收盘的记录数除以全部有效收盘记录数（含当前值），不是未来概率。周末及休市日沿用最近一条官方完整收盘 CSV。</p>"
            f"{status_html}"
            f"<p class='small muted'><a href='https://www.cboe.com/en/tradable-products/vix/vix-historical-data/' target='_blank' rel='noopener noreferrer'>CBOE 历史收盘数据 ↗</a></p></section>")


def render_wind_pe(d, meta=None, latest_close_date=None):
    """普通PE和WSJ口径独立；不将缓存抓取时间冒充数据日。"""
    if not d or d.get('pe') is None:
        d = {'pe': 21.7241, 'date': '2026-12-11', 'percentile': None,
             'static_fallback': True, 'retrieved_at': '2026-12-13 08:09:23',
             'status_reason': '2026-12-14本轮及定向抓取均未取得有效数据；沿用此前已核验值。'}
    info = ((meta or {}).get('fetches') or {}).get('valuation') or {}
    stale = bool(d.get('static_fallback') or d.get('stale') or info.get('stale'))
    data_date = str(d.get('date') or '')
    date_lagging = bool(latest_close_date and data_date and data_date < str(latest_close_date))
    stamp = esc(d.get('retrieved_at') or info.get('updated_at') or '未知')
    state = ('沿用最近成功值 · 陈旧' if d.get('static_fallback') else
             '缓存陈旧 · 上次抓取' if stale else
             '本轮读取成功 · 来源数据日滞后' if date_lagging else
             ('本轮已抓取' if info.get('updated_at') else '抓取时间未知'))
    cls = ' warn' if stale or date_lagging or not info.get('updated_at') else ''
    pct = d.get('percentile')
    pct_text = f'{pct:.2f}%' if isinstance(pct, (int, float)) else '—'
    status_note = (esc(d.get('status_reason')) if d.get('static_fallback') else
                   ('本轮来源未返回有效读数。' if stale else
                    f"本轮来源读取成功；数据日 {data_date} 早于最近完整美股收盘日 {latest_close_date}，按来源日期展示。"
                    if date_lagging else '数据日取自来源记录；抓取时间单独标注。'))
    return (f"<section class='card'><h3>普通 PE-TTM</h3><p class='indicator-kind'>雪球基金公开接口 · Wind 来源参考</p>"
            f"<div class='indicator-number'>{d['pe']:.2f}×</div>"
            f"<p class='indicator-meta'><strong>数据日 {esc(d.get('date') or '未知')}</strong> · 历史百分位 {pct_text}<br>来源：雪球基金（页面称数据主要来源 Wind，非 Wind 终端直连）</p>"
            f"<span class='indicator-state{cls}'>{state} · 上次成功读取 {stamp}（北京时间）</span>"
            f"<p class='indicator-meta'>{status_note}</p>"
            f"<details><summary>查看口径与来源</summary><p>雪球基金估值中心的 PE(TTM)=∑成分股市值/∑成分股净利润(TTM)；盈利口径未明确称为 GAAP/as-reported。"
            f"<a href='https://danjuanfunds.com/dj-valuation-table-detail/SP500' target='_blank' rel='noopener noreferrer'>估值详情 ↗</a> · "
            f"<a href='https://danjuanfunds.com/djmodule/value-center?channel=1300100141' target='_blank' rel='noopener noreferrer'>公式与来源 ↗</a> · "
            f"<a href='https://danjuanfunds.com/djapi/index_eva/detail/SP500' target='_blank' rel='noopener noreferrer'>公开接口 ↗</a> · "
            f"<a href='https://xueqiu.com/9485866208/128488024' target='_blank' rel='noopener noreferrer'>算法调整说明 ↗</a></p></details></section>")


def render_multpl_missing(status=None, meta=None, latest_close_date=None):
    status = status or {}
    raw_reason = str(status.get('reason') or '')
    if 'SSL_ERROR_SYSCALL' in raw_reason or 'SSL_connect' in raw_reason:
        reason = ('本轮直连在 TLS 握手阶段失败（curl exit 35 / SSL_ERROR_SYSCALL），未收到 HTTP 页面；'
                  '因此不是日期字段解析失败。')
    elif raw_reason:
        reason = '采集诊断：' + raw_reason
    else:
        reason = '未取得同时包含可核实PE数值与数据日的来源记录。'
    checked_at = status.get('checked_at') or '时间未知'
    latest_close = esc(latest_close_date or '未知')
    return (f"<details class='multpl-status'>"
            f"<summary>Multpl 来源状态：本轮未能核验（不代表标普 PE 缺数）</summary>"
            f"<p class='small muted'>Multpl自动采集本轮未取得带明确数据日的GAAP/as-reported读数；这只表示该来源本轮不可用，不影响上方普通PE与as-reported PE的独立数据。检查时间 {esc(checked_at)}（北京时间）。</p>"
            f"<p class='small muted'>{esc(reason)}</p>"
            f"<p class='small muted'>Multpl页面最近两次核验读数不一致：2026-12-06核验显示23.55×（页面标注2026-11-20 4:00 PM EST）；2026-12-05核验显示24.69×（页面标注2026-11-23 4:00 PM EST）。两条均早于本轮最近完整美股收盘日 {latest_close}，且来源页面相互不一致，因此均不作为当前值。"
            f"<a href='https://www.multpl.com/s-p-500-pe-ratio' target='_blank' rel='noopener noreferrer'>Multpl 原始页面 ↗</a></p></details>")


def render_asreported_ps_snapshot(wsj=None, ps=None, latest_close_date=None):
    """分别展示WSJ的读取状态与P/S候选，避免混淆。"""
    wsj = wsj or {
        'pe': 21.09, 'date': '2026-12-04', 'source': 'WSJ Market Data / Birinyi Associates',
        'basis': 'as-reported earnings; trailing 12 months',
        'retrieved_at': '2026-12-06 15:28:09', 'checked_at': '未知',
        'stale': True, 'static_fallback': True,
        'status_reason': '本轮日更没有WSJ自动采集字段，沿用已核验快照。',
    }
    pe = wsj.get('pe')
    pe_text = f'{float(pe):.2f}×' if isinstance(pe, (int, float)) else '缺数'
    data_date = esc(wsj.get('date') or '未知')
    checked_at = esc(wsj.get('checked_at') or '未知')
    retrieved_at = esc(wsj.get('retrieved_at') or '未知')
    source = esc(wsj.get('source') or 'WSJ Market Data / Birinyi Associates')
    stale = bool(wsj.get('stale'))
    static_fallback = bool(wsj.get('static_fallback'))
    date_lagging = bool(latest_close_date and wsj.get('date')
                        and str(wsj.get('date')) < str(latest_close_date))
    if static_fallback:
        status_label = '静态快照 · 陈旧'
    elif stale:
        status_label = '本轮抓取/校验失败 · 缓存陈旧'
    elif date_lagging:
        status_label = '本轮自动抓取成功 · 来源数据日滞后'
    else:
        status_label = '本轮自动抓取成功'
    status_reason = esc(wsj.get('status_reason') or '')
    if stale:
        status_note = (f"本轮WSJ抓取或字段校验未通过；数据日仍为 {data_date}，最后成功读取时间 {retrieved_at}（北京时间）。"
                       + (f"失败原因：{status_reason}" if status_reason else ''))
    elif date_lagging:
        status_note = (f"本轮读取时间 {checked_at}（北京时间）；数据日取自WSJ当前PE列的日期表头。"
                       f"来源数据日 {data_date} 早于最近完整美股收盘日 {latest_close_date}，按WSJ原始日期展示。")
    else:
        status_note = (f"本轮读取时间 {checked_at}（北京时间）；数据日取自WSJ当前PE列的日期表头，不用生成日替代。")
    wsj_card = (f"<section class='card'><h3>As-reported PE-TTM</h3><p class='indicator-kind'>WSJ · 已报告盈利口径</p>"
                f"<div class='indicator-number'>{pe_text}</div><p class='indicator-meta'><strong>数据日 {data_date}</strong><br>来源：{source}</p>"
                f"<span class='indicator-state{' warn' if stale or date_lagging else ''}'>{status_label}</span>"
                f"<p class='indicator-meta'>{status_note}</p>"
                f"<details><summary>查看口径与来源</summary><p>WSJ脚注为Trailing 12 months，P/E based on as-reported earnings；页面未明确称为GAAP，故不冒称严格GAAP。此值不与Multpl历史分位混用。 "
                f"<a href='https://www.wsj.com/market-data/stocks/peyields' target='_blank' rel='noopener noreferrer'>WSJ原始页 ↗</a></p></details></section>")
    return wsj_card + render_ps_comparison(ps)


def render_ps_comparison(ps=None):
    """正式缺项与可验证但不可混用的P/S估算/参照集中展示。"""
    ps = ps or {
        'value': 3.37, 'month': '2026-11', 'price': 7390.204,
        'sales': 2192.80, 'source_updated_at': '2026-12-06',
        'stale': True, 'static_fallback': True,
        'status_reason': '本轮未取得已校验的月度数据；沿用2026-12-07核验的静态快照。',
    }
    value = ps.get('value')
    value_text = f'{float(value):.2f}×' if isinstance(value, (int, float)) else '缺数'
    month = esc(ps.get('month') or '未知')
    price = ps.get('price')
    sales = ps.get('sales')
    price_text = f'{float(price):,.2f}' if isinstance(price, (int, float)) else '未知'
    sales_text = f'${float(sales):,.2f}' if isinstance(sales, (int, float)) else '未知'
    updated = esc(ps.get('source_updated_at') or '未披露')
    checked = esc(ps.get('checked_at') or '未知')
    retrieved = esc(ps.get('retrieved_at') or '未知')
    try:
        observation = datetime.datetime.strptime(str(ps.get('month')), '%Y-%m').date()
        from zoneinfo import ZoneInfo
        now = datetime.datetime.now(ZoneInfo('America/New_York'))
        lagging = observation.year * 12 + observation.month < now.year * 12 + now.month - 1
    except (ValueError, TypeError):
        lagging = True
    if ps.get('static_fallback'):
        state = '静态快照 · 非自动更新'
    elif ps.get('stale'):
        state = '本轮获取或校验失败 · 沿用旧值'
    elif lagging:
        state = '生成时读取成功 · 观察月滞后'
    else:
        state = '生成时读取成功 · 月度数据'
    reason = esc(ps.get('status_reason') or '')
    status_detail = (f'本轮检查 {checked}；上次成功读取 {retrieved}（北京时间）。'
                     + (f' {reason}' if reason else ''))
    return (f"<section class='card ps-card'><h3>标普500整体 P/S-TTM</h3>"
            f"<p class='indicator-kind'>价格 / 过去12个月销售额 · 不同来源与频率不可混用</p>"
            f"<span class='indicator-state warn'>正式当前值：暂无 · 待核实</span>"
            f"<div class='ps-candidate'><p class='indicator-kind'>DQYDJ · 月度估算候选</p>"
            f"<div class='indicator-number'>{value_text}</div>"
            f"<p class='indicator-meta'><strong>观察月 {month}</strong> · 来源页更新日 {updated}<br>"
            f"月均收盘指数 {price_text} ÷ 销售额/股 {sales_text}</p>"
            f"<span class='indicator-state warn'>{state}</span>"
            f"<p class='indicator-meta'>{status_detail}</p></div>"
            f"<p class='indicator-meta' style='margin-top:10px'>DQYDJ称分母为市值加权TTM销售额/股；近期分母有反推估算及沿用，"
            f"并非已独立核验的当月准确收入，也不是某日收盘值。</p>"
            f"<div class='ps-reference'><p class='indicator-kind'>其他来源 · 静态参照（2026-12-07核验）</p>"
            f"<p class='ps-reference-row'><strong>S&amp;P DJI 3.42×</strong> · 基本面数据日 2026-06-30；"
            f"官方事实表未说明精确TTM销售期间。<br>"
            f"<a href='https://www.spglobal.com/spdji/en/idsenhancedfactsheet/file.pdf?calcFrequency=M&amp;force_download=true&amp;hostIdentifier=48190c8c-42c4-46af-8d1a-0cd5db894797&amp;languageId=1&amp;indexId=340' target='_blank' rel='noopener noreferrer'>官方事实表 ↗</a></p>"
            f"<p class='ps-reference-row'><strong>GuruFocus 3.317×</strong> · 数据日 2026-12-02；"
            f"收入期间未确认、频率说明不一致，仅作候选。<br>"
            f"<a href='https://www.gurufocus.com/economic_indicators/4238/sp-500-price-to-sales' target='_blank' rel='noopener noreferrer'>GuruFocus原始页 ↗</a></p></div>"
            f"<details><summary>查看月度估算方法与限制</summary><p>分子为当月平均收盘价；DQYDJ称按指数市值权重计算过去12个月销售额。"
            f"该来源说明自2026年起最新季度销售额由S&amp;P事实表的P/S反推近似，并在缺新数据时沿用；不能把估算分母当成逐项核验的当月收入。"
            f"月度观察月、来源页更新日和本面板抓取时间是不同概念，均不会冒充交易日收盘。 "
            f"<a href='https://dqydj.com/sp-500-ps-ratio/' target='_blank' rel='noopener noreferrer'>DQYDJ数据与方法 ↗</a></p></details></section>")


def render_shiller(sh, meta=None):
    if not sh or sh.get('cape') is None:
        sh = {'cape': '36.6', 'page_updated_at': '2026-12-12 16:40:57', 'observation_date': None,
              'retrieved_at': '2026-12-13 08:09:23', 'stale': True,
              'static_fallback': True,
              'status_reason': '本轮GuruFocus抓取及定向抓取均未取得有效读数；沿用此前已核验值。'}
    updated = esc(sh.get('page_updated_at') or '未知')
    info = ((meta or {}).get('fetches') or {}).get('valuation') or {}
    stale = bool(sh.get('stale') or sh.get('static_fallback') or info.get('stale'))
    fetch_state = ('沿用最近成功值 · 陈旧' if sh.get('static_fallback') else
                   '缓存陈旧' if stale else
                   ('本轮已抓取' if info.get('updated_at') else '采集状态未知'))
    mean = sh.get('mean_20y')
    above = sh.get('above_mean_pct')
    extra = (f"近20年均值 {esc(mean)} · 高于均值 {esc(above)}%" if mean is not None and above is not None else '')
    retrieval = esc(sh.get('retrieved_at') or info.get('updated_at') or '未知')
    reason = esc(sh.get('status_reason') or '')
    page_update_note = (f' 来源页面更新时间 {updated}（时区未注明）。' if updated != '未知' else '')
    status_note = (f'上次成功读取 {retrieval}（北京时间）；' + reason + page_update_note
                   if stale else f'来源页面更新时间 {updated}（时区未注明）。')
    return (f"<section class='card'><h3>Shiller CAPE</h3><p class='indicator-kind'>10年通胀调整盈利 · 非 PE-TTM</p>"
            f"<div class='indicator-number'>{esc(sh['cape'])}</div>"
            f"<p class='indicator-meta'><strong>实际观察日未披露</strong><br>来源：GuruFocus · {extra}</p>"
            f"<span class='indicator-state warn'>{fetch_state}</span><p class='indicator-meta'>{status_note}</p>"
            f"<details><summary>查看口径与来源</summary><p>CAPE按过去10年经通胀调整的平均盈利计算。来源页面虽按日更新，但未单列此数值的观察日；页面更新时间不等于已核实的收盘数据日。 "
            f"<a href='https://www.gurufocus.cn/indicator/shiller_pe' target='_blank' rel='noopener noreferrer'>GuruFocus原始页 ↗</a></p></details></section>")


def render_pe(pe_data, meta=None):
    """普通 PE(TTM) 分位与 Shiller CAPE 分开呈现，避免跨口径误读。"""
    if not pe_data:
        return ''
    cur = pe_data['current_pe']
    wins = pe_data['windows']
    order = [(k, lbl, dom) for k, lbl, dom in
             [('3y', '近3年', 'w3'), ('5y', '近5年', 'w5'), ('10y', '近10年', 'w10'),
              ('20y', '近20年', 'w20'), ('all', '全部', 'wall')] if k in wins]

    inputs, labels, panes, css = '', '', '', ''
    for key, label, dom in order:
        w = wins[key]
        chk = ' checked' if key == config.PE_DEFAULT_WINDOW else ''
        inputs += f"<input type='radio' name='pewin' id='{dom}'{chk}>"
        labels += f"<label for='{dom}'>{label}</label>"
        panes += (f"<div class='pe-pane' id='{dom}-pane'><div class='grid'>"
                  f"<div class='cell'><span>分位</span><strong>{w['pct']}%</strong></div>"
                  f"<div class='cell'><span>样本(月)</span><strong>{w['n']}</strong></div>"
                  f"<div class='cell'><span>区间</span><strong>{w['min']}~{w['max']}</strong></div>"
                  f"<div class='cell'><span>中位</span><strong>{w['median']}</strong></div></div>"
                  f"<div class='bar'><i style='left:{max(0, min(100, w['pct'])):.1f}%'></i></div>"
                  f"<div class='scale'><span>0% 便宜</span><span>50%</span><span>100% 贵</span></div>"
                  f"<p class='small muted'>起点 {esc(w['start'])}｜分位＝窗口内低于当前PE的月份占比</p></div>")
        css += f"#{dom}:checked~.pe-tabs label[for='{dom}']{{background:var(--accent);color:#fff;border-color:var(--accent);font-weight:600}}"
        css += f"#{dom}:checked~.pe-panes #{dom}-pane{{display:block}}"

    # 普通PE(TTM)对照表不再混入CAPE。
    basis_rows = ''
    for b in pe_data.get('basis', []):
        if 'cape' in str(b.get('basis', '')).lower() or 'gurufocus' in str(b.get('source', '')).lower():
            continue
        cells = ''
        for key, _l, _d in order:
            v = (b.get('pct') or {}).get(key)
            cells += f"<td class='num'>{v}%</td>" if v is not None else "<td class='num muted'>—</td>"
        basis_rows += (f"<tr><td>{esc(b['source'])}</td><td class='num'><strong>{b['pe']}</strong></td>"
                       f"<td class='small'>{esc(b.get('basis', ''))}</td>"
                       f"<td class='small muted'>{esc(b.get('date') or '未知')}</td>{cells}</tr>")
    hdr = ''.join(f"<th class='num'>{l}</th>" for _k, l, _d in order)

    # Shiller官方月度CAPE快照（2026-10为当前最近完整月）。分位采用严格小于当前值。
    cape_windows = [
        ('近3年', '2023-11—2026-10', 31, 36),
        ('近5年', '2021-11—2026-10', 55, 60),
        ('近10年', '2016-11—2026-10', 115, 120),
        ('近20年', '2006-11—2026-10', 235, 240),
        ('全历史', '1871-01—2026-10', 1724, 1750),
    ]
    cape_rows = ''.join(
        f"<tr><td>{label}</td><td class='small muted'>{dates}</td>"
        f"<td class='num'><strong>{below / count * 100:.1f}%</strong></td>"
        f"<td class='num'>{below} / {count}</td></tr>"
        for label, dates, below, count in cape_windows)

    sh = pe_data.get('shiller') or {}
    gf_html = ''
    if sh.get('cape') and sh.get('date'):
        scen = ''.join(f"<tr><td>{esc(s['case'])}</td><td class='num'>{s['annual']:+.1f}%</td></tr>"
                       for s in (sh.get('scenarios') or []))
        gf_cells = [f"<div class='cell'><span>GuruFocus 日值</span><strong>{esc(sh['cape'])}</strong></div>"]
        if sh.get('mean_20y') is not None:
            gf_cells.append(f"<div class='cell'><span>近20年均值（GuruFocus）</span><strong>{esc(sh['mean_20y'])}</strong></div>")
        if sh.get('above_mean_pct') is not None:
            sign = '+' if sh['above_mean_pct'] > 0 else ''
            gf_cells.append(f"<div class='cell'><span>高于均值</span><strong>{sign}{esc(sh['above_mean_pct'])}%</strong></div>")
        if sh.get('min_20y') is not None or sh.get('max_20y') is not None:
            low = esc(sh.get('min_20y') if sh.get('min_20y') is not None else '—')
            high = esc(sh.get('max_20y') if sh.get('max_20y') is not None else '—')
            gf_cells.append(f"<div class='cell'><span>近20年区间</span><strong>{low}~{high}</strong></div>")
        gf_html = (f"<h4>GuruFocus 日频参考（单独口径与时点）</h4><div class='grid'>{''.join(gf_cells)}</div>"
                   + (f"<p class='small'><strong>按GuruFocus CAPE估算未来8年年化：{sh.get('forecast_8y_annual')}%</strong></p>"
                      f"<div class='table-scroll'><table><thead><tr><th>情境</th><th class='num'>年化</th></tr></thead><tbody>{scen}</tbody></table></div>" if scen else ''))

    pe_detail = 'multpl 数据日：' + str(pe_data.get('asof') or '未知') + ' · GAAP'
    if pe_data.get('time_bjt'):
        pe_detail += ' · 来源时点 ' + str(pe_data['time_bjt']) + '（北京时间）'

    return (f"<style>{css}</style><section class='card'><div class='section-head'>"
            f"<h2>补充对照：multpl 普通 PE(TTM) · GAAP</h2>"
            f"{fetch_badge(meta, 'valuation', pe_detail)}</div>"
            f"<p class='small muted'>Wind来源参照见上方；本卡只展示multpl GAAP序列，不代表Wind读数。multpl的†日值为估算值；只有来源提供明确观察日时才纳入展示，运行日期不代替数据日。</p>"
            f"<div class='grid'><div class='cell'><span>最近有日期 PE(TTM)</span><strong>{cur}</strong></div></div>"
            f"{inputs}<div class='pe-tabs'>{labels}</div><div class='pe-panes'>{panes}</div>"
            f"<h4>普通 PE(TTM) 口径对照</h4><div class='table-scroll'><table><thead><tr><th>来源</th>"
            f"<th class='num'>PE(TTM)</th><th>盈利口径</th><th>数据日</th>{hdr}</tr></thead><tbody>{basis_rows}</tbody></table></div>"
            f"<p class='small muted'>雪球基金估值中心明确PE(TTM)=∑成分股市值/∑成分股净利润(TTM)，并称数据主要来源Wind；该数值取自其公开接口，非Wind终端直连，且未明确标为GAAP/as-reported。雪球基金与multpl GAAP序列的历史样本、日期及算法不同，不能直接比较分位高低。</p>"
            f"<h4>Shiller CAPE（与普通 PE(TTM) 分开）</h4>"
            f"<div class='grid'><div class='cell'><span>官方月度 CAPE</span><strong>40.1174</strong></div>"
            f"<div class='cell'><span>数据日（最近完整月）</span><strong>2026-10</strong></div></div>"
            f"<div class='table-scroll'><table><thead><tr><th>窗口</th><th>样本日期（含首尾月）</th>"
            f"<th class='num'>分位</th><th class='num'>低于当前值 / 样本月</th></tr></thead><tbody>{cape_rows}</tbody></table></div>"
            f"<p class='small muted'>CAPE＝价格 ÷ 过去10年经通胀调整后的平均盈利。分位＝该窗口中CAPE严格低于2026年10月值的月份占比；窗口含首尾月份。全历史样本为1871-01至2026-10共1,750个月。分位是历史相对排名，不是未来收益概率。Shiller官方数据按月发布，2026年10月为这里采用的最近完整月。</p>"
            f"<p class='small muted'>当前GuruFocus日频CAPE缓存没有明确观察日期，因此不展示，也不与2026-10官方月值比较。没有一个分位在跨口径比较中‘更准’：普通PE应固定同一来源和盈利口径；看长期周期可参考口径连续、日期明确的Shiller官方CAPE序列。</p>"
            f"{gf_html}"
            f"<p class='small muted'>数据源："
            f"<a href='https://www.multpl.com/s-p-500-pe-ratio' target='_blank' rel='noopener noreferrer'>multpl ↗</a> · "
            f"<a href='https://danjuanfunds.com/dj-valuation-table-detail/SP500' target='_blank' rel='noopener noreferrer'>蛋卷 / 雪球基金 ↗</a> · "
            f"<a href='https://danjuanfunds.com/djmodule/value-center?channel=1300100141' target='_blank' rel='noopener noreferrer'>PE-TTM公式与来源说明 ↗</a> · "
            f"<a href='https://danjuanfunds.com/djapi/index_eva/detail/SP500' target='_blank' rel='noopener noreferrer'>标普500估值原始接口 ↗</a> · "
            f"<a href='https://xueqiu.com/9485866208/128488024' target='_blank' rel='noopener noreferrer'>雪球基金PE-TTM算法调整公告 ↗</a> · "
            f"<a href='https://www.econ.yale.edu/~shiller/data.htm' target='_blank' rel='noopener noreferrer'>Shiller官方月度数据 ↗</a> · "
            f"<a href='https://www.gurufocus.cn/indicator/shiller_pe' target='_blank' rel='noopener noreferrer'>GuruFocus日频参考 ↗</a></p></section>")


def render_macro(m, meta=None):
    if not m:
        return ''
    h = m.get('h15') or {}
    rows = ''
    for key, date_key, label, sid in (
        ('real_10y', 'real_date', '10年实际利率', 'DFII10'),
        ('nominal_10y', 'nominal_date', '10年名义利率', 'DGS10'),
    ):
        value, day = h.get(key), h.get(date_key)
        link = f"https://fred.stlouisfed.org/series/{sid}"
        title = f"<a href='{link}' target='_blank' rel='noopener noreferrer'>{label}</a>"
        if value is not None and day:
            rows += (f"<tr><td>{title}</td><td class='num'>{float(value):.2f}%</td>"
                     f"<td class='small muted'>{esc(day)}</td></tr>")
        else:
            rows += (f"<tr><td>{title}</td><td class='num muted'>暂无</td>"
                     "<td class='small muted'>本轮缺数/日期未核实</td></tr>")
    if h.get('breakeven') is not None:
        rows += f"<tr><td>盈亏平衡通胀</td><td class='num'>{h['breakeven']:.2f}%</td><td class='small muted'>{esc(h.get('nominal_date') or '日期未知')}（同日利率差推算）</td></tr>"
    # ICE's FRED terms restrict third-party redistribution. The user confirmed
    # there is no permission, so do not render the private raw credit values.
    for sid, label in (('BAMLH0A0HYM2', '高收益债利差（HY OAS）'),
                       ('BAMLC0A0CM', '投资级债利差（IG OAS）')):
        link = f"https://fred.stlouisfed.org/series/{sid}"
        rows += (f"<tr><td><a href='{link}' target='_blank' rel='noopener noreferrer'>{label}</a></td>"
                 "<td class='num muted'>暂无</td><td class='small muted'>受来源许可限制，查看来源</td></tr>")
    return (f"<section class='card'><div class='section-head'><h2>利率与信用</h2>"
            f"{fetch_badge(meta, 'macro', 'Fed H.15 / FRED · 数据日见表')}</div>"
            f"<div class='table-scroll'><table><thead><tr><th>指标</th><th class='num'>读数</th>"
            f"<th>数据日</th></tr></thead><tbody>{rows}</tbody></table></div>"
            f"<p class='small muted'>利率来源 Fed H.15/FRED，按各自实际观察日展示；两项ICE信用利差因来源许可限制仅提供来源链接，不公开数值。"
            f"H.15与信用利差可能滞后，抓不到的项如实留空，不用旧值冒充。</p></section>")


def render_page(data):
    latest_close_date = (data.get('quotes') or {}).get('asof')
    parts = [render_header(data['meta'])]
    parts.append(render_quotes(data.get('quotes'), data.get('meta')))
    parts.append(render_deviation(data.get('deviation'), data.get('meta')))
    parts.append(render_breadth(data.get('breadth'), data.get('meta')))
    parts.append(render_sentiment(data.get('cnn'), data.get('meta')))
    parts.append(render_volatility(data.get('volatility'), data.get('meta'), latest_close_date))
    diagnostic = (render_pe(data.get('pe'), data.get('meta')) if data.get('pe')
                  else render_multpl_missing(
                      data.get('multpl_status'), data.get('meta'),
                      latest_close_date=(data.get('quotes') or {}).get('asof')))
    valuation_cards = (render_wind_pe(data.get('wind_pe'), data.get('meta'), latest_close_date)
                       + render_asreported_ps_snapshot(data.get('wsj_asreported_pe'), data.get('ps_monthly'), latest_close_date)
                       + render_shiller(data.get('shiller'), data.get('meta')))
    parts.append("<section class='valuation-group' id='valuation'><h2 class='valuation-heading'>标普500估值</h2>"
                 "<p class='valuation-intro'>四种口径分开展示，数据日与抓取时间各自标注；不同口径不可直接比较。</p>"
                 f"<div class='valuation-grid'>{valuation_cards}</div>"
                 f"<div class='valuation-diagnostic'>{diagnostic}</div></section>")
    parts.append(render_macro(data.get('macro'), data.get('meta')))
    footer = (f"<footer>生成时间 {esc(data['meta']['generated_at'])} ｜ "
              f"数据源：AkShare美股日线 / Yahoo Finance日线兜底与真实指数 / Investing.com STOXX历史行 / EODData / CNN / CBOE / multpl / gurufocus / 蛋卷（页面标注Wind来源） / Fed H.15 / FRED<br>"
              f"分位是历史相对排名，不是上涨概率；估值口径差异极大，跨口径不可直接比较。</footer>")
    return (f"<!DOCTYPE html><html lang='zh-CN'><head><meta charset='utf-8'>"
            f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>美股专题 · 技术分析</title><style>{CSS}</style></head>"
            f"<body><div class='wrap'>{''.join(p for p in parts if p)}{footer}</div></body></html>")
