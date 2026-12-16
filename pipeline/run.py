#!/usr/bin/env python3
"""美股技术分析 · 每日更新入口。

用法：
    python3 run.py              # 抓取 + 生成 output/us-market.html
    python3 run.py --no-history # 跳过历史序列更新（更快，但乖离率用旧数据）
    python3 run.py --out /path/to/page.html
"""
import argparse
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config
import utils
from fetchers import quotes, breadth, sentiment, volatility, valuation, macro, history, ps
from compute import indicators
from render import page


def collect(update_hist=True):
    data = {'meta': {'generated_at': utils.now_cn(), 'fetches': {}}}
    fetch_meta_lock = threading.Lock()

    def tracked_fetch(name, fn):
        started = time.monotonic()
        value, updated_at, stale = utils.fetch_with_cache(name, fn)
        with fetch_meta_lock:
            data['meta']['fetches'][name] = {'updated_at': updated_at, 'stale': stale}
        utils.log(f'  {name} 抓取耗时 {time.monotonic() - started:.1f}s' + ('（缓存/回退）' if stale else ''))
        return value

    utils.log('1/7 行情')
    # 独立日线缓存，避免旧版腾讯盘中 quotes.json 被当作收盘数据回退。
    q = tracked_fetch('daily_quotes', quotes.fetch_all_quotes)
    data['quotes'] = q

    utils.log('2/7 历史序列 + 乖离率')
    dev_rows = []
    # 历史只接受已完成交易日的日线收盘；腾讯实时行情只展示，不传入历史更新。
    # --no-history 仍会清除超过最近已完成交易日的记录，但不会下载补档。
    series_map = history.update_all(update_daily=update_hist)
    for item in config.DEVIATION_SYMBOLS:
        s = series_map.get(item['history']) or utils.load_history(item['history'])
        if not s:
            utils.log(f'  ! {item["name"]} 无历史数据，跳过')
            continue
        stats = indicators.deviation_stats(s, start_date=item['start'])
        if stats:
            dev_rows.append({'name': item['name'], 'start': item['start'], **stats})
    data['deviation'] = dev_rows
    data['meta']['deviation_updated_at'] = utils.now_cn()

    utils.log('3/7 市场宽度（独立来源并行阶段）')
    utils.log('4/7 CNN 情绪')
    utils.log('5/7 波动率')
    utils.log('6/7 估值与 P/S')
    utils.log('7/7 宏观')

    def fetch_ps_monthly():
        started = time.monotonic()
        try:
            value = ps.fetch_dqydj_ps()
            utils.log(f'  ps_monthly 抓取耗时 {time.monotonic() - started:.1f}s')
            return value
        except Exception as exc:
            utils.log(f'  ! DQYDJ P/S 候选采集异常，展示静态回退：{type(exc).__name__}: {exc}')
            return None

    independent_fetches = {
        'macro': lambda: tracked_fetch('macro', macro.fetch_all_macro),
        'valuation': lambda: tracked_fetch('valuation', valuation.fetch_all_valuation),
        'breadth': lambda: tracked_fetch('breadth', breadth.fetch_breadth),
        'cnn': lambda: tracked_fetch('cnn', sentiment.fetch_cnn),
        'volatility': lambda: tracked_fetch('volatility', volatility.fetch_series),
        'ps_monthly': fetch_ps_monthly,
    }
    # AkShare-backed quotes/history are complete before this point; these public-source
    # collectors have independent outputs and may run together. Their own parsers,
    # retries, source-date checks, and stale-cache behavior remain unchanged.
    with ThreadPoolExecutor(max_workers=5, thread_name_prefix='market-fetch') as executor:
        futures = {executor.submit(fetcher): name for name, fetcher in independent_fetches.items()}
        for future in as_completed(futures):
            data[futures[future]] = future.result()

    val = data.get('valuation')
    dj = (val or {}).get('danjuan')
    data['wind_pe'] = ({
        'pe': round(float(dj['pe']), 2),
        'percentile': dj.get('percentile'),
        'date': dj.get('date'),
    } if dj else None)
    data['wsj_asreported_pe'] = (val or {}).get('wsj_asreported_pe')
    # 整组估值抓取异常时，外层缓存中的旧WSJ状态不能冒充本轮成功。
    if data['wsj_asreported_pe'] and data['meta']['fetches']['valuation'].get('stale'):
        data['wsj_asreported_pe'] = dict(data['wsj_asreported_pe'])
        data['wsj_asreported_pe'].update(
            stale=True, checked_at=utils.now_cn(),
            status_reason='估值聚合本轮抓取异常，使用上次聚合缓存；本轮WSJ状态未能确认。')
    data['multpl_status'] = (val or {}).get('multpl_status')
    data['shiller'] = (val or {}).get('shiller')
    if val and val.get('multpl'):
        m = val['multpl']
        series = valuation.update_pe_monthly(m.get('pe'), m.get('date'), m.get('monthly'))
        current_pe, pe_date = m.get('pe'), m.get('date')
        # 若来源没有日期，只展示最后有日期的月度值；绝不使用抓取/运行日期补日期。
        fallback = not (current_pe is not None and pe_date)
        if fallback and series:
            pe_date, current_pe = series[-1]
        if current_pe is not None and pe_date:
            windows = indicators.pe_all_windows(series, current_pe, config.PE_WINDOWS)
            basis = [{
                'source': 'multpl', 'pe': current_pe,
                'basis': 'TTM as-reported (GAAP)' + (' · 最近有日期月度值' if fallback else ' · 日频估算值'),
                'date': pe_date,
                'pct': {k: v['pct'] for k, v in windows.items()},
            }]
            dj = val.get('danjuan')
            if dj:
                basis.append({'source': '蛋卷', 'pe': round(dj['pe'], 2),
                              'basis': 'PE(TTM)=Σ成分股市值/Σ成分股TTM净利润；页面声明主要来源Wind，非Wind终端直连',
                              'date': dj.get('date'),
                              'pct': {'10y': dj['percentile']}})
            sh = val.get('shiller')
            if sh and sh.get('cape'):
                basis.append({'source': 'gurufocus 席勒', 'pe': sh['cape'],
                              'basis': 'CAPE（10年平均）', 'date': sh.get('date'), 'pct': {}})
            data['pe'] = {'current_pe': current_pe, 'asof': pe_date,
                          'time_bjt': m.get('time_bjt') if not fallback else None,
                          'fallback': fallback, 'windows': windows, 'basis': basis, 'shiller': sh}
        else:
            data['pe'] = None
    else:
        data['pe'] = None

    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--no-history', action='store_true', help='跳过历史序列更新')
    ap.add_argument('--out', default=os.path.join(config.OUTPUT, 'us-market.html'))
    args = ap.parse_args()

    os.makedirs(config.DATA, exist_ok=True)
    os.makedirs(config.OUTPUT, exist_ok=True)

    data = collect(update_hist=not args.no_history)
    # 页面生成时间应反映全部抓取和计算完成后的实际渲染时刻。
    data['meta']['generated_at'] = utils.now_cn()
    html = page.render_page(data)

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8') as f:
        f.write(html)

    utils.log(f'完成 → {args.out}（{len(html)/1024:.0f} KB）')

    # 简要状态
    if data.get('deviation'):
        utils.log('乖离率：' + ' / '.join(
            f"{d['name']} {d['dev60']:+.2f}%" for d in data['deviation'] if d.get('dev60') is not None))
    if data.get('cnn'):
        utils.log(f"CNN {data['cnn']['score']} ({data['cnn']['rating']})")
    if data.get('pe'):
        w = data['pe']['windows'].get('10y')
        if w:
            utils.log(f"PE {data['pe']['current_pe']} · 近10年 {w['pct']}% 分位")


if __name__ == '__main__':
    main()
