"""公共工具：HTTP 抓取、缓存、日志。"""
import json
import os
import subprocess
import time
import datetime

import config

HTTP_LAST_ERRORS = {}


def last_http_error(url):
    """返回某URL最近一次空响应的curl错误，供数据源展示具体缺数原因。"""
    return HTTP_LAST_ERRORS.get(url)


def now_cn():
    tz = datetime.timezone(datetime.timedelta(hours=8))
    return datetime.datetime.now(tz).strftime('%Y-%m-%d %H:%M:%S')


def today():
    return datetime.datetime.now().strftime('%Y-%m-%d')


def http_get(url, referer=None, timeout=None, retries=2):
    """用 curl 抓取，返回文本。失败返回 ''。"""
    timeout = timeout or config.TIMEOUT
    cmd = ['curl', '--http1.1', '-sS', '-L', '--max-time', str(timeout), '-A', config.UA]
    if referer:
        cmd += ['-H', f'Referer: {referer}']
    cmd.append(url)
    for attempt in range(retries + 1):
        try:
            p = subprocess.run(cmd, capture_output=True, timeout=timeout + 5)
            txt = p.stdout.decode('utf-8', 'replace')
            if txt and len(txt) > 20:
                HTTP_LAST_ERRORS.pop(url, None)
                return txt
            err = p.stderr.decode('utf-8', 'replace').strip()
            if err:
                HTTP_LAST_ERRORS[url] = err.splitlines()[-1][:400]
            elif p.returncode:
                HTTP_LAST_ERRORS[url] = f'curl exit {p.returncode}, empty response'
        except Exception as e:
            HTTP_LAST_ERRORS[url] = f'{type(e).__name__}: {e}'[:400]
        if attempt < retries:
            time.sleep(1.5)
    return ''


def http_get_gbk(url, timeout=None):
    """腾讯行情返回 GBK 编码。"""
    timeout = timeout or config.TIMEOUT
    cmd = ['curl', '--http1.1', '-sS', '--max-time', str(timeout), '-A', config.UA, url]
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout + 5)
        return p.stdout.decode('gbk', 'replace')
    except Exception:
        return ''


def http_get_json(url, referer=None, timeout=None):
    txt = http_get(url, referer=referer, timeout=timeout)
    if not txt:
        return None
    try:
        return json.loads(txt)
    except Exception:
        return None


# ---------- 缓存：抓不到时回退上一次成功数据 ----------
def cache_path(name):
    return os.path.join(config.DATA, 'cache', f'{name}.json')


def save_cache(name, data):
    path = cache_path(name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    payload = {'saved_at': now_cn(), 'data': data}
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)


def load_cache(name):
    path = cache_path(name)
    if not os.path.exists(path):
        return None, None
    try:
        with open(path, encoding='utf-8') as f:
            payload = json.load(f)
        return payload.get('data'), payload.get('saved_at')
    except Exception:
        return None, None


def fetch_with_cache(name, fn, *args, **kwargs):
    """先抓取，成功则写缓存；失败则用缓存并标注日期。"""
    try:
        data = fn(*args, **kwargs)
        if data:
            save_cache(name, data)
            return data, now_cn(), False
    except Exception as e:
        log(f'  ! {name} 抓取异常: {e}')
    cached, saved_at = load_cache(name)
    if cached:
        log(f'  ~ {name} 使用缓存（{saved_at}）')
        return cached, saved_at, True
    return None, None, True


def log(msg):
    print(f'[{datetime.datetime.now().strftime("%H:%M:%S")}] {msg}')


def load_history(filename):
    """加载本地历史序列 [(date, close), ...]。"""
    path = os.path.join(config.DATA, filename)
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding='utf-8') as f:
            raw = json.load(f)
        out = []
        for x in raw:
            if isinstance(x, list) and len(x) >= 2:
                out.append((str(x[0])[:10], float(x[1])))
            elif isinstance(x, dict):
                out.append((str(x['date'])[:10], float(x['close'])))
        out.sort()
        return out
    except Exception:
        return []


def save_history(filename, series):
    path = os.path.join(config.DATA, filename)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump([[d, round(float(c), 4)] for d, c in series], f)
