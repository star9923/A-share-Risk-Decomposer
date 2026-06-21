# Harness

Harness 负责把关键场景沉淀成离线可回放资产。当前约定：

- `scenarios/`：输入 fixture
- `expected/`：期望输出约束
- `backtests/`：回测 fixture，可引用 `scenarios/` 避免重复样本
- `contracts/`：补充数据源契约录制，例如资金流和 fupanwang 风格题材事件
- `fupanwang_snapshots/`：可回放页面/接口快照，先离线解析成 `contracts/` 同形状契约
- `universe/`：股票池样例，用于批量行情入库和未来全市场回测入口
