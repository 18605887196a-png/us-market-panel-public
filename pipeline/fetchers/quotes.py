"""美股行情：读取最近已完成交易日的日线收盘，实时快照不进入面板。"""
import json
import re
import subprocess
from datetime import datetime, time, timezone
from html import unescape
import math
from urllib.parse import quote
import urllib.request
from zoneinfo import ZoneInfo

import config
import utils
from fetchers.history import latest_completed_session

# AkShare/Sina 美股日线所用的指数代码；ETF 使用 ticker 本身。
INDEX_DAILY_SYMBOL = {'INX': '.INX', 'IXIC': '.IXIC', 'DJI': '.DJI'}
YAHOO_DAILY = {
    'INX': ('^GSPC', 'America/New_York', '16:00', 'INDEX'),
    'IXIC': ('^IXIC', 'America/New_York', '16:00', 'INDEX'),
    'DJI': ('^DJI', 'America/New_York', '16:00', 'INDEX'),
    'RUT': ('^RUT', 'America/New_York', '16:00', 'INDEX'),
    'STOXX': ('^STOXX', 'Europe/Zurich', '17:30', 'INDEX'),
    **{sym: (sym, 'America/New_York', '16:00', 'ETF') for sym in (
        'UUP', 'TLT', 'LQD', 'GLD', 'IEF', 'HYG', 'XLK', 'XLE', 'XLI',
        'XLC', 'XLF', 'XLP', 'XLB', 'XLU', 'XLV', 'XLRE', 'XLY')},
}


def classify_quote_time(value):
    """用于识别旧缓存的腾讯行情时段；盘中状态不会作为收盘数据使用。"""
    try:
        dt = datetime.strptime(str(value)[:19], '%Y-%m-%d %H:%M:%S')
    except (TypeError, ValueError):
        return '时间未识别'
    if dt.weekday() >= 5:
        return '休市/延迟行情'
    if dt.time() < time(9, 30):
        return '盘前'
    if dt.time() < time(16, 0):
        return '盘中'
    return '盘后'


def _fetch_daily_close(symbol, label, daily_symbol, cutoff):
    """拉取标的日线，只返回不晚于最近完整交易日上限的收盘价。"""
    try:
        import akshare as ak
        df = getattr(ak, 'stock_us_hist_sina', None) or ak.stock_us_daily
        df = df(symbol=daily_symbol)
        if df is None or df.empty or 'date' not in df.columns or 'close' not in df.columns:
            utils.log(f'  ! {symbol} 日线为空，未将盘中报价作为替代')
            return None
        rows = []
        for _, row in df.iterrows():
            day = str(row['date'])[:10]
            if day > cutoff:
                continue
            try:
                close = float(row['close'])
                if math.isfinite(close) and close > 0:
                    rows.append((day, close))
            except (TypeError, ValueError):
                continue
        rows.sort(key=lambda x: x[0])
        if not rows:
            utils.log(f'  ! {symbol} 没有截至 {cutoff} 的完整日线')
            return None
        day, close = rows[-1]
        prev = rows[-2][1] if len(rows) > 1 else None
        pct = round((close / prev - 1) * 100, 2) if prev else None
        return {
            'symbol': symbol,
            'name': label,
            'label': label,
            'close': close,
            'prev': prev,
            'pct': pct,
            'date': day,
            'time': f'{day} 16:00:00',
            'phase': '收盘',
            'source': 'AkShare日线',
        }
    except ImportError:
        utils.log('  ! 未安装 akshare，无法取得完整日线收盘')
    except Exception as e:
        utils.log(f'  ! {symbol} 日线抓取失败: {str(e)[:100]}')
    return None


def _fetch_yahoo_daily_close(symbol, label, cutoff):
    """从 Yahoo Finance 日线读取真实指数或ETF收盘，不使用盘中报价。"""
    yahoo_symbol, market_tz, close_at, instrument_type = YAHOO_DAILY[symbol]
    url = (f'https://query2.finance.yahoo.com/v8/finance/chart/'
           f'{quote(yahoo_symbol, safe="")}?range=1mo&interval=1d')
    try:
        command = [
            'curl', '--http1.1', '-sS', '-L', '--fail',
            '--max-time', str(config.TIMEOUT),
            '-A', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
            '-H', 'Referer: https://finance.yahoo.com/',
            '-H', 'Accept: application/json', url,
        ]
        response = subprocess.run(
            command, capture_output=True, timeout=config.TIMEOUT + 5, check=False)
        if response.returncode:
            error = response.stderr.decode('utf-8', 'replace').strip()
            raise RuntimeError(error or f'curl exit {response.returncode}')
        payload = json.loads(response.stdout.decode('utf-8'))
        chart = (payload or {}).get('chart') or {}
        result = (chart.get('result') or [None])[0]
        meta = result.get('meta', {}) if result else {}
        if (not result or meta.get('symbol') != yahoo_symbol
                or meta.get('instrumentType') != instrument_type):
            utils.log(f'  ! {symbol} Yahoo Finance 日线为空或代码/类型不匹配')
            return None
        timestamps = result.get('timestamp') or []
        closes = ((result.get('indicators') or {}).get('quote') or [{}])[0].get('close') or []
        zone = ZoneInfo(market_tz)
        rows = []
        for stamp, raw_close in zip(timestamps, closes):
            if raw_close is None:
                continue
            try:
                day = datetime.fromtimestamp(int(stamp), timezone.utc).astimezone(zone).date().isoformat()
                close = float(raw_close)
                if day <= cutoff and math.isfinite(close) and close > 0:
                    rows.append((day, close))
            except (TypeError, ValueError, OSError, OverflowError):
                continue
        rows.sort(key=lambda row: row[0])
        if not rows:
            utils.log(f'  ! {symbol} 没有截至 {cutoff} 的完整日线')
            return None
        day, close = rows[-1]
        prev = rows[-2][1] if len(rows) > 1 else None
        pct = round((close / prev - 1) * 100, 2) if prev else None
        hour, minute = (int(part) for part in close_at.split(':'))
        local_close = datetime.combine(
            datetime.fromisoformat(day).date(), time(hour, minute), tzinfo=zone)
        return {
            'symbol': symbol,
            'name': label,
            'label': label,
            'close': close,
            'prev': prev,
            'pct': pct,
            'date': day,
            'time': local_close.isoformat(timespec='seconds'),
            'phase': '收盘',
            'source': 'Yahoo Finance日线',
        }
    except Exception as e:
        utils.log(f'  ! {symbol} Yahoo Finance 日线抓取失败: {str(e)[:100]}')
        return None


def _fetch_investing_stoxx_daily_close(label, cutoff):
    """Yahoo日线滞后时，从Investing.com有日期的STOXX 600历史表回退。"""
    url = ('https://www.investing.com/indices/stoxx-600-historical-data'
           f'?end_date={cutoff}&st_date={cutoff}')
    try:
        request = urllib.request.Request(
            url, headers={
                'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 '
                              '(KHTML, like Gecko) Chrome/131.0 Safari/537.36',
                'Accept-Language': 'en-US,en;q=0.9',
                'Referer': 'https://www.investing.com/indices/stoxx-600-historical-data'})
        with urllib.request.urlopen(request, timeout=config.TIMEOUT) as response:
            page = response.read().decode('utf-8', 'replace')
        rows = []
        for row_html in re.findall(r'<tr\b[^>]*>(.*?)</tr>', page, re.S | re.I):
            date_match = re.search(r'<time\b[^>]*dateTime=["\']([^"\']+)', row_html, re.I)
            cells = [unescape(re.sub(r'<[^>]+>', '', cell)).replace('\xa0', ' ').strip()
                     for cell in re.findall(r'<td\b[^>]*>(.*?)</td>', row_html, re.S | re.I)]
            if not date_match or len(cells) < 2:
                continue
            try:
                day = datetime.strptime(date_match.group(1).strip(), '%b %d, %Y').date().isoformat()
                close = float(cells[1].replace(',', ''))
                if day <= cutoff and math.isfinite(close) and close > 0:
                    rows.append((day, close))
            except (TypeError, ValueError):
                continue
        rows.sort(key=lambda row: row[0])
        if not rows:
            utils.log(f'  ! STOXX Investing.com历史表没有截至 {cutoff} 的完整收盘')
            return None
        day, close = rows[-1]
        prev = rows[-2][1] if len(rows) > 1 else None
        pct = round((close / prev - 1) * 100, 2) if prev else None
        local_close = datetime.combine(
            datetime.fromisoformat(day).date(), time(17, 30), tzinfo=ZoneInfo('Europe/Zurich'))
        return {
            'symbol': 'STOXX', 'name': label, 'label': label, 'close': close,
            'prev': prev, 'pct': pct, 'date': day,
            'time': local_close.isoformat(timespec='seconds'), 'phase': '收盘',
            'source': 'Investing.com历史日线',
        }
    except Exception as e:
        utils.log(f'  ! STOXX Investing.com历史日线抓取失败: {str(e)[:100]}')
        return None


def fetch_all_quotes():
    """逐个抓取指数、宏观资产和行业 ETF 的完整日线收盘。"""
    cutoff = latest_completed_session()
    items = []
    for symbol, label in config.INDEX_QUOTES:
        items.append(('indices', symbol, label, INDEX_DAILY_SYMBOL.get(symbol, symbol)))
    for symbol, label in config.MACRO_ETFS:
        items.append(('macro', symbol, label, symbol))
    for symbol, label in config.SECTOR_ETFS:
        items.append(('sectors', symbol, label, symbol))

    grouped = {'indices': [], 'macro': [], 'sectors': []}
    found = {}
    # AkShare 依赖的底层运行时并非线程安全，必须串行抓取。
    for group, symbol, label, daily_symbol in items:
        if group == 'indices' and symbol in ('INX', 'RUT'):
            row = _fetch_yahoo_daily_close(symbol, label, cutoff)
        elif symbol == 'STOXX':
            row = _fetch_yahoo_daily_close(symbol, label, cutoff)
            if not row or row['date'] < cutoff:
                investing_row = _fetch_investing_stoxx_daily_close(label, cutoff)
                if investing_row and (not row or investing_row['date'] >= row['date']):
                    row = investing_row
        else:
            row = _fetch_daily_close(symbol, label, daily_symbol, cutoff)
            if not row or row['date'] < cutoff:
                if row:
                    utils.log(f'  ! {symbol} AkShare最新日线为 {row["date"]}，早于上限 {cutoff}；尝试Yahoo Finance')
                yahoo_row = _fetch_yahoo_daily_close(symbol, label, cutoff)
                if yahoo_row and (not row or yahoo_row['date'] > row['date']):
                    row = yahoo_row
        if row:
            if symbol == 'STOXX' and row.get('date') < cutoff:
                row['status_note'] = (
                    f"STOXX截至 {cutoff} 未取得可核实的完整收盘；保留最近有效交易日 "
                    f"{row['date']} 的收盘价，不以实时行情或搜索摘要替代。")
            grouped[group].append(row)
            found[symbol] = row
    grouped['sectors'].sort(
        key=lambda row: -(row['pct'] if row['pct'] is not None else -999))

    dates = sorted({row['date'] for rows in grouped.values() for row in rows})
    if len(found) < len(items):
        utils.log(f'  ! 完整收盘数据缺少 {len(items) - len(found)}/{len(items)} 个标的；缺项留空，不回退到盘中价')
    if dates:
        utils.log(f'  日线收盘日期范围：{dates[0]} ~ {dates[-1]}（最近完整交易日上限 {cutoff}）')
    return {
        **grouped,
        'raw': found,
        'asof': dates[-1] if dates else None,
        'source': 'AkShare / Yahoo Finance日线',
    }
