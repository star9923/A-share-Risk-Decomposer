# A-share Risk Decomposer

本仓库是一个本地优先的 A 股风险拆解研究工作台。项目把 `OpenSpec` 规格、`Harness` 回放验证和本地分析引擎放在同一个单仓里，目标是让“规则可解释、结果可回测、分析可复盘”。

## 当前已落地的最小闭环

- `OpenSpec` 文档骨架：沉淀需求、设计、任务和验收标准。
- `Harness` 场景回放：覆盖三类核心盘面风险场景。
- Python 最小分析链路：结构化输入 -> 特征提取 -> 规则分类 -> 中文分析 -> SQLite 持久化。
- 本地脚本：
- `python3 scripts/doctor.py --skip-socket`
- `python3 scripts/run_harness.py`
- `python3 scripts/ingest_fixtures.py`
- `python3 scripts/ingest_contracts.py`
- `python3 scripts/parse_fupanwang_snapshot.py harness/fupanwang_snapshots`
- `python3 scripts/fetch_fupanwang.py 600001 --as-of-date 2026-06-19 --db data/a_share_risk.db`
- `python3 scripts/ingest_tencent_universe.py harness/universe/core_symbols.txt --db data/a_share_risk.db`
- `python3 scripts/ingest_backtest_fixture.py`
- `python3 scripts/bootstrap_local.py --db data/a_share_risk.db`
- `python3 scripts/analyze_db.py 600001 2026-06-19`
- `python3 scripts/scan_db.py 2026-06-19`
- `python3 scripts/run_backtest_db.py 2026-06-19 --windows 3,5`
- `python3 scripts/run_backtest_batch_db.py --universe harness/universe/core_symbols.txt --db data/a_share_risk.db --days 120 --windows 3,5,10,20`
- `python3 scripts/render_workbench.py 600001 2026-06-19 --output data/workbench.html`
- `python3 scripts/analyze_fixture.py harness/scenarios/rebound_outflow.json`
- `python3 scripts/scan_fixtures.py`
- `python3 scripts/run_backtest_fixture.py`
- `python3 scripts/serve_api.py --db data/a_share_risk.db`
- `.venv/bin/python -m pip install --no-build-isolation '.[dev]'`
- `COREPACK_HOME=$(pwd)/.cache/corepack corepack pnpm install --ignore-scripts --registry=https://registry.npmjs.org`
- `COREPACK_HOME=$(pwd)/.cache/corepack corepack pnpm --filter web build`
- `a-share-risk`
- `make PYTHON=.venv/bin/python start`
- `python3 -m unittest tests.test_api_service`
- `python3 -m unittest discover -s tests`
- `make check`

## 目录

```text
apps/
  api/
  web/
packages/
  domain/
  adapters/
  rules/
  llm/
openspec/
harness/
scripts/
tests/
data/
```

## 开发说明

- 启动项目请优先看 [启动文档](docs/STARTUP.md)
- 本地数据库默认是 `data/a_share_risk.db`
- Python 真实依赖可通过 `python3 -m venv .venv` 后运行 `.venv/bin/python -m pip install --no-build-isolation '.[dev]'` 安装；`dev` extra 包含 FastAPI TestClient 所需的 `httpx`
- 前端使用 pnpm workspace；在受限环境里建议把 Corepack 缓存放在仓库内：`COREPACK_HOME=$(pwd)/.cache/corepack corepack pnpm install --ignore-scripts --registry=https://registry.npmjs.org`
- 安装后可以直接运行 `a-share-risk`，它会准备 SQLite、启动本地 API、启动 Next.js 工作台，并在终端输出访问地址
- 如果不想激活虚拟环境 PATH，可以在仓库根目录运行 `make PYTHON=.venv/bin/python start`
- 推荐先跑 `python3 scripts/bootstrap_local.py --db data/a_share_risk.db`，它会准备 SQLite、叠加 contract、生成分析/扫描/回测、渲染 `data/workbench.html` 并写出 `data/bootstrap_manifest.json`
- 归一化入库表包括 `raw_ingest`、`market_daily`、`capital_daily`、`theme_event_daily`
- 补充源契约样本放在 `harness/contracts/`，当前覆盖资金流和 fupanwang 风格题材事件
- 可回放 fupanwang 页面/接口快照放在 `harness/fupanwang_snapshots/`，可通过 `scripts/parse_fupanwang_snapshot.py` 转成 adapter contract
- 真实 fupanwang 页面/接口抓取入口为 `scripts/fetch_fupanwang.py`，支持股票代码、HTTP URL 和 `file://` URL；解析不到日期时必须传 `--as-of-date`，避免把实时抓取误写成错误交易日
- 股票池样例放在 `harness/universe/`，可通过 `scripts/ingest_tencent_universe.py` 批量抓取腾讯行情并入库
- 全市场/股票池批量历史回测入口为 `scripts/run_backtest_batch_db.py`；传 `--universe` 时会先抓取腾讯历史行情入库，再从 SQLite 中筛选有足够未来窗口的 as-of date 批量运行并保存回测结果
- 静态工作台由 `scripts/render_workbench.py` 生成，可直接打开 HTML 查看单票、扫描和回测结果
- Python 核心规则仍保持标准库优先；FastAPI/Uvicorn/httpx 和 Next.js 是本地开发服务依赖
- 环境 readiness 可先跑 `python3 scripts/doctor.py --skip-socket`；安装真实依赖后可跑 `python3 scripts/doctor.py --strict --require-dev-deps`
- 零依赖 HTTP API 可通过 `python3 scripts/serve_api.py --db data/a_share_risk.db` 启动，路由形状与 FastAPI 包装层保持一致
- FastAPI 包装层可通过 `.venv/bin/python -c 'from a_share_risk_api.app import create_app; print(create_app().title)'` 快速验证
- Next.js 工作台通常由 `a-share-risk` 一键启动；手动调试时也可以先启动 API：`make PYTHON=.venv/bin/python bootstrap-local serve-api`，再另开终端运行 `COREPACK_HOME=$(pwd)/.cache/corepack A_SHARE_API_BASE_URL=http://127.0.0.1:8000 corepack pnpm --filter web dev`
- `make PYTHON=.venv/bin/python web-build` 可验证前端生产构建；首页为动态服务端渲染，会在运行时读取 `A_SHARE_API_BASE_URL`
- 本地完整 smoke 可先跑 `make check`，覆盖单测、Harness、扫描、回测和 bootstrap 工作台生成
