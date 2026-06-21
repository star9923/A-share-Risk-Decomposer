# 启动文档

这份文档说明如何在本地用一个命令启动 A-share Risk Decomposer。启动后会同时运行：

- 本地 SQLite 数据准备
- 本地 API 服务
- Next.js Web 工作台

默认访问地址：

```text
API: http://127.0.0.1:8000
Web: http://127.0.0.1:3000
```

## 1. 首次安装

进入项目目录：

```bash
cd /Users/wxtao/Documents/a-share-risk-decomposer
```

创建 Python 虚拟环境并安装 CLI：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --no-build-isolation -e '.[dev]'
```

安装前端依赖：

```bash
COREPACK_HOME=$(pwd)/.cache/corepack corepack pnpm install --ignore-scripts --registry=https://registry.npmjs.org
```

安装完成后，CLI 命令位于：

```bash
.venv/bin/a-share-risk
```

如果已激活虚拟环境，也可以直接输入：

```bash
a-share-risk
```

## 2. 一键启动

推荐方式：

```bash
cd /Users/wxtao/Documents/a-share-risk-decomposer
.venv/bin/a-share-risk
```

启动成功后终端会显示：

```text
API: http://127.0.0.1:8000
Web: http://127.0.0.1:3000
Press Ctrl-C to stop both services.
```

打开浏览器访问：

```text
http://127.0.0.1:3000
```

停止服务：

```text
Ctrl-C
```

## 3. 仓库内快捷启动

如果不想依赖 shell 里的 PATH，可以直接用 Makefile：

```bash
make PYTHON=.venv/bin/python start
```

这个命令和 `.venv/bin/a-share-risk` 使用同一套启动逻辑。

## 4. 常用参数

换 API 或 Web 端口：

```bash
.venv/bin/a-share-risk --api-port 8010 --web-port 3010
```

使用其他 SQLite 路径：

```bash
.venv/bin/a-share-risk --db data/my_workbench.db
```

只查看将要执行的命令，不真正启动：

```bash
.venv/bin/a-share-risk --dry-run
```

跳过 SQLite bootstrap：

```bash
.venv/bin/a-share-risk --no-bootstrap
```

跳过前端依赖自动安装检查：

```bash
.venv/bin/a-share-risk --no-install
```

从其他目录启动项目时指定项目根目录：

```bash
.venv/bin/a-share-risk --root /Users/wxtao/Documents/a-share-risk-decomposer
```

也可以通过环境变量指定项目根目录：

```bash
export A_SHARE_RISK_ROOT=/Users/wxtao/Documents/a-share-risk-decomposer
a-share-risk
```

## 5. 启动前检查

检查本地环境：

```bash
.venv/bin/python scripts/doctor.py --skip-socket
```

跑完整 smoke：

```bash
make PYTHON=.venv/bin/python check
```

验证前端生产构建：

```bash
make web-build
```

## 6. 启动后验证

API 健康检查：

```bash
curl http://127.0.0.1:8000/health
```

预期返回：

```json
{"status":"ok"}
```

Web 工作台：

```text
http://127.0.0.1:3000
```

页面状态应显示 `SQLite 本地`，表示页面正在从本地 API 和 SQLite 读取数据。

## 7. 使用真实股票

首次启动默认只会写入样例股票池。Web 输入框支持自动增量入库：

- 输入 6 位股票代码时，如果本地 SQLite 没有这只股票，系统会自动从腾讯行情抓取约 120 天 K 线并写入 SQLite，然后继续分析。
- 输入已入库股票名称时，会直接解析到对应股票代码。
- 输入未入库股票名称时，系统暂时无法知道它对应哪个代码；请先输入 6 位代码完成首次入库，之后就可以用名称查询。

也可以手动导入某只股票：

```bash
python3 scripts/ingest_tencent.py 600416 --db data/a_share_risk.db --days 120
```

导入成功后，Web 输入框可以输入股票代码或已入库的股票名称，例如：

```text
600416
湘电股份
```

如果页面仍提示 `本地 SQLite 没有找到`，通常说明该股票还没有入库，或者页面里的交易日早于该股票已入库行情日期。

## 8. AI 增强

默认情况下，系统会基于本地规则和 Skill 上下文生成 `本地Skill摘要`，不需要外部模型也能运行。

推荐在 Web 工作台里打开 `模型设置` 页签，填写：

- `API 协议`：默认选择 `OpenAI Completions`
- `API 端点`：供应商的兼容端点，例如 `https://api.openai.com/v1/chat/completions`
- `API Key`：本地保存到 SQLite，页面只回显掩码
- `模型列表端点（可选）`：标准 OpenAI 兼容供应商通常留空；系统会优先尝试 `GET /v1/models`，并对 `/anthropic`、`/claudecode` 等兼容子路径做根路径兜底；如果供应商提供独立模型列表 API，可填完整地址
- `模型列表`：可以点击 `获取模型列表` 自动拉取；若供应商不开放模型列表接口，会回退到本地预设候选，也可以手动填写模型 ID
- `测试连接`：用当前 API 端点、API Key 和默认模型发起一次最小模型请求，确认配置真实可用

保存后，下一次单票分析会自动读取本地 SQLite 里的模型配置。模型失败时会自动回退到本地 Skill 摘要。

也可以继续用环境变量作为备用配置：

```bash
export A_SHARE_RISK_LLM_API_KEY=你的模型服务Key
export A_SHARE_RISK_LLM_MODEL=你的模型名称
export A_SHARE_RISK_LLM_API_ENDPOINT=https://api.openai.com/v1/chat/completions
.venv/bin/a-share-risk
```

启用后，单票分析会先生成结构化事实，再把 `位置/资金/逻辑/近7日K线/风险旗标` 交给模型做二次归纳。

## 9. 常见问题

### 端口被占用

如果看到类似：

```text
API port is already in use: 127.0.0.1:8000
```

换端口启动：

```bash
.venv/bin/a-share-risk --api-port 8010 --web-port 3010
```

然后访问：

```text
http://127.0.0.1:3010
```

### 找不到 a-share-risk 命令

说明虚拟环境没有激活，或者项目还没有 editable 安装。

可以直接运行：

```bash
.venv/bin/a-share-risk
```

或者重新安装：

```bash
.venv/bin/python -m pip install --no-build-isolation -e '.[dev]'
```

### pnpm 或 Corepack 写缓存失败

使用仓库内缓存：

```bash
COREPACK_HOME=$(pwd)/.cache/corepack corepack pnpm install --ignore-scripts --registry=https://registry.npmjs.org
```

CLI 默认也会把 `COREPACK_HOME` 指向仓库内的 `.cache/corepack`。

### 页面显示样例回退

这通常说明 Web 没连上 API。确认终端里有：

```text
API: http://127.0.0.1:8000
```

并检查：

```bash
curl http://127.0.0.1:8000/health
```

如果 API 端口改过，Web 会由 CLI 自动写入正确的 `A_SHARE_API_BASE_URL`。手动启动 Web 时需要自己设置：

```bash
A_SHARE_API_BASE_URL=http://127.0.0.1:8000 COREPACK_HOME=$(pwd)/.cache/corepack corepack pnpm --filter web dev
```

## 8. 手动启动方式

CLI 是推荐入口。需要拆开调试时，可以手动启动。

准备 SQLite：

```bash
.venv/bin/python scripts/bootstrap_local.py --db data/a_share_risk.db
```

启动 API：

```bash
.venv/bin/python scripts/serve_api.py --db data/a_share_risk.db --host 127.0.0.1 --port 8000
```

另开终端启动 Web：

```bash
A_SHARE_API_BASE_URL=http://127.0.0.1:8000 COREPACK_HOME=$(pwd)/.cache/corepack corepack pnpm --filter web dev
```
