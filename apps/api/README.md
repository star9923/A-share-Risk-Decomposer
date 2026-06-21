# API App

这里放后端服务入口。当前环境已落地三层：

- `a_share_risk_api.service.AShareRiskApiService`：无框架 service，可直接用 SQLite 跑入库、分析、扫描、回测和查询。
- `a_share_risk_api.stdlib_server`：Python 标准库 HTTP dev server，依赖未安装时也能提供本地 JSON API。
- `a_share_risk_api.app.create_app`：FastAPI HTTP 包装层，依赖安装后直接起服务。

本地依赖尚未安装时，优先用 service 和 stdlib HTTP 测试验证 API 语义：

```bash
python3 -m unittest tests.test_api_service
python3 -m unittest tests.test_stdlib_api_server
python3 scripts/serve_api.py --db data/a_share_risk.db --host 127.0.0.1 --port 8000
```

服务启动后可给前端设置 `A_SHARE_API_BASE_URL=http://127.0.0.1:8000`。依赖安装后也可以切换到 FastAPI 版本。
