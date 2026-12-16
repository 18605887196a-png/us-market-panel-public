"""DQYDJ S&P 500 monthly price-to-sales (TTM) candidate.

This is a monthly-average, quarterly-sales-derived estimate, not an official or
same-day closing valuation. A private cache is used so rejected responses can
never replace the last independently validated observation.
"""
from __future__ import annotations

import datetime as _dt
import html as _html
import json
import math
import os
import re
import tempfile
from pathlib import Path
from typing import Callable, Optional
from zoneinfo import ZoneInfo

import config
import utils

SOURCE_URL = "https://dqydj.com/sp-500-ps-ratio/"
CACHE_NAME = "dqydj_ps_monthly.json"
BJT = ZoneInfo("Asia/Shanghai")

# Explicitly dated bootstrap point supplied and reviewed for this task. It is
# never refreshed or cached as an automatically fetched observation.
STATIC_SAMPLE = {
    "value": 3.37,
    "month": "2026-11",
    "price": 7390.204000,
    "sales": 2192.80,
    "source_updated_at": "2026-12-06",
    "source": "DQYDJ S&P 500 Price to Sales Ratio",
    "source_url": SOURCE_URL,
    "method": (
        "Monthly average S&P 500 closing price divided by trailing-12-month "
        "sales per share. Leading-edge 2026 quarterly denominator is an "
        "approximation/extension, inferred via factsheet P/S and not an official value."
    ),
    "retrieved_at": None,
    "stale": True,
    "static_fallback": True,
    "needs_manual_verification": True,
    "status_reason": "静态样本；未能确认实时页面，需人工核验；此静态值不会自动更新。",
}


class _ParseError(ValueError):
    pass


def _now_bjt(now=None):
    if now is None:
        return _dt.datetime.now(BJT)
    if isinstance(now, _dt.date) and not isinstance(now, _dt.datetime):
        return _dt.datetime.combine(now, _dt.time(), BJT)
    if now.tzinfo is None:
        return now.replace(tzinfo=BJT)
    return now.astimezone(BJT)


def _latest_complete_month(now=None):
    # Index is a US-market series: Beijing can enter a new month while the
    # previous month is still in progress in New York. Fail closed then.
    today = _now_bjt(now).astimezone(ZoneInfo('America/New_York')).date()
    first = today.replace(day=1)
    previous = first - _dt.timedelta(days=1)
    return previous.strftime("%Y-%m")


def _visible_text(fragment):
    fragment = re.sub(r"<(script|style)\b[^>]*>.*?</\1\s*>", " ", fragment,
                      flags=re.I | re.S)
    fragment = re.sub(r"<br\b[^>]*>|</(?:p|div|li|tr|td|th|h[1-6])\s*>", " ", fragment,
                      flags=re.I)
    text = _html.unescape(re.sub(r"<[^>]*>", " ", fragment))
    return re.sub(r"[\s\u00a0\u2000-\u200b\u202f]+", " ", text).strip()


def _number(text, currency=False):
    text = text.strip().replace(",", "").replace("−", "-")
    if currency:
        text = text.replace("$", "").strip()
    if not re.fullmatch(r"[+]?(?:\d+(?:\.\d*)?|\.\d+)", text):
        raise _ParseError("表格数值格式无效")
    try:
        value = float(text)
    except (TypeError, ValueError, OverflowError):
        raise _ParseError("表格数值无法解析")
    if not math.isfinite(value) or value <= 0:
        raise _ParseError("表格数值必须为有限正数")
    return value


def _month_key(text):
    match = re.fullmatch(r"(\d{1,2})-(\d{4})", text.strip())
    if not match:
        raise _ParseError("月份必须是 MM-YYYY 格式")
    month, year = int(match.group(1)), int(match.group(2))
    try:
        date = _dt.date(year, month, 1)
    except ValueError:
        raise _ParseError("月份日期不合法")
    if year < 1946:
        raise _ParseError("月份早于该月度序列起点")
    return date.strftime("%Y-%m")


def _table_rows(raw):
    tables = []
    for attrs, body in re.findall(r"<table\b([^>]*)>(.*?)</table\s*>", raw, flags=re.I | re.S):
        cls = re.search(r"\bclass\s*=\s*(['\"])(.*?)\1", attrs, flags=re.I | re.S)
        if cls and "sp500-ps-enhanced" in cls.group(2).split():
            tables.append(body)
    if len(tables) != 1:
        raise _ParseError("未能唯一确认 table.sp500-ps-enhanced")

    rows = []
    header_seen = False
    for row_html in re.findall(r"<tr\b[^>]*>(.*?)</tr\s*>", tables[0], flags=re.I | re.S):
        cells = []
        for cell_html in re.findall(r"<(?:td|th)\b[^>]*>(.*?)</(?:td|th)\s*>", row_html,
                                    flags=re.I | re.S):
            cells.append(_visible_text(cell_html))
        if not cells:
            continue
        normalized = [re.sub(r"\s+", " ", cell).strip().lower() for cell in cells]
        if normalized == ["month", "index average", "ttm sales/sh", "price/sales"]:
            if header_seen:
                raise _ParseError("目标表格出现重复表头")
            header_seen = True
            continue
        if len(cells) >= 4 and re.fullmatch(r"\d{1,2}-\d{4}", cells[0].strip()):
            if len(cells) != 4:
                raise _ParseError("月度数据行列数不是四列")
            rows.append(cells)
    if not header_seen:
        raise _ParseError("目标表格表头与 Month/Index Average/TTM Sales/Sh/Price/Sales 不符")
    if not rows:
        raise _ParseError("目标表格没有月度数据行")
    return rows


def _parse_dqydj_ps(raw, now=None):
    if not isinstance(raw, str) or len(raw) < 100:
        raise _ParseError("DQYDJ 页面为空或响应过短")

    plain = _visible_text(raw)
    lower = plain.lower()
    # Exact semantic evidence from the page's methodology: the index is the
    # monthly average close, denominator is TTM revenue, and leading quarters
    # extend last known sales forward (i.e. a forward-filled approximation).
    required = (
        ("average closing price in a given month", "页面未确认指数为月内平均收盘价"),
        ("trailing 12-month", "页面未确认销售分母为 trailing 12-month/TTM"),
        ("(ttm) revenues", "页面未确认分母为TTM收入"),
        ("leading edge quarters", "页面缺少领先季度估算说明"),
        ("extends the last known sales data forward", "页面缺少沿用最近已知销售数据的近似方法"),
        ("the newest quarters are derived from the fact sheet's price-to-sales ratio and are approximate", "页面缺少最新季度由事实表P/S反推近似的说明"),
        ("last 'full month' of sales data", "页面未确认最后数据点为完整月"),
    )
    for phrase, reason in required:
        if phrase not in lower:
            raise _ParseError(reason)

    rows = _table_rows(raw)
    parsed = []
    for row in rows:
        month = _month_key(row[0])
        price = _number(row[1])
        sales = _number(row[2], currency=True)
        value = _number(row[3])
        parsed.append({"month": month, "price": price, "sales": sales, "value": value})

    months = [row["month"] for row in parsed]
    if len(set(months)) != len(months):
        raise _ParseError("月度数据存在重复月份")
    if months != sorted(months):
        raise _ParseError("月度数据未按时间递增排列")
    latest = parsed[-1]
    # Historical rows are retained by the publisher despite legacy revisions;
    # compare the candidate row that would actually be served. Published P/S
    # is rounded to two decimals, so allow the conventional half-cent interval.
    if abs(latest["price"] / latest["sales"] - latest["value"]) > 0.0050000001:
        raise _ParseError(f"{latest['month']} 的 P/S 与指数月均价/TTM销售分母不匹配")
    max_month = _latest_complete_month(now)
    if latest["month"] > max_month:
        raise _ParseError(f"最后数据月 {latest['month']} 晚于美东时区下的最后完整月 {max_month}")

    # Page's own date stamp is separate from the observation month. Require and
    # validate it; never substitute it for the row's actual observation month.
    update_match = re.search(r"Data last updated:\s*([A-Z][a-z]{2}\s+\d{1,2},\s+\d{4})", plain,
                             flags=re.I)
    if not update_match:
        raise _ParseError("页面缺少 Data last updated 来源更新时间")
    try:
        source_updated = _dt.datetime.strptime(update_match.group(1), "%b %d, %Y").date()
    except ValueError:
        raise _ParseError("页面来源更新时间日期不合法")
    if source_updated > _now_bjt(now).date():
        raise _ParseError("页面来源更新时间晚于抓取时北京时间日期")

    check_time = _now_bjt(now).strftime("%Y-%m-%d %H:%M:%S")
    return {
        "value": latest["value"],
        "month": latest["month"],
        "price": latest["price"],
        "sales": latest["sales"],
        "source_updated_at": source_updated.isoformat(),
        "checked_at": check_time,
        "retrieved_at": check_time,
        "stale": False,
        "static_fallback": False,
        "needs_manual_verification": False,
        "status_reason": "",
        "source": "DQYDJ S&P 500 Price to Sales Ratio",
        "source_url": SOURCE_URL,
        "method": (
            "Monthly average S&P 500 closing price / trailing-12-month sales per share; "
            "the page says leading-edge quarters extend the last known sales data forward. "
            "The current/latest 2026-quarter denominator is approximate (factsheet P/S-derived), "
            "not an official or same-day closing valuation."
        ),
        "rows_validated": len(parsed),
    }


def parse_dqydj_ps(raw, now=None):
    """Pure parser: return the latest validated complete-month record or None."""
    try:
        return _parse_dqydj_ps(raw, now=now)
    except (_ParseError, TypeError, ValueError, OverflowError):
        return None


def _cache_file(cache_path=None):
    if cache_path is not None:
        return Path(cache_path)
    return Path(config.DATA) / "cache" / CACHE_NAME


def _read_cache(path, now=None):
    try:
        with path.open(encoding="utf-8") as f:
            payload = json.load(f)
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict):
            return None
        month = data.get("month")
        if not isinstance(month, str) or not re.fullmatch(r"\d{4}-\d{2}", month):
            return None
        year, mon = (int(part) for part in month.split("-"))
        _dt.date(year, mon, 1)
        if month > _latest_complete_month(now):
            return None
        price = _number(str(data.get("price", "")))
        sales = _number(str(data.get("sales", "")))
        value = _number(str(data.get("value", "")))
        if abs(price / sales - value) > 0.0050000001:
            return None
        if data.get("static_fallback"):
            return None
        return data
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError, OverflowError):
        return None


def _write_cache(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"saved_at": data["retrieved_at"], "data": data}
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporary, path)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass


def fetch_dqydj_ps(fetcher: Optional[Callable] = None, cache_path=None, now=None):
    """Fetch and verify DQYDJ monthly P/S; preserve validated cache on every failure.

    Args:
        fetcher: Optional test/integration callable accepting SOURCE_URL and
            returning HTML text. Defaults to this repository's utils.http_get.
        cache_path: Optional independent cache path (primarily for tests).
        now: Optional datetime override for deterministic tests; interpreted in
            Beijing time when naive.

    Returns the latest observation dictionary using ``value``/``month`` plus
    provenance, methodology, retrieval/freshness and failure fields. This
    monthly estimate is never presented as an official or same-day close.
    """
    path = _cache_file(cache_path)
    checked_at = _now_bjt(now).strftime("%Y-%m-%d %H:%M:%S")
    cached = _read_cache(path, now=now)
    failure = ""
    try:
        if fetcher is None:
            raw = utils.http_get(SOURCE_URL, timeout=getattr(config, "TIMEOUT", 20), retries=1)
            if not raw:
                failure = utils.last_http_error(SOURCE_URL) or "DQYDJ 页面请求失败或返回空响应"
        else:
            raw = fetcher(SOURCE_URL)
            if not raw:
                failure = "DQYDJ 页面请求失败或返回空响应"
        if raw:
            fresh = _parse_dqydj_ps(raw, now=now)
            if cached and fresh["month"] < cached["month"]:
                raise _ParseError(
                    f"新抓取月份 {fresh['month']} 早于最新已验证缓存月份 {cached['month']}；拒绝回退"
                )
            _write_cache(path, fresh)
            return fresh
    except Exception as exc:
        failure = str(exc) or type(exc).__name__

    if cached:
        result = dict(cached)
        result.update({"checked_at": checked_at, "stale": True, "static_fallback": False,
                       "needs_manual_verification": False, "status_reason": failure or "本次抓取失败"})
        return result

    result = dict(STATIC_SAMPLE)
    result.update({"checked_at": checked_at,
                   "status_reason": (
                       f"静态样本；需人工核验；此静态值不会自动更新。最近抓取失败：{failure}"
                       if failure else STATIC_SAMPLE["status_reason"]
                   )})
    return result
