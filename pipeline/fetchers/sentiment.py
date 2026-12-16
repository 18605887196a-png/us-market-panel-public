"""情绪：CNN 恐惧贪婪指数（含七项分项）。"""
import datetime
import re
from zoneinfo import ZoneInfo

import config
import utils

EASTERN = ZoneInfo('America/New_York')
UTC = datetime.timezone.utc


def timestamp_eastern(stamp):
    """解析CNN时间戳为美东时间；无时区的日期字符串不会被猜测。"""
    if stamp is None or stamp == '' or isinstance(stamp, bool):
        return None
    try:
        if isinstance(stamp, (int, float)) or re.fullmatch(r'-?\d+(?:\.\d+)?', str(stamp).strip()):
            value = float(stamp)
            seconds = value / 1000 if abs(value) >= 100_000_000_000 else value
            parsed = datetime.datetime.fromtimestamp(seconds, UTC)
        else:
            parsed = datetime.datetime.fromisoformat(str(stamp).strip().replace('Z', '+00:00'))
            if parsed.tzinfo is None or parsed.utcoffset() is None:
                return None
        return parsed.astimezone(EASTERN)
    except (ValueError, TypeError, OSError, OverflowError):
        return None


def _nth_weekday(year, month, weekday, n):
    first = datetime.date(year, month, 1)
    return first + datetime.timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def _last_weekday(year, month, weekday):
    last_day = (datetime.date(year + (month == 12), month % 12 + 1, 1)
                - datetime.timedelta(days=1))
    return last_day - datetime.timedelta(days=(last_day.weekday() - weekday) % 7)


def _easter_sunday(year):
    """Gregorian Easter date, used to identify the NYSE Good Friday closure."""
    a, b = year % 19, year // 100
    c, d, e = year % 100, b // 4, b % 4
    f, g = (b + 8) // 25, (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = (h + l - 7 * m + 114) % 31 + 1
    return datetime.date(year, month, day)


def _observed_fixed_holiday(day, observe_saturday=True):
    if day.weekday() == 5:
        return day - datetime.timedelta(days=1) if observe_saturday else None
    if day.weekday() == 6:
        return day + datetime.timedelta(days=1)
    return day


def _session_close_et(day):
    """Return the standard NYSE session close; unknown/closed dates fail closed.

    The deterministic calendar covers normal NYSE holidays and scheduled early
    closes from 1998 onward. It cannot know ad-hoc exchange closures announced
    after exceptional events; callers should treat those as an external caveat.
    """
    if not 1998 <= day.year <= 2050:
        return None, '交易日历覆盖范围外，收盘时间无法确认'
    if day.weekday() >= 5:
        return None, '周末非美股常规交易日'

    year = day.year
    holidays = set()
    new_year = datetime.date(year, 1, 1)
    observed_new_year = _observed_fixed_holiday(new_year, observe_saturday=False)
    if observed_new_year:
        holidays.add(observed_new_year)
    holidays.update((
        _nth_weekday(year, 1, 0, 3),   # Martin Luther King Jr. Day
        _nth_weekday(year, 2, 0, 3),   # Washington's Birthday
        _easter_sunday(year) - datetime.timedelta(days=2),
        _last_weekday(year, 5, 0),     # Memorial Day
        _nth_weekday(year, 9, 0, 1),   # Labor Day
        _nth_weekday(year, 11, 3, 4),  # Thanksgiving
        _observed_fixed_holiday(datetime.date(year, 7, 4)),
        _observed_fixed_holiday(datetime.date(year, 12, 25)),
    ))
    juneteenth = (datetime.date(year, 6, 19) if year >= 2022 else None)
    if juneteenth:
        holidays.add(_observed_fixed_holiday(juneteenth))
    holidays.discard(None)
    if day in holidays:
        return None, '该日期为美股休市日，暂无可确认的正式收盘'

    early_close_days = {
        _nth_weekday(year, 11, 3, 4) + datetime.timedelta(days=1),  # Friday after Thanksgiving
    }
    christmas_eve = datetime.date(year, 12, 24)
    if christmas_eve.weekday() < 5 and christmas_eve not in holidays:
        early_close_days.add(christmas_eve)
    independence_observed = _observed_fixed_holiday(datetime.date(year, 7, 4))
    if independence_observed:
        previous_session = independence_observed - datetime.timedelta(days=1)
        while previous_session.weekday() >= 5:
            previous_session -= datetime.timedelta(days=1)
        if previous_session not in holidays:
            early_close_days.add(previous_session)
    if day in early_close_days:
        return datetime.time(13, 0), ''
    return datetime.time(16, 0), ''


def component_close_status(stamp):
    """仅当CNN分项时间戳达到当日交易所正式收盘（含）才视为完整。"""
    eastern = timestamp_eastern(stamp)
    if eastern is None:
        return False, '来源时间缺失、格式无法识别或时区未知'
    close_time, calendar_note = _session_close_et(eastern.date())
    if close_time is None:
        return False, calendar_note
    close = eastern.replace(hour=close_time.hour, minute=close_time.minute,
                            second=0, microsecond=0)
    if eastern < close:
        return False, (f'来源快照早于当日{close_time:%H:%M}美东正式收盘'
                       + ('（提前收盘日）' if close_time < datetime.time(16, 0) else ''))
    return True, ''

# CNN 七项分项的中文名
COMPONENT_LABELS = {
    'market_momentum_sp500': '市场动量',
    'stock_price_strength': '股价强度',
    'stock_price_breadth': '市场宽度',
    'put_call_options': '看跌看涨期权',
    'market_volatility_vix': 'VIX 波动率',
    'market_volatility_vix_50': 'VIX 50日均',
    'junk_bond_demand': '高收益债需求',
    'safe_haven_demand': '避险需求',
}


def fetch_cnn():
    """返回 {score, rating, timestamp, previous_close, components:[...]}"""
    data = utils.http_get_json(config.URL['cnn'], referer='https://www.cnn.com/markets/fear-and-greed')
    if not data:
        return None
    fg = data.get('fear_and_greed') or {}
    comps = []
    raw = data.get('fear_and_greed') or {}
    # 分项在 data 根下，形如 {'market_momentum_sp500': {'rating':..,'score':..,'timestamp':..}}
    for key, label in COMPONENT_LABELS.items():
        blk = data.get(key)
        if isinstance(blk, dict):
            comps.append({
                'key': key,
                'label': label,
                'score': round(float(blk.get('score', 0)), 1),
                'rating': blk.get('rating', ''),
                'timestamp': blk.get('timestamp', ''),
                'is_complete_close': component_close_status(blk.get('timestamp'))[0],
            })
    return {
        'score': round(float(fg.get('score', 0)), 1),
        'rating': fg.get('rating', ''),
        'timestamp': fg.get('timestamp', ''),
        'previous_close': fg.get('previous_close'),
        'previous_1_week': fg.get('previous_1_week'),
        'previous_1_month': fg.get('previous_1_month'),
        'previous_1_year': fg.get('previous_1_year'),
        'components': comps,
    }


def rating_cn(rating):
    m = {
        'extreme fear': '极度恐惧', 'fear': '恐惧', 'neutral': '中性',
        'greed': '贪婪', 'extreme greed': '极度贪婪',
    }
    return m.get(str(rating).lower(), rating)
