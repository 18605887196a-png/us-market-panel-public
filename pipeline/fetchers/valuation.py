"""标普500估值：雪球基金公开PE-TTM接口（页面声明主要来源Wind）、Multpl GAAP-TTM对照和CAPE。"""
import re

import config
import utils

LAST_MULTPL_STATUS = {}
WSJ_PE_URL = 'https://www.wsj.com/market-data/stocks/peyields'
WSJ_STATIC_FALLBACK = {
    'pe': 21.09,
    'date': '2026-12-04',
    'basis': 'as-reported earnings; trailing 12 months',
    'source': 'WSJ Market Data / Birinyi Associates',
    'url': WSJ_PE_URL,
    'retrieved_at': '2026-12-06 15:28:09',
}
LAST_WSJ_STATUS = {}


def parse_wsj_asreported_pe(raw):
    """Parse only a dated S&P 500 row whose header and page footnotes verify TTM/as-reported."""
    import datetime
    import html as html_lib
    import math

    if not raw:
        return None
    plain = re.sub(r'<script\b[^>]*>.*?</script>|<style\b[^>]*>.*?</style>', ' ', raw,
                   flags=re.I | re.S)
    plain = html_lib.unescape(re.sub(r'<[^>]+>', ' ', plain))
    plain = re.sub(r'\s+', ' ', plain).strip()
    lower = plain.lower()
    if 'as-reported earnings' not in lower or 'trailing 12 months' not in lower:
        return None
    if 'birinyi associates' not in lower:
        return None

    date_pattern = re.compile(r'(?<!\d)(\d{1,2}/\d{1,2}/\d{2,4})(?:\s*[†*])?(?!\d)')
    table_htmls = re.findall(r'<table\b[^>]*>(.*?)</table>', raw, flags=re.I | re.S)
    for table_html in table_htmls:
        rows = []
        for row_html in re.findall(r'<tr\b[^>]*>(.*?)</tr>', table_html, flags=re.I | re.S):
            cells = []
            for cell_html in re.findall(r'<(?:td|th)\b[^>]*>(.*?)</(?:td|th)>',
                                        row_html, flags=re.I | re.S):
                cell_html = re.sub(r'<br\b[^>]*>', ' ', cell_html, flags=re.I)
                cell = html_lib.unescape(re.sub(r'<[^>]+>', ' ', cell_html))
                cells.append(re.sub(r'[\s\u00a0\u2002]+', ' ', cell).strip())
            if cells:
                rows.append(cells)

        for row_index, row in enumerate(rows):
            if not row or row[0].strip() != 'S&P 500 Index' or len(row) < 2:
                continue
            header_date = None
            for header_index, header in enumerate(rows[:row_index]):
                if len(header) < 2 or 'P/E RATIO' not in header[1].upper():
                    continue
                candidate = date_pattern.search(header[1])
                if not candidate and header_index + 1 < row_index and len(rows[header_index + 1]) > 1:
                    candidate = date_pattern.search(rows[header_index + 1][1])
                if candidate:
                    header_date = candidate.group(1)
            if not header_date:
                continue
            try:
                observed_date = datetime.datetime.strptime(
                    header_date, '%m/%d/%y' if len(header_date.rsplit('/', 1)[1]) == 2
                    else '%m/%d/%Y').date()
                value = float(row[1].replace(',', ''))
            except (ValueError, IndexError):
                continue
            if not math.isfinite(value) or value <= 0:
                continue
            date_forms = (observed_date.strftime('%B %d, %Y'),
                          observed_date.strftime('%B %-d, %Y'))
            if not any(form.lower() in lower for form in date_forms):
                continue
            return {
                'pe': value,
                'date': observed_date.isoformat(),
                'basis': 'as-reported earnings; trailing 12 months',
                'source': 'WSJ Market Data / Birinyi Associates',
                'url': WSJ_PE_URL,
            }
    return None


def _fetch_wsj_asreported_live():
    checked_at = utils.now_cn()
    raw = utils.http_get(WSJ_PE_URL, timeout=config.TIMEOUT, retries=1)
    if not raw:
        reason = utils.last_http_error(WSJ_PE_URL) or 'WSJ 页面为空响应'
        LAST_WSJ_STATUS.update({'checked_at': checked_at, 'available': False, 'reason': reason})
        utils.log(f'  ! WSJ as-reported PE-TTM 抓取失败：{reason}')
        return None
    data = parse_wsj_asreported_pe(raw)
    if not data:
        reason = 'WSJ页面字段、日期表头或as-reported/TTM脚注校验未通过'
        LAST_WSJ_STATUS.update({'checked_at': checked_at, 'available': False, 'reason': reason})
        utils.log(f'  ! WSJ as-reported PE-TTM 未通过页面校验：{reason}')
        return None
    LAST_WSJ_STATUS.update({'checked_at': checked_at, 'available': True, 'reason': ''})
    return data


def fetch_wsj_asreported_pe():
    """Fetch the dated WSJ observation; on failure, retain the last validated cache as stale."""
    LAST_WSJ_STATUS.clear()
    data, saved_at, stale = utils.fetch_with_cache('wsj_asreported_pe', _fetch_wsj_asreported_live)
    checked_at = LAST_WSJ_STATUS.get('checked_at') or utils.now_cn()
    reason = LAST_WSJ_STATUS.get('reason') or ''
    if data:
        result = dict(data)
        result.update({
            'retrieved_at': saved_at,
            'checked_at': checked_at,
            'stale': bool(stale),
            'static_fallback': False,
            'status_reason': reason if stale else '',
        })
        LAST_WSJ_STATUS.update({'available': not stale, 'stale': bool(stale),
                                'last_successful_fetch': saved_at})
        return result

    # Bootstrap only from the already-verified, explicitly dated static point.
    # It is never presented as a current-day WSJ observation.
    result = dict(WSJ_STATIC_FALLBACK)
    result.update({
        'checked_at': checked_at,
        'stale': True,
        'static_fallback': True,
        'status_reason': reason or '本轮WSJ抓取或校验失败，尚无自动抓取缓存',
    })
    LAST_WSJ_STATUS.update({'available': False, 'stale': True,
                            'last_successful_fetch': WSJ_STATIC_FALLBACK['retrieved_at']})
    return result


def fetch_multpl():
    """当前值及日期明确的月度序列；不以抓取日代替数据日。"""
    import datetime
    import html as html_lib
    out = {}
    raw = utils.http_get(config.URL['multpl'])
    main_error = utils.last_http_error(config.URL['multpl'])
    if not raw:
        utils.log(f"  ! Multpl 主页面未取得响应：{main_error or '空响应'}")
    plain = ''
    if raw:
        plain = html_lib.unescape(re.sub(r'<[^>]+>', ' ', raw))
        plain = re.sub(r'\s+', ' ', plain)
        # 同时兼容旧版“is ... a change of ...”与新版冒号式页面。
        m = re.search(r'Current S&P 500 PE Ratio\s*(?:is\s+|:\s*)([0-9]+(?:\.[0-9]+)?)(?:\s*(?:,\s*a change of\s*|\s+)([+-][0-9]+(?:\.[0-9]+)?))?', plain)
        if m:
            out['pe'] = float(m.group(1))
            if m.group(2):
                out['change'] = float(m.group(2))

    # multpl 月表包含最新日值（非月初）和完整月度历史。只把月初点纳入分位样本。
    dated_rows = []
    page_urls = dict.fromkeys((config.URL['multpl_monthly'],
                               'https://www.multpl.com/s-p-500-pe-ratio/table/by-month'))
    for page_url in page_urls:
        page_html = utils.http_get(page_url)
        if not page_html:
            continue
        rows = re.findall(r'<tr[^>]*>(.*?)</tr>', page_html, re.S)
        for row in rows:
            cells = [html_lib.unescape(re.sub(r'<[^>]+>', ' ', cell)).replace('\u2002', ' ').strip()
                     for cell in re.findall(r'<td[^>]*>(.*?)</td>', row, re.S)]
            if len(cells) < 2:
                continue
            dm = re.match(r'([A-Z][a-z]{2})\s+(\d{1,2}),\s+(\d{4})', cells[0])
            vm = re.search(r'([0-9]+(?:\.[0-9]+)?)', cells[1])
            if not (dm and vm):
                continue
            try:
                dt = datetime.datetime.strptime(f'{dm.group(1)} {dm.group(2)} {dm.group(3)}', '%b %d %Y')
                dated_rows.append((dt.strftime('%Y-%m-%d'), float(vm.group(1))))
            except ValueError:
                continue

    dated_rows = sorted(set(dated_rows))
    if out.get('pe') is not None:
        matches = [date for date, value in dated_rows if abs(value - out['pe']) < 0.000001]
        if matches:
            out['date'] = max(matches)
    monthly = [(date, value) for date, value in dated_rows if date.endswith('-01')]
    if monthly:
        out['monthly'] = monthly

    # 页面时刻只有月/日，年份取自上面与PE数值匹配的有年份日期行；时区按美东规则转换。
    tm = re.search(r'(\d{1,2}:\d{2}\s*[AP]M)\s+(EST|EDT),\s*(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+([A-Z][a-z]{2})\s+(\d{1,2})', plain)
    if tm and out.get('date'):
        try:
            source_day = datetime.datetime.strptime(f'{tm.group(3)} {tm.group(4)}', '%b %d').strftime('%m-%d')
            if source_day == out['date'][5:]:
                from zoneinfo import ZoneInfo
                local = datetime.datetime.strptime(f"{out['date']} {tm.group(1)}", '%Y-%m-%d %I:%M %p')
                local = local.replace(tzinfo=ZoneInfo('America/New_York'))
                if local.tzname() == tm.group(2):
                    out['time_bjt'] = local.astimezone(ZoneInfo('Asia/Shanghai')).strftime('%Y-%m-%d %H:%M')
        except (ValueError, OSError):
            pass
    valid = out.get('pe') is not None and out.get('date') is not None
    LAST_MULTPL_STATUS.clear()
    LAST_MULTPL_STATUS.update({
        'checked_at': utils.now_cn(),
        'available': valid,
        'reason': '' if valid else (main_error or '未取得同时含有PE数值和明确数据日的来源记录'),
    })
    return out or None


def fetch_danjuan():
    """雪球基金公开估值API；公开方法页定义PE(TTM)公式并声明主要来源Wind。"""
    d = utils.http_get_json(config.URL['danjuan'])
    if not d:
        return None
    data = d.get('data') or {}
    if not data.get('pe'):
        return None
    ts = data.get('ts')
    try:
        import datetime
        from zoneinfo import ZoneInfo
        date = datetime.datetime.fromtimestamp(float(ts) / 1000, ZoneInfo('Asia/Shanghai')).date().isoformat()
    except (TypeError, ValueError, OSError):
        date = data.get('date')
    return {
        'pe': float(data['pe']),
        'percentile': round(float(data.get('pe_percentile', 0)) * 100, 2),
        'pb': data.get('pb'),
        'pb_percentile': round(float(data.get('pb_percentile', 0)) * 100, 2),
        'roe': data.get('roe'),
        'dividend_yield': data.get('yeild'),
        'date': date,
    }


def fetch_shiller():
    """gurufocus 席勒PE（CAPE）。注意：必须用 /indicator/shiller_pe（美股），
    /indicator/shiller_pe_chn 是沪深股市，别搞错。"""
    html = utils.http_get(config.URL['gurufocus_shiller'], referer='https://www.gurufocus.cn/')
    if not html:
        return None
    text = re.sub(r'<script.*?</script>', '', html, flags=re.S)
    text = re.sub(r'<style.*?</style>', '', text, flags=re.S)
    text = re.sub(r'<[^>]+>', ' ', text)
    text = re.sub(r'\s+', ' ', text)

    def grab(pattern, cast=float):
        m = re.search(pattern, text)
        return cast(m.group(1)) if m else None

    updated = re.search(r'更新时间[:：]\s*(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})', text)
    out = {
        'cape': grab(r'席勒市盈率当前值：\s*([0-9.]+)'),
        'page_updated_at': updated.group(1) if updated else None,
        'mean_20y': grab(r'近20年均值\s*([0-9.]+)'),
        'above_mean_pct': grab(r'高出\s*([0-9.]+)%'),
        'min_20y': grab(r'近20年最低值：\s*([0-9.]+)'),
        'max_20y': grab(r'近20年最高值：\s*([0-9.]+)'),
        'conventional_pe': grab(r'常规市盈率当前值：\s*([0-9.]+)'),
        'forecast_8y_annual': grab(r'预测未来八年年化回报率：\s*([+-]?[0-9.]+)'),
        'ecy': grab(r'超额周期性市盈率收益率：\s*([+-]?[0-9.]+)'),
        'spx': grab(r'当前标普500指数：\s*([0-9,.]+)', lambda x: float(x.replace(',', ''))),
    }
    if not out.get('cape'):
        return None
    # 情景表
    scen = []
    for m in re.finditer(r'(非常幸运|幸运|回归均值|不幸|非常不幸)[^+\\-]*?([+-][0-9.]+)％', text):
        scen.append({'case': m.group(1), 'annual': float(m.group(2))})
    if scen:
        out['scenarios'] = scen
    return out


def fetch_all_valuation():
    wsj_asreported_pe = fetch_wsj_asreported_pe()
    multpl = fetch_multpl()
    return {
        'wsj_asreported_pe': wsj_asreported_pe,
        'wsj_asreported_status': dict(LAST_WSJ_STATUS),
        'multpl': multpl,
        'multpl_status': dict(LAST_MULTPL_STATUS),
        'danjuan': fetch_danjuan(),
        'shiller': fetch_shiller(),
    }

# ---------- PE 月度序列：本地累积，避免 multpl 分页抓不全 ----------
def load_pe_monthly():
    """读本地 data/pe_monthly.csv → [(date, pe), ...]"""
    import csv
    import os
    path = os.path.join(config.DATA, 'pe_monthly.csv')
    if not os.path.exists(path):
        return []
    out = []
    try:
        with open(path, encoding='utf-8') as f:
            for row in csv.DictReader(f):
                try:
                    out.append((str(row['date'])[:10], float(row['pe'])))
                except (ValueError, KeyError):
                    continue
    except Exception:
        return []
    return sorted(set(out))


def update_pe_monthly(current_pe=None, date_str=None, monthly=None):
    """同步日期化月度样本；日频当前值不写入月度分位序列。"""
    import csv
    import os
    existing = load_pe_monthly()
    source = monthly if monthly else existing
    # 月度分位历史只保留日期明确的每月首日点，绝不把运行日当观察日。
    series = sorted(set((str(d)[:10], float(v)) for d, v in source
                        if len(str(d)) >= 10 and str(d)[8:10] == '01'))
    if len(series) < 100 and existing:
        series = sorted(set((d, v) for d, v in existing if d[8:10] == '01'))
    path = os.path.join(config.DATA, 'pe_monthly.csv')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        with open(path, 'w', encoding='utf-8', newline='') as f:
            w = csv.writer(f)
            w.writerow(['date', 'pe'])
            for a, b in series:
                w.writerow([a, round(float(b), 2)])
    except Exception as e:
        utils.log(f'  ! 写 pe_monthly.csv 失败: {e}')
    return series
