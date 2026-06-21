# 000 Foundation Design

- 单仓结构：`apps + packages + openspec + harness`
- 本地数据库：`SQLite`
- 执行主链路：采集 -> 特征 -> 规则 -> 叙事 -> 入库 -> 回放验证
- 数据源策略：结构化行情主源 + 题材热点补充源
- 运行策略：核心链路保持标准库可执行；依赖未安装时用 stdlib HTTP API 做本地联调，依赖安装后切到 FastAPI/Next
- 开发入口：`scripts/bootstrap_local.py` 负责准备 SQLite、生成分析/扫描/回测、渲染静态工作台和 manifest
- 环境门禁：`scripts/doctor.py` 输出本地依赖、Node/Next、FastAPI、localhost socket 的 readiness manifest
