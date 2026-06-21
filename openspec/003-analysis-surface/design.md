# 003 Analysis Surface Design

- API 先以 `FastAPI` 骨架形式存在
- HTTP 路由只做协议包装，核心行为下沉到 `AShareRiskApiService`，便于在未安装 FastAPI 时验证 SQLite-backed API 语义
- `a_share_risk_api.stdlib_server` 提供同形状 JSON 路由，供无依赖环境启动本地 API 和前端 fallback 联调
- 分析请求直接调用规则引擎并写入 SQLite
- 前端工作台消费相同的结构化快照：`/analysis/run-from-db`、`/scans/run-from-db`、`/backtests/run-from-db`
- `apps/web/lib/api.ts` 通过 `A_SHARE_API_BASE_URL` 接入本地 API，并使用 `cache: "no-store"` 避免研究数据陈旧
- API 未配置或请求失败时，Next 页面回退到 `lib/sample-data.ts`，让 UI 开发和 Harness 风格校验不依赖运行时服务
- 在 Next/FastAPI 依赖未安装前，先用零依赖 HTML renderer 生成可打开的本地工作台
- `bootstrap_manifest.json` 记录 DB、工作台 HTML、分析摘要、扫描桶计数、回测 run id 和下一步启动命令
