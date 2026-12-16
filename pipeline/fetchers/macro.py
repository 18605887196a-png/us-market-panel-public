"""宏观：Fed H.15 利率 + FRED 信用利差。

FRED 快照仅用于本地私用补数：须有官方 series 页面证据和实际抓取时间，
并明确标记无法自动刷新。ICE BofA 系列含第三方版权数据，不应公开分发。
"""
import csv
import datetime as dt
import html
from html.parser import HTMLParser
import json
import math
import os
import re

import config
import utils

FRED_SERIES = {
    'HY_OAS': ('BAMLH0A0HYM2', '高收益债利差'),
    'IG_OAS': ('BAMLC0A0CM', '投资级债利差'),
    'REAL_10Y': ('DFII10', '10年实际利率'),
}
FRED_PAGE_URL = 'https://fred.stlouisfed.org/series/{sid}'
FRED_TIMEOUT = 7
H15_TIMEOUT = 8
FRED_SNAPSHOT_PATH = os.path.join(config.DATA, 'fred_page_snapshots.json')
_PRIVATE_SERIES = {'BAMLH0A0HYM2', 'BAMLC0A0CM'}


class _TableParser(HTMLParser):
    """Collect table cells while retaining whether each cell is a header."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []
        self._row = None
        self._cell = None
        self._cell_tag = None

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag == 'tr':
            self._row = []
        elif tag in ('td', 'th') and self._row is not None:
            self._cell, self._cell_tag = [], tag
        elif tag == 'br' and self._cell is not None:
            self._cell.append(' ')

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in ('td', 'th') and self._cell is not None:
            text = ' '.join(''.join(self._cell).split())
            self._row.append((self._cell_tag, html.unescape(text)))
            self._cell, self._cell_tag = None, None
        elif tag == 'tr' and self._row is not None:
            self.rows.append(self._row)
            self._row = None


def _parse_header_date(text, inherited_year=None):
    """Parse dates such as '2026 Dec 11', with an optional inherited year."""
    text = re.sub(r'\s+', ' ', html.unescape(text)).strip()
    match = re.search(r'(?:(20\d{2})\s+)?([A-Za-z]{3,9})\s+(\d{1,2})\b', text)
    if not match:
        return None, inherited_year
    year = int(match.group(1)) if match.group(1) else inherited_year
    month_text, day_text = match.group(2), match.group(3)
    try:
        month = dt.datetime.strptime(month_text[:3].title(), '%b').month
        day = int(day_text)
        if year is None:
            return None, inherited_year
        date = dt.date(int(year), month, day)
        return date.isoformat(), int(year)
    except (ValueError, TypeError):
        return None, inherited_year


def _h15_dates(rows):
    """Return column dates from actual table headers, including year rollovers."""
    candidates = []
    for row in rows:
        headers = [text for tag, text in row if tag == 'th' and
                   re.search(r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)', text, re.I)]
        if headers and any(re.search(r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)', h, re.I)
                           for h in headers):
            candidates.append(headers)
    if not candidates:
        return []
    # Use the most complete header row. Each date is attached to its own column;
    # omitted years inherit only from the preceding header cell, never from today.
    headers = max(candidates, key=lambda r: sum(bool(re.search(r'\d', x)) for x in r))
    dates, year, previous_month = [], None, None
    for text in headers:
        month_match = re.search(r'\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)', text, re.I)
        explicit_year = re.search(r'\b(20\d{2})\b', text)
        if month_match and not explicit_year and year is not None:
            current_month = dt.datetime.strptime(month_match.group(1).title(), '%b').month
            # H.15 columns are chronological trading observations. A move from
            # January back to December means the older column belongs to last year.
            if previous_month is not None and current_month > previous_month:
                year -= 1
        parsed, new_year = _parse_header_date(text, year)
        dates.append(parsed)
        year = new_year
        if month_match:
            previous_month = dt.datetime.strptime(month_match.group(1).title(), '%b').month
    return dates


def _last_valid(values, dates):
    observations = []
    for index, raw in enumerate(values):
        value_text = raw.strip().replace(',', '')
        if index >= len(dates) or not dates[index] or value_text.lower() in ('', 'n.a.', 'n/a', '.', '-'):
            continue
        try:
            value = float(value_text)
            if math.isfinite(value):
                observations.append((dates[index], value))
        except (TypeError, ValueError):
            continue
    return max(observations, key=lambda item: item[0]) if observations else (None, None)


def fetch_h15():
    """Fetch Fed H.15 and return each 10-year series with its own observation date."""
    url = config.URL['fred_h15']
    try:
        markup = utils.http_get(url, timeout=H15_TIMEOUT, retries=0)
    except TypeError:  # tolerate simple injected/test HTTP callables
        markup = utils.http_get(url, timeout=H15_TIMEOUT)
    if not markup:
        return None
    release = re.search(r'Release date:\s*([A-Z][a-z]+ \d{1,2}, \d{4})', markup, re.I)
    parser = _TableParser()
    parser.feed(markup)
    dates = _h15_dates(parser.rows)
    nominal = real = None
    inflation_indexed = False
    for row in parser.rows:
        cells = [text.strip() for _, text in row]
        if not cells:
            continue
        row_text = ' '.join(cells).casefold()
        if any('inflation indexed' in cell.casefold() for cell in cells):
            inflation_indexed = True
            continue
        if not any(cell.casefold() == '10-year' for cell in cells):
            continue
        # The series label can be in a separate cell before the first value.
        label_index = next(i for i, cell in enumerate(cells) if cell.casefold() == '10-year')
        vals = cells[label_index + 1:]
        result = _last_valid(vals, dates)
        if inflation_indexed:
            if real is None:
                real = result
        elif nominal is None:
            nominal = result

    nominal_date, nominal_value = nominal or (None, None)
    real_date, real_value = real or (None, None)
    result = {
        'release_date': release.group(1) if release else None,
        'date': nominal_date,  # legacy alias; nominal observation date only
        'nominal_date': nominal_date,
        'real_date': real_date,
        'nominal_10y': nominal_value,
        'real_10y': real_value,
        'trading_days': dates,
        'source': url,
    }
    # A breakeven requires matching observation dates; never subtract mismatched days.
    if nominal_value is not None and real_value is not None and nominal_date == real_date:
        result['breakeven'] = round(nominal_value - real_value, 2)
    return result if nominal_value is not None or real_value is not None else None


def _coerce_now(now=None):
    if now is None:
        return dt.datetime.now(dt.timezone.utc)
    if isinstance(now, str):
        try:
            now = dt.datetime.fromisoformat(now.replace('Z', '+00:00'))
        except ValueError:
            now = dt.date.fromisoformat(now)
    if isinstance(now, dt.date) and not isinstance(now, dt.datetime):
        return dt.datetime.combine(now, dt.time.max, tzinfo=dt.timezone.utc)
    if now.tzinfo is None:
        return now.replace(tzinfo=dt.timezone.utc)
    return now


def _retrieved_at(now=None):
    return _coerce_now(now).astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _validate_observation_date(value, now=None):
    try:
        parsed = dt.date.fromisoformat(str(value).strip()[:10])
    except (TypeError, ValueError):
        return None
    if parsed > _coerce_now(now).date():
        return None
    return parsed.isoformat()


def parse_fred_csv(text, sid, now=None):
    """Parse FRED CSV headers (DATE or observation_date) and validate dates/values."""
    if not text:
        return None
    try:
        rows = list(csv.reader(text.splitlines()))
    except (csv.Error, TypeError):
        return None
    if not rows:
        return None
    header = [field.strip().lstrip('\ufeff').casefold() for field in rows[0]]
    date_col = next((i for i, name in enumerate(header)
                     if name in ('date', 'observation_date')), None)
    value_col = next((i for i, name in enumerate(header)
                      if i != date_col and name in (sid.casefold(), 'value', 'observation_value')), None)
    if date_col is None:
        return None
    if value_col is None:
        value_col = next((i for i in range(len(header)) if i != date_col), None)
    if value_col is None:
        return None
    observations = []
    for row in rows[1:]:
        if max(date_col, value_col) >= len(row):
            continue
        observation_date = _validate_observation_date(row[date_col], now)
        raw = row[value_col].strip()
        if observation_date is None or raw.lower() in ('', '.', 'nan', 'na', 'n/a', 'null'):
            continue
        try:
            value = float(raw.replace(',', ''))
            if math.isfinite(value):
                observations.append((observation_date, value))
        except ValueError:
            continue
    if not observations:
        return None
    observations.sort(key=lambda pair: pair[0])
    latest_date, latest = observations[-1]
    return {
        'latest': latest,
        'date': latest_date,
        'observation_date': latest_date,
        'prev': observations[-2][1] if len(observations) > 1 else None,
        'source': 'FRED CSV',
        'source_url': config.URL['fred_csv'].format(sid=sid),
        'retrieved_at': _retrieved_at(now),
        'refresh_status': 'automatically fetched',
        'automatic_refresh': True,
        'private_use_only': sid in _PRIVATE_SERIES,
    }


def _parse_fred_page(markup, sid, now=None):
    """Extract explicitly paired date/value observations from an official series page."""
    if not markup:
        return None
    observations = []
    # FRED embeds graph observations as date/value objects in some page variants.
    for match in re.finditer(
            r'["\'](?:date|observation_date)["\']\s*:\s*["\'](\d{4}-\d{2}-\d{2})["\']'
            r'\s*,\s*["\'](?:value|observation_value)["\']\s*:\s*["\']?(-?\d+(?:\.\d+)?)',
            markup, re.I):
        date = _validate_observation_date(match.group(1), now)
        value = float(match.group(2))
        if date and math.isfinite(value):
            observations.append((date, value))
    # Also accept a clearly tabular official page, pairing dates and numeric cells.
    if not observations:
        parser = _TableParser()
        parser.feed(markup)
        for row in parser.rows:
            vals = [text.strip() for tag, text in row if tag == 'td']
            if len(vals) < 2:
                continue
            date = _validate_observation_date(vals[0], now)
            try:
                value = float(vals[1].replace(',', ''))
            except ValueError:
                continue
            if date and math.isfinite(value):
                observations.append((date, value))
    if not observations:
        return None
    observations.sort(key=lambda pair: pair[0])
    date, value = observations[-1]
    return {
        'latest': value, 'date': date, 'observation_date': date,
        'prev': observations[-2][1] if len(observations) > 1 else None,
        'source': 'FRED official series page',
        'source_url': FRED_PAGE_URL.format(sid=sid),
        'retrieved_at': _retrieved_at(now),
        'refresh_status': 'automatically fetched from official series page',
        'automatic_refresh': True,
        'private_use_only': sid in _PRIVATE_SERIES,
    }


def _read_snapshot(sid, snapshot_path, now=None):
    """Read one locally retained official-page evidence snapshot (never a public feed)."""
    try:
        with open(snapshot_path, encoding='utf-8') as f:
            payload = json.load(f)
    except (OSError, ValueError, TypeError):
        return None
    record = payload.get(sid) if isinstance(payload, dict) else None
    if record is None and isinstance(payload, list):
        record = next((item for item in payload if isinstance(item, dict) and item.get('sid') == sid), None)
    if not isinstance(record, dict):
        return None
    date = _validate_observation_date(record.get('observation_date', record.get('date')), now)
    retrieved_at = record.get('retrieved_at') or record.get('captured_at')
    official_url = FRED_PAGE_URL.format(sid=sid)
    if (not date or not retrieved_at or
            not re.search(r'\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}', str(retrieved_at)) or
            record.get('source_url') != official_url):
        return None
    # Require a real, parseable capture timestamp and ensure it is not earlier than the observation.
    try:
        captured = dt.datetime.fromisoformat(str(retrieved_at).replace('Z', '+00:00'))
        if captured.tzinfo is None:
            captured = captured.replace(tzinfo=dt.timezone.utc)
        if captured.date() < dt.date.fromisoformat(date) or captured > _coerce_now(now):
            return None
        value = float(record.get('latest', record.get('value')))
        prev_raw = record.get('prev')
        prev = float(prev_raw) if prev_raw is not None else None
        if not math.isfinite(value) or (prev is not None and not math.isfinite(prev)):
            return None
    except (TypeError, ValueError, OverflowError):
        return None
    return {
        'latest': value, 'date': date, 'observation_date': date, 'prev': prev,
        'source': 'FRED official series page snapshot (local evidence)',
        'source_url': official_url,
        'retrieved_at': str(retrieved_at),
        'refresh_status': 'automatic refresh failed/unavailable; local snapshot not refreshed',
        'automatic_refresh': False, 'snapshot_only': True, 'stale': True,
        'private_use_only': sid in _PRIVATE_SERIES,
    }


def fetch_fred_series(sid, snapshot_path=None, now=None):
    """Fetch and validate a FRED series, then page and local-evidence fallbacks.

    Optional snapshot JSON format: {"DFII10": {"latest": 2.79,
    "observation_date": "YYYY-MM-DD", "retrieved_at": "ISO timestamp",
    "source_url": "https://fred.stlouisfed.org/series/DFII10"}}.
    Snapshot timestamps must reflect when the official page evidence was actually
    retrieved; a snapshot is marked stale/non-auto-refreshable in the result.
    """
    csv_url = config.URL['fred_csv'].format(sid=sid)
    try:
        text = utils.http_get(csv_url, timeout=FRED_TIMEOUT, retries=0)
    except TypeError:
        text = utils.http_get(csv_url, timeout=FRED_TIMEOUT)
    result = parse_fred_csv(text, sid, now=now)
    if result:
        return result

    page_url = FRED_PAGE_URL.format(sid=sid)
    try:
        markup = utils.http_get(page_url, timeout=FRED_TIMEOUT, retries=0)
    except TypeError:
        markup = utils.http_get(page_url, timeout=FRED_TIMEOUT)
    result = _parse_fred_page(markup, sid, now=now)
    if result:
        return result
    return _read_snapshot(sid, snapshot_path or FRED_SNAPSHOT_PATH, now=now)


def fetch_credit(snapshot_path=None):
    """Fetch credit/rate series; unavailable series are omitted, never replaced by old values."""
    out = {}
    for key, (sid, label) in FRED_SERIES.items():
        data = fetch_fred_series(sid, snapshot_path=snapshot_path)
        if data:
            out[key] = {**data, 'label': label, 'sid': sid}
    return out or None


def fetch_all_macro():
    return {'h15': fetch_h15(), 'credit': fetch_credit()}
