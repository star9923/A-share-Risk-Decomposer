# 004 Backtest Lab Design

- 先把 Harness 和 signal snapshot 打通
- 批量回测先从离线 fixture 执行，后续接 SQLite 历史行情
- 所有结果按 `signal_version` 留痕
- SQLite 回测从 `market_daily` 构造样本，入场特征只使用 `<= as_of_date` 数据，未来收益只使用 `> as_of_date` 数据
- 全市场回测前置步骤是股票池批量入库：`scripts/ingest_tencent_universe.py` 将多股票行情写入 `market_daily`，随后复用 `run_backtest_db.py`
