"""全局配置：标的清单、阈值、路径。改这里即可定制。"""
import os

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, 'data')
OUTPUT = os.path.join(BASE, 'output')

# ---------- 乖离率标的 ----------
# history: 本地历史序列文件；start: 分位统计起点
DEVIATION_SYMBOLS = [
    {'name': 'SPX 标普500', 'symbol': 'INX',   'history': 'history_spx.json',  'start': '1970-01-01'},
    {'name': 'RSP 等权500', 'symbol': 'RSP',   'history': 'history_rsp.json',  'start': '2011-12-14'},
    {'name': 'EQWL 等权100', 'symbol': 'EQWL', 'history': 'history_eqwl.json', 'start': '2015-05-26'},
]

# ---------- 市场宽度（EODData）----------
# 代码规则：前缀(市场) + 后缀(均线)  TW=20日 FI=50日 TH=200日
BREADTH_MARKETS = [
    {'name': '标普500', 'prefix': 'S5'},
    {'name': '纳指100', 'prefix': 'ND'},
    {'name': '罗素2000', 'prefix': 'R2'},
    {'name': '道琼斯', 'prefix': 'DI'},
]
BREADTH_SUFFIX = [('TW', '20日'), ('FI', '50日'), ('TH', '200日')]
# 恐慌之极阈值：三项须同时低于
BREADTH_PANIC_LIMITS = (25, 15, 45)

# ---------- 行情 ----------
INDEX_QUOTES = [
    ('INX', '标普500'), ('IXIC', '纳斯达克'), ('DJI', '道琼斯'),
    ('RUT', '罗素2000'), ('STOXX', 'STOXX Europe 600'),
]
MACRO_ETFS = [
    ('UUP', '美元指数'), ('TLT', '20年美债'), ('LQD', '投资级债'),
    ('GLD', '黄金'), ('IEF', '7-10年美债'), ('HYG', '高收益债'),
]
SECTOR_ETFS = [
    ('XLK', '科技'), ('XLE', '能源'), ('XLI', '工业'), ('XLC', '通信服务'),
    ('XLF', '金融'), ('XLP', '必需消费'), ('XLB', '材料'), ('XLU', '公用事业'),
    ('XLV', '医疗'), ('XLRE', '房地产'), ('XLY', '可选消费'),
]

# ---------- 波动率 ----------
CBOE_SERIES = [
    ('VIX', 'VIX', 'https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv'),
    ('VIX3M', 'VIX3M', 'https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX3M_History.csv'),
    ('VXN', 'VXN', 'https://cdn.cboe.com/api/global/us_indices/daily_prices/VXN_History.csv'),
]
CBOE_QUOTE = 'https://cdn.cboe.com/api/global/delayed_quotes/quotes/_{sym}.json'

# ---------- 数据源 URL ----------
URL = {
    'tencent_quote': 'https://qt.gtimg.cn/q=us{sym}',
    'eoddata': 'https://eoddata.com/stockquote/INDEX/{code}.htm',
    'cnn': 'https://production.dataviz.cnn.io/index/fearandgreed/graphdata',
    'multpl': 'https://www.multpl.com/s-p-500-pe-ratio',
    'multpl_monthly': 'https://www.multpl.com/s-p-500-pe-ratio/table/by-month?page=2&sort=date',
    'gurufocus_shiller': 'https://www.gurufocus.cn/indicator/shiller_pe',
    'danjuan': 'https://danjuanfunds.com/djapi/index_eva/detail/SP500',
    'fred_h15': 'https://www.federalreserve.gov/releases/h15/',
    'fred_csv': 'https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}',
    'aaii': 'https://www.aaii.com/sentimentsurvey',
    'naaim': 'https://naaim.org/programs/naaim-exposure-index/',
}

# ---------- PE 分位窗口（年）----------
PE_WINDOWS = [('3y', 3), ('5y', 5), ('10y', 10), ('20y', 20), ('all', 999)]
PE_DEFAULT_WINDOW = '10y'   # 机构通用口径

# ---------- 抓取 ----------
TIMEOUT = 25
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36'
