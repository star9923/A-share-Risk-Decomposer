# 001 Ingestion Design

- `packages/adapters` 存放所有 adapter
- 先实现腾讯日线抓取 CLI
- 后续把题材、热点、公告抓取拆成独立 adapter
- 所有 adapter 先归一成 `InputBundle`，再通过 SQLite store 写入原始表和标准化表
- 扫描和单票分析可以直接从 SQLite 重建 `InputBundle`
- 补充源先走 adapter contract，解析成 `CapitalSnapshot` 或 `LogicSnapshot` 后独立覆盖对应标准化表
- fupanwang 先实现 snapshot -> contract 的可回放解析层，避免把页面抓取、字段归一化和规则验证耦在一起
- 腾讯批量入口先读取股票池文件并逐只入库，失败股票记录到 manifest，不阻塞已成功入库数据
