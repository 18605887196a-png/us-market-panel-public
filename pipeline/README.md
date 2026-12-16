# 单页市场分析生成器

本目录收录可复用的 Python 数据抓取、指标计算和 HTML 渲染代码及其离线测试。它不依赖个人账户页面或个人持仓数据。

## 依赖和运行

- Python 3；当前管线在 Python 3.12.3 环境验证。
- 系统命令 `curl` 和网络连接，用于读取公开行情与宏观数据源。
- `pipeline/requirements.txt` 中的 `akshare>=1.12.0` 与 `pandas>=1.5.0`。

在仓库根目录运行：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r pipeline/requirements.txt
python pipeline/run.py
```

Windows PowerShell 可用 `py -3 -m venv .venv`、`.\.venv\Scripts\Activate.ps1`，其余命令改用 `python` 并将路径分隔符换为反斜线。

默认生成单页 `pipeline/output/us-market.html`。本地预览：

```bash
python3 -m http.server 8000 --directory pipeline/output
```

打开 <http://127.0.0.1:8000/us-market.html>。可选参数 `--no-history` 跳过历史下载更新，`--out /path/to/us-market.html` 指定单页输出路径。运行数据保存在 `pipeline/data/`，输出保存在 `pipeline/output/`；这些本机生成目录已由 Git 忽略。

## 离线测试

在仓库根目录执行：

```bash
(cd pipeline && python3 -m unittest discover -s tests -v)
```

现有测试覆盖真实交易日与来源日期校验、替代来源/陈旧缓存状态及渲染完整性，不进行实时数据抓取。

## 与六文件静态包的关系

六文件静态包由仓库根目录的 `scripts/build_release.py` 从 `release/snapshot/` 和 `release/templates/` 确定性组装到 `dist/`。构建器不调用本目录的实时抓取器；包中 2026-12-15 的市场分析页来自单独审核的静态发布候选，方案页则用通用占位页替代个性化内容，信号 JSON 保持空模板。

`run.py` 只生成一张市场分析页，不会重建完整静态站点、刷新 `dist/` 或部署。它与静态快照属于不同的生成流程，因此不能声称是该六文件快照的字节级重建来源。新的静态数据需单独采集、人工核验后再更新受控输入。
