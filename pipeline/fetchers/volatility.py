"""波动率：CBOE VIX / VIX3M / VXN，含期限结构比及全历史分位。"""
import csv
import datetime as dt
import io
import math
from zoneinfo import ZoneInfo

import config
import utils

_EASTERN = ZoneInfo('America/New_York')
_CLOSE_CONFIRM_TIME = dt.time(16, 30)


def _parse_csv(txt):
    """解析 CBOE 官方历史 CSV，返回全部有效 (ISO 日期, 收盘值) 记录。"""
    if not txt:
        return []
    try:
        rows = csv.reader(io.StringIO(txt.lstrip('\ufeff')))
        header = next(rows, None)
        if not header:
            return []
        indexes = {name.strip().upper(): i for i, name in enumerate(header)}
        if 'DATE' not in indexes or 'CLOSE' not in indexes:
            return []
        date_i = indexes['DATE']
        close_i = indexes['CLOSE']
    except (csv.Error, TypeError):
        return []

    out = []
    for parts in rows:
        if not parts or not any(part.strip() for part in parts):
            continue
        if max(date_i, close_i) >= len(parts):
            continue
        try:
            day = dt.datetime.strptime(parts[date_i].strip(), '%m/%d/%Y').date()
            close = float(parts[close_i].strip())
            if math.isfinite(close) and close > 0:
                out.append((day.isoformat(), close))
        except (ValueError, TypeError, OverflowError):
            continue
    out.sort(key=lambda row: row[0])
    return out


def _observed_fixed_holiday(year, month, day):
    holiday = dt.date(year, month, day)
    if holiday.weekday() == 5:
        return holiday - dt.timedelta(days=1)
    if holiday.weekday() == 6:
        return holiday + dt.timedelta(days=1)
    return holiday


def _nth_weekday(year, month, weekday, n):
    first = dt.date(year, month, 1)
    return first + dt.timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def _last_weekday(year, month, weekday):
    last = dt.date(year, month + 1, 1) - dt.timedelta(days=1) if month < 12 else dt.date(year, 12, 31)
    return last - dt.timedelta(days=(last.weekday() - weekday) % 7)


def _easter_sunday(year):
    """Gregorian Easter date; Good Friday is an NYSE/CBOE market holiday."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = (h + l - 7 * m + 114) % 31 + 1
    return dt.date(year, month, day)


def _market_holidays(year):
    """常规 NYSE/CBOE 全日休市日；未知临时休市会由日期不匹配显式报错。"""
    holidays = set()
    for y in (year - 1, year, year + 1):
        holidays.add(_observed_fixed_holiday(y, 1, 1))
        holidays.add(_nth_weekday(y, 1, 0, 3))       # Martin Luther King Jr. Day
        holidays.add(_nth_weekday(y, 2, 0, 3))       # Washington's Birthday
        holidays.add(_easter_sunday(y) - dt.timedelta(days=2))
        holidays.add(_last_weekday(y, 5, 0))         # Memorial Day
        if y >= 2022:
            holidays.add(_observed_fixed_holiday(y, 6, 19))  # Juneteenth
        holidays.add(_observed_fixed_holiday(y, 7, 4))
        holidays.add(_nth_weekday(y, 9, 0, 1))       # Labor Day
        holidays.add(_nth_weekday(y, 11, 3, 4))      # Thanksgiving
        holidays.add(_observed_fixed_holiday(y, 12, 25))
    return holidays


def _is_market_session(day):
    return day.weekday() < 5 and day not in _market_holidays(day.year)


def _latest_expected_close_date(now=None):
    """返回截至当前时刻可确认已结束的最近常规交易日，不采用当日盘中读数。"""
    if now is None:
        now = dt.datetime.now(_EASTERN)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=_EASTERN)
    else:
        now = now.astimezone(_EASTERN)

    day = now.date()
    if not (_is_market_session(day) and now.time() >= _CLOSE_CONFIRM_TIME):
        day -= dt.timedelta(days=1)
    while not _is_market_session(day):
        day -= dt.timedelta(days=1)
    return day.isoformat()


def _empty_percentile_fields(status, error=None):
    fields = {
        'percentile': None,
        'sample_count': None,
        'strict_less_count': None,
        'strict_less_ratio': None,
        'percentile_status': status,
    }
    if error:
        fields['percentile_error'] = error
    return fields


def fetch_series(now=None):
    """返回各序列官方收盘、最近260条history及全历史分位统计。

    percentile 为严格小于当前收盘值的观察比例（百分数，保留1位）；
    sample_count 覆盖 CSV 中截至最近可确认完整收盘的全部有效收盘观察。
    若 CSV 未覆盖到最近应有完整交易日，仍保留可用的收盘/history，
    但将分位字段置空并提供 percentile_error，不以盘中值补齐。
    """
    expected_date = _latest_expected_close_date(now)
    result = {}
    failures = []
    for key, sym, url in config.CBOE_SERIES:
        txt = utils.http_get(url)
        parsed = _parse_csv(txt)
        # 官方 CSV 的日期表示日收盘；排除纽约当地今天及未来日期，
        # 避免将可能的盘中/未来行混入 close、history 或分位样本。
        hist = [(day, close) for day, close in parsed if day <= expected_date]
        if not hist:
            error = f'{key} 官方 CSV 没有截至预期完整收盘日 {expected_date} 的有效收盘观察。'
            failures.append(error)
            continue

        duplicate_dates = len({day for day, _ in hist}) != len(hist)
        close_date, close = hist[-1]
        record = {
            'close': close,
            'prev': hist[-2][1] if len(hist) > 1 else None,
            'date': close_date,
            'last_close_date': close_date,
            'history': hist[-260:],
            'source': 'CBOE 官方历史 CSV',
            'source_url': url,
        }
        if close_date != expected_date:
            error = (f'{key} 官方 CSV 最新有效收盘为 {close_date}，无法证明其覆盖到最近应有的'
                     f'完整交易日 {expected_date}；分位统计未计算。')
            record.update(_empty_percentile_fields('failed', error))
            failures.append(error)
        elif duplicate_dates:
            error = f'{key} 官方 CSV 在截至 {expected_date} 的样本中存在重复日期，分位统计未计算。'
            record.update(_empty_percentile_fields('failed', error))
            failures.append(error)
        else:
            less_count = sum(value < close for _, value in hist)
            sample_count = len(hist)
            ratio = less_count / sample_count
            record.update({
                'percentile': round(ratio * 100, 1),
                'sample_count': sample_count,
                'strict_less_count': less_count,
                'strict_less_ratio': ratio,
                'percentile_status': 'ok',
            })
        result[key] = record

    if failures:
        result['status_note'] = '；'.join(failures)
    return result


def term_structure(vix, vix3m):
    """期限比 = VIX / VIX3M。<1 正挂（短期压力小），>1 倒挂（恐慌）。"""
    if not vix or not vix3m:
        return None
    return round(vix / vix3m, 3)
