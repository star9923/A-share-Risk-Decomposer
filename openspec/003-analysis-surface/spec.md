# 003 Analysis Surface Spec

## API

- `POST /ingest/bundles`
- `POST /ingest/contracts`
- `POST /analysis/run`
- `POST /analysis/run-from-db`
- `GET /signals/{symbol}`
- `POST /scans/run`
- `POST /scans/run-from-db`
- `GET /scans/daily`
- `POST /backtests/run`
- `POST /backtests/run-from-db`
- `GET /backtests/{run_id}`
- `GET /health`

## Static Workbench

- 输入：`symbol`、`as_of_date`、SQLite 数据库路径
- 输出：本地 HTML，包含单票拆解、扫描榜单、回测摘要
- 数据来源：复用 `analysis_snapshot`、`scan_result`、`backtest_result`

## 页面

- 单票研究
- 扫描榜单
- 证据下钻
