"""市场宽度：EODData 各指数成分股在 20/50/200 日均线上方的占比。

代码规则：{市场前缀}{均线后缀}，例如 S5TW = 标普500 高于20日均线。
注意：必须用 https，http 会返回空；日期在历史表第一行，顶部 LAST 可能是盘中延迟价。
"""
import re

import config
import utils


def _parse_page(html):
    """从 EODData 页面取历史表第一行（最新交易日）的收盘值。"""
    if not html or len(html) < 2000:
        return None
    rows = re.findall(r'<tr[^>]*>(.*?)</tr>', html, re.S)
    parsed = []
    for r in rows:
        cells = [re.sub(r'<[^>]+>', '', c).replace('&nbsp;', '').strip()
                 for c in re.findall(r'<td[^>]*>(.*?)</td>', r, re.S)]
        # 日期形如 "12 Nov 26"
        if len(cells) >= 5 and re.match(r'^\d{1,2} [A-Z][a-z]{2} \d{2}$', cells[0]):
            try:
                parsed.append((cells[0], float(cells[4])))
            except ValueError:
                continue
    if not parsed:
        return None
    return {'date_label': parsed[0][0], 'close': parsed[0][1],
            'prev': parsed[1][1] if len(parsed) > 1 else None}


def _to_iso(label):
    """'12 Nov 26' → '2026-11-12'"""
    import datetime
    try:
        dt = datetime.datetime.strptime(label, '%d %b %y')
        return dt.strftime('%Y-%m-%d')
    except Exception:
        return label


def fetch_breadth():
    """返回 {市场名: {'values': [...], 'codes': [...], 'date': 'YYYY-MM-DD'}}"""
    result = {}
    expected_date = None
    expected_suffixes = [suffix for suffix, _label in config.BREADTH_SUFFIX]
    for market in config.BREADTH_MARKETS:
        values, codes, dates = [], [], []
        for suffix, _label in config.BREADTH_SUFFIX:
            code = market['prefix'] + suffix
            url = config.URL['eoddata'].format(code=code)
            html = utils.http_get(url, referer='https://eoddata.com/')
            parsed = _parse_page(html)
            if parsed:
                values.append(parsed['close'])
                codes.append(code)
                dates.append(_to_iso(parsed['date_label']))
            else:
                utils.log(f'  ! 市场宽度缺少 {code}；不发布不完整快照')
                return None
        if (len(values) != len(expected_suffixes)
                or codes != [market['prefix'] + suffix for suffix in expected_suffixes]
                or len(set(dates)) != 1 or not dates[0]):
            utils.log(f'  ! {market["name"]} 市场宽度的指标池或数据日不一致：{dates}；不发布')
            return None
        market_date = dates[0]
        if expected_date is not None and market_date != expected_date:
            utils.log(f'  ! 市场宽度跨市场数据日不一致：{expected_date} / {market_date}；不发布')
            return None
        expected_date = market_date
        result[market['name']] = {
            'values': values,
            'codes': codes,
            'dates': dates,
            'date': market_date,
        }
    if len(result) != len(config.BREADTH_MARKETS) or expected_date is None:
        utils.log('  ! 市场宽度未覆盖完整市场池；不发布')
        return None
    utils.log(f'  市场宽度完整快照：{expected_date}，{len(result)} 个市场 × {len(expected_suffixes)} 项')
    return result


def panic_status(values, limits=None):
    """三项须同时低于阈值才算恐慌之极。"""
    limits = limits or config.BREADTH_PANIC_LIMITS
    valid = [v for v in values if isinstance(v, (int, float))]
    if len(valid) < 3:
        return '待核实'
    hits = sum(1 for v, lim in zip(values, limits) if isinstance(v, (int, float)) and v < lim)
    if hits == 3:
        return '恐慌之极'
    if hits == 0:
        return '无信号'
    return f'{hits}/3 项达标'
