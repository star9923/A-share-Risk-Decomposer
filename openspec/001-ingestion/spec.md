# 001 Ingestion Spec

## 输入源

- 腾讯结构化行情
- 股票池文件：txt/csv/json
- 资金快照源
- 题材/热点/公告补充源

## 输出

- 标准化 `quote`
- 标准化 `kline_days`
- 资金与逻辑补充字段
- SQLite 表：`raw_ingest`、`market_daily`、`capital_daily`、`theme_event_daily`

## Adapter Contract

- `source`：数据来源，例如 `fupanwang`
- `kind`：`capital_flow` 或 `theme_event`
- `symbol`：股票代码
- `as_of_date`：交易日期
- `payload`：原始字段和可选 `normalized` 覆盖字段

## Replayable Source Snapshot

- `harness/fupanwang_snapshots/` 保存页面/接口快照样本
- `scripts/parse_fupanwang_snapshot.py` 将快照转换为 adapter contract
- 离线解析先稳定字段归一化；live 抓取层后续只负责获取快照

## Universe Batch Ingestion

- `harness/universe/` 保存股票池样例
- `scripts/ingest_tencent_universe.py` 读取股票池，批量调用腾讯行情 adapter 并写入 SQLite
- 批量入口输出 `requested`、`ingested`、`failed`，便于全市场任务断点排查
