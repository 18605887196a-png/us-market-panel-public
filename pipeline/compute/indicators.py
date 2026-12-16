"""计算：乖离率与历史分位、PE 多窗口分位。"""
import datetime


def _to_date(s):
    return datetime.datetime.strptime(s[:10], '%Y-%m-%d')


def moving_deviation(series, window):
    """series: [(date, close), ...] 已按日期升序。返回与 series 等长的乖离率列表（前 window-1 个为 None）。"""
    out = [None] * len(series)
    if len(series) < window:
        return out
    closes = [c for _, c in series]
    running = 0.0
    for i, c in enumerate(closes):
        running += c
        if i >= window:
            running -= closes[i - window]
        if i >= window - 1:
            ma = running / window
            out[i] = (c / ma - 1) * 100 if ma else None
    return out


def deviation_stats(series, start_date=None, windows=(60, 200)):
    """算当前乖离率 + 历史分位。分位＝历史中低于当前值的比例。"""
    if len(series) < max(windows) + 5:
        return None
    out = {'close': series[-1][1], 'asof': series[-1][0], 'count': len(series)}
    for w in windows:
        devs = moving_deviation(series, w)
        # 分位统计窗口
        pairs = []
        for (d, _c), dv in zip(series, devs):
            if dv is None:
                continue
            if start_date and d < start_date:
                continue
            pairs.append(dv)
        cur = devs[-1]
        if cur is None or not pairs:
            out[f'dev{w}'] = None
            out[f'p{w}'] = None
            continue
        below = sum(1 for x in pairs if x < cur)
        out[f'dev{w}'] = round(cur, 2)
        out[f'p{w}'] = round(below / len(pairs) * 100, 1)
        out[f'n{w}'] = len(pairs)
    return out


def pe_percentile(monthly, current_pe, window_years):
    """monthly: [(YYYY-MM-DD, pe), ...]。返回该窗口内低于当前 PE 的月份占比。"""
    if not monthly or current_pe is None:
        return None
    monthly = sorted(monthly)
    if window_years >= 999:
        sub = monthly
        start = monthly[0][0]
    else:
        last = _to_date(monthly[-1][0])
        try:
            start_dt = last.replace(year=last.year - window_years)
        except ValueError:
            start_dt = last.replace(year=last.year - window_years, day=28)
        start = start_dt.strftime('%Y-%m-%d')
        sub = [x for x in monthly if x[0] >= start]
    if len(sub) < 5:
        return None
    vals = [v for _, v in sub]
    below = sum(1 for v in vals if v < current_pe)
    return {
        'pct': round(below / len(vals) * 100, 1),
        'n': len(vals),
        'min': round(min(vals), 2),
        'max': round(max(vals), 2),
        'median': round(sorted(vals)[len(vals) // 2], 2),
        'start': start,
    }


def pe_all_windows(monthly, current_pe, windows):
    out = {}
    for key, years in windows:
        r = pe_percentile(monthly, current_pe, years)
        if r:
            out[key] = r
    return out


def term_structure(vix, vix3m):
    if not vix or not vix3m:
        return None
    return round(vix / vix3m, 3)