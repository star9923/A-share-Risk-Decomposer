# Web App

前端工作台已有三层：

- `app/page.tsx`：Next 研究台页面，展示单票拆解、扫描榜单、回测摘要。
- `lib/api.ts`：读取本地 FastAPI；未配置或请求失败时回退到可复现样例。
- `lib/sample-data.ts`：前端开发与 Harness 风格校验使用的样例数据。
- `scripts/render_workbench.py`：零依赖静态工作台生成器，可先用本地 SQLite 输出 HTML。

```bash
python3 scripts/render_workbench.py 600001 2026-06-19 --output data/workbench.html
```

Next.js 联调本地 API：

```bash
export A_SHARE_API_BASE_URL=http://127.0.0.1:8000
npm run dev
```

API 未启动或 SQLite 没有对应数据时，页面会展示样例回退状态，避免本地开发被服务依赖卡住。
