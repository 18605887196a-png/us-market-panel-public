"""历史序列：仅保存已完成交易日的日线收盘价。

实时行情（如腾讯 quote 的 current 字段）只用于页面展示，绝不写入日线历史。
已有序列落后时，从 AkShare 日线补档；无法取得时保留旧历史并明确记录，不用盘中值顶替。
"""
import math
import json
import urllib.request
from datetime import datetime, time, timedelta, timezone
from urllib.parse import quote
from zoneinfo import ZoneInfo

import config
import utils

# akshare symbol 映射
AK_SYMBOL = {
    'history_spx.json': '.INX',
    'history_rsp.json': 'RSP',
    'history_eqwl.json': 'EQWL',
}
YAHOO_HISTORY_SYMBOL = {
    'history_spx.json': ('^GSPC', 'INDEX'),
    'history_rsp.json': ('RSP', 'ETF'),
    'history_eqwl.json': ('EQWL', 'ETF'),
}
MARKET_TZ = ZoneInfo('America/New_York')
# 收盘后留 15 分钟缓冲，避免收盘竞价/延迟行情被误认为完整日线。
CLOSE_FINALIZE_AFTER = time(16, 15)


def latest_completed_session(now=None):
    """最近已结束且过了缓冲期的美股交易日上限（不尝试推断节假日）。"""
    now = now or datetime.now(MARKET_TZ)
    if now.tzinfo is None:
        now = now.replace(tzinfo=MARKET_TZ)
    else:
        now = now.astimezone(MARKET_TZ)

    cutoff = now.date()
    if now.weekday() < 5 and now.time().replace(tzinfo=None) < CLOSE_FINALIZE_AFTER:
        cutoff -= timedelta(days=1)
    while cutoff.weekday() >= 5:
        cutoff -= timedelta(days=1)
    return cutoff.isoformat()


def _download_akshare(filename):
    """从 AkShare 取得日线历史；调用端会剔除最近尚未完成的交易日。"""
    try:
        import akshare as ak
    except ImportError:
        utils.log('  ! 未安装 akshare，无法补齐已完成交易日的日线收盘；保留现有历史')
        return []
    sym = AK_SYMBOL.get(filename)
    if not sym:
        return []
    try:
        fetch = getattr(ak, 'stock_us_hist_sina', None) or ak.stock_us_daily
        df = fetch(symbol=sym)
        df['date'] = df['date'].astype(str).str[:10]
        out = []
        for _, row in df.iterrows():
            try:
                close = float(row['close'])
                if math.isfinite(close) and close > 0:
                    out.append((str(row['date'])[:10], close))
            except (TypeError, ValueError, KeyError):
                continue
        return sorted(out)
    except Exception as e:
        utils.log(f'  ! akshare 下载 {sym} 日线失败: {str(e)[:100]}')
        return []


def _download_stooq(symbol):
    """备用历史源：stooq CSV（返回日线数据，可能不可用）。"""
    url = f'https://stooq.com/q/d/l/?s={symbol.lower()}.us&i=d'
    txt = utils.http_get(url)
    if not txt or 'Date' not in txt[:80]:
        return []
    out = []
    for line in txt.strip().split('\n')[1:]:
        p = line.split(',')
        if len(p) >= 5:
            try:
                close = float(p[4])
                if math.isfinite(close) and close > 0:
                    out.append((p[0][:10], close))
            except ValueError:
                continue
    return sorted(out)


def _download_yahoo_history(filename, cutoff, last_date=None):
    """从Yahoo Finance获取对应标的真实日线，补齐AkShare落后的历史尾部。"""
    symbol_info = YAHOO_HISTORY_SYMBOL.get(filename)
    if not symbol_info:
        return []
    symbol, instrument_type = symbol_info
    period1 = 0
    if last_date:
        start_day = datetime.fromisoformat(last_date).date() - timedelta(days=10)
        start_dt = datetime.combine(start_day, time.min).replace(tzinfo=timezone.utc)
        period1 = int(start_dt.timestamp())
    period2 = int(datetime.now(timezone.utc).timestamp()) + 86400
    url = (f'https://query2.finance.yahoo.com/v8/finance/chart/'
           f'{quote(symbol, safe="")}?period1={period1}&period2={period2}&interval=1d')
    try:
        request = urllib.request.Request(
            url, headers={
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                              '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
                'Referer': 'https://finance.yahoo.com/'})
        with urllib.request.urlopen(request, timeout=config.TIMEOUT) as response:
            payload = json.load(response)
        chart = (payload or {}).get('chart') or {}
        result = (chart.get('result') or [None])[0]
        meta = result.get('meta', {}) if result else {}
        if (not result or meta.get('symbol') != symbol
                or meta.get('instrumentType') != instrument_type):
            utils.log(f'  ! Yahoo Finance {symbol}历史日线为空或代码/类型不匹配')
            return []
        market_tz = ZoneInfo(meta.get('exchangeTimezoneName') or 'America/New_York')
        timestamps = result.get('timestamp') or []
        closes = ((result.get('indicators') or {}).get('quote') or [{}])[0].get('close') or []
        rows = []
        for stamp, raw_close in zip(timestamps, closes):
            if raw_close is None:
                continue
            try:
                day = datetime.fromtimestamp(int(stamp), timezone.utc).astimezone(market_tz).date().isoformat()
                close = float(raw_close)
                if day <= cutoff and math.isfinite(close) and close > 0:
                    rows.append((day, close))
            except (TypeError, ValueError, OSError, OverflowError):
                continue
        return sorted(rows)
    except Exception as e:
        utils.log(f'  ! Yahoo Finance {symbol}历史日线失败: {str(e)[:100]}')
        return []


def _download_yahoo_spx(cutoff, last_date=None):
    """兼容旧调用名：读取标普500真实指数日线。"""
    return _download_yahoo_history('history_spx.json', cutoff, last_date)


def _merge_daily(existing, downloaded, cutoff):
    """只合并日线源数据，并且绝不接受超过已完成交易日上限的日期。"""
    merged = {d: close for d, close in existing if d <= cutoff}
    existing_last = max(merged) if merged else None
    for d, close in downloaded:
        if d <= cutoff and (existing_last is None or d >= existing_last):
            merged[d] = close
    return sorted(merged.items())


def update_history(filename, update_daily=True):
    """清除未完成日期；需要补档时只使用日线源，不接收实时报价。"""
    cutoff = latest_completed_session()
    loaded = utils.load_history(filename)
    series = [(d, close) for d, close in loaded if d <= cutoff]
    removed = len(loaded) - len(series)
    if removed:
        utils.log(f'  清理 {filename} 中 {removed} 条超过最近完整交易日 {cutoff} 的记录')

    need_download = not series or series[-1][0] < cutoff
    if update_daily and need_download:
        if not series:
            utils.log(f'  首次下载 {filename} 的日线历史 ...')
        else:
            utils.log(f'  {filename} 历史截至 {series[-1][0]}，尝试补齐日线收盘至 {cutoff} ...')
        before = series[-1][0] if series else None
        downloaded = _download_akshare(filename)
        if downloaded:
            series = _merge_daily(series, downloaded, cutoff)
        # 有些日线源会返回非空但滞后的数据；按日期检查是否追到 cutoff，
        # 不再把“返回了旧数据”误当作补档成功。
        if not series or series[-1][0] < cutoff:
            yahoo_rows = _download_yahoo_history(filename, cutoff, before)
            if yahoo_rows:
                series = _merge_daily(series, yahoo_rows, cutoff)
        if filename == 'history_spx.json' and (not series or series[-1][0] < cutoff):
            stooq_rows = _download_stooq('^spx')
            if stooq_rows:
                series = _merge_daily(series, stooq_rows, cutoff)
        after = series[-1][0] if series else None
        if after and after != before:
            utils.log(f'  日线更新完成：{len(series)} 条，最新收盘日期 {after}')
        elif series and series[-1][0] < cutoff:
            utils.log(f'  ! 未取得新的日线收盘数据；历史仍截至 {series[-1][0]}，不使用盘中报价补位')

    if series:
        utils.save_history(filename, series)
    return series


def update_all(update_daily=True):
    """逐个标的清理未完成日期，并可选从日线源补齐；不接受 quote_map。"""
    out = {}
    for item in config.DEVIATION_SYMBOLS:
        fn = item['history']
        out[fn] = update_history(fn, update_daily=update_daily)
    return out
