# 美股专题面板

这是一个独立的公开仓库，包含最新经审阅的静态六文件面板，以及可复用的单页行情生成源码和离线测试。

## 当前静态面板

`dist/` 是完整可本地预览的静态包，市场行情截至 **2026-12-15**。每日市场分析页来自当日经审阅的发布候选；两个方案页使用通用占位内容，`overseas-signal.json` 是空白安全模板。仓库不包含个人账户、预算、持仓、分红/收益、个性化交易规则或信号，也不包含本机数据缓存、日志、截图或凭据。

克隆并预览：

```bash
git clone https://github.com/18605887196a-png/us-market-panel-public.git
cd us-market-panel-public
python3 -m http.server 8000 --directory dist
```

浏览器打开 <http://127.0.0.1:8000/>。

## 重建与校验静态六文件包

```bash
python3 scripts/build_release.py --overwrite
python3 scripts/check_release.py --root dist --strict
```

构建器只从 `release/snapshot/` 和 `release/templates/` 复制已审阅的本地文件，不联网抓行情、不读取个人页面、不改线上面板，也不部署。它不会将静态快照重新生成为最新行情；新增数据需要单独采集、核验并更新受控输入。

## 单页行情生成器

`pipeline/` 保留真实存在的行情采集、计算、渲染代码及测试，包含交易日与来源日期校验，以及替代数据源/陈旧缓存的状态处理。它需要 Python 3、系统 `curl`、网络连接，以及 `pipeline/requirements.txt` 中的依赖：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r pipeline/requirements.txt
python pipeline/run.py
```

该命令只生成一张独立的 `pipeline/output/us-market.html`，不更新 `dist/` 六文件包，也不部署。现有抓取、渲染管线不是当前静态六文件快照的字节级重建来源；细节见 [`pipeline/README.md`](pipeline/README.md)。

## 离线测试

```bash
python3 -m unittest discover -s tests -v
(cd pipeline && python3 -m unittest discover -s tests -v)
```

测试不进行实时数据抓取。仓库没有线上部署配置或自动更新任务。
