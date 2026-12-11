# GlobalLead AI

[文档导航](docs/README.md) · [MVP 发布状态](docs/releases/mvp-rc1/MVP-RELEASE-READINESS.md) · [演示数据](demo-data/README.md)

面向中国外贸团队的海外客户开发工作台，提供组织账号、企业档案、联系人、英文开发信草稿及销售跟进。数据分析页仍展示明确标注的演示版式。

AI 客户搜索页支持模拟任务、候选筛选、证据核查、人工审核与入库预览。操作步骤见 [02B-6 用户指南](docs/02b-6-user-guide.md)。

从正式 CRM 企业创建联系人、草稿和跟进任务的操作步骤见 [03A 用户指南](docs/03a-user-guide.md)。

## 使用 Docker Compose 启动

需要运行中的 Docker Engine 和 Docker Compose v2。以下命令在仓库根目录执行。搜索任务使用固定测试数据，运行时需要 Worker 和 Dispatcher。

1. 将 `.env.example` 复制为 `.env`。PowerShell 使用 `Copy-Item .env.example .env`，Bash 使用 `cp .env.example .env`。
2. 编辑 `.env`，设置唯一的随机 `POSTGRES_PASSWORD`。请使用字母、数字、下划线和连字符，以便 Compose 组装数据库连接字符串。本机 HTTP 使用 `COOKIE_SECURE=false`。
3. 构建并启动服务，等待数据库、迁移和 API 就绪。

   ```sh
   docker compose up -d --build
   docker compose ps -a
   docker compose logs migrate
   ```

4. 用交互式命令创建组织及其首位管理员。将示例名称和邮箱替换为实际信息，密码在提示时输入两次，长度为 12–128 个字符。

   ```sh
   docker compose exec api python -m app.bootstrap --organization "示例外贸团队" --email admin@example.com
   ```

5. 在浏览器打开 [工作台](http://127.0.0.1:3000)，用刚创建的账号登录。默认提供 [API 文档](http://127.0.0.1:8000/api/v1/docs) 和 [健康检查](http://127.0.0.1:8000/api/v1/health)。自定义端口时修改 `.env`。

`docker compose stop` 停止服务。重新执行 `docker compose up -d` 可继续使用同一个 PostgreSQL 卷。常规 `docker compose down` 也会保留命名卷。`docker compose down -v` 会删除包括数据库在内的卷和数据。

## 无容器开发

需要 Python 3.12、Node.js 24 与 npm，加上可连接的 PostgreSQL。自行创建数据库与数据库用户。下例使用 PowerShell，各终端从仓库根目录开始。数据库 URL 使用 `postgresql+psycopg` 驱动，密码中的保留字符需要百分号编码。

**终端 1 · API**

```powershell
cd services/api
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt -r ../worker/requirements-extraction.txt
$env:DATABASE_URL = 'postgresql+psycopg://db_user:replace_me@127.0.0.1:5432/globallead'
$env:COOKIE_SECURE = 'false'
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m app.bootstrap --organization '示例外贸团队' --email admin@example.com
.venv/Scripts/python -m uvicorn app.main:app --port 8000 --reload
```

**终端 2 · Web**

```powershell
cd apps/web
npm ci
$env:API_INTERNAL_URL = 'http://127.0.0.1:8000'
npm run dev
```

**终端 3 · Worker（需要 Redis 和 PostgreSQL）**

```powershell
cd services/worker
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt -r ../api/requirements.txt -r requirements-extraction.txt
$env:PYTHONPATH = (Resolve-Path ../api).Path
$env:DATABASE_URL = 'postgresql+psycopg://db_user:replace_me@127.0.0.1:5432/globallead'
$env:CELERY_BROKER_URL = 'redis://127.0.0.1:6379/0'
.venv/Scripts/python -m celery -A worker worker --loglevel=INFO --pool=solo
```

**终端 4 · Dispatcher**

在 `services/worker` 中设置与终端 3 相同的 `PYTHONPATH`、`DATABASE_URL` 和 `CELERY_BROKER_URL`，运行 `.venv/Scripts/python -m dispatcher`。浏览器和企业 CRUD 可独立于 Worker 使用。Bash 可使用 `export` 设置变量，并使用 `.venv/bin/python`。

## 测试

- 后端在 `services/api` 中运行 `.venv/Scripts/python -m pytest -q`。设置 `TEST_DATABASE_URL` 指向专用测试 PostgreSQL。测试账号须有创建和删除临时 schema 的权限，测试会在独立 schema 中执行 Alembic。设置 `TEST_CELERY_BROKER_URL` 指向专用测试 Redis DB 以运行真实 Celery 集成用例。缺少相应变量时跳过对应测试。
- 前端在 `apps/web` 中运行 `npm run build` 和 `npm run typecheck`。用 `npx playwright install chromium` 安装浏览器，或设 `E2E_BROWSER_CHANNEL=msedge` 使用已安装的 Edge。保持 Web 和 API 运行，设置独立测试组织的 `E2E_EMAIL`、`E2E_PASSWORD` 后执行 `npm test`。可通过 `E2E_BASE_URL` 切换站点地址；缺少账号时端到端测试会跳过。
- 通过 Swagger UI 或直接调用 API 进行写入时，请在相应请求设置 `X-GlobalLead-Request: 1`。浏览器前端自动添加该标头。
- 前端设置 `E2E_SEARCH_TASKS=1` 可额外验证经 Next.js 同源代理提交搜索任务并由 Celery 执行。请使用独立测试账号及运行中的 Dispatcher、Worker 和 Redis。

## 项目目录

| 目录 | 职责 |
| --- | --- |
| `apps/web` | Next.js 页面、同源 API 转发、浏览器测试 |
| `services/api` | FastAPI、SQLAlchemy、Alembic、pytest |
| `services/worker` | Celery 和 Redis 队列配置 |
| `infra` | Web、API 和 Worker 镜像 |
| `docs` | 阶段范围、架构、数据库与开发记录 |

[第一阶段需求](docs/requirements.md) · [架构说明](docs/architecture.md) · [数据库设计](docs/database.md) · [开发记录](docs/progress.md) · [02B-1 实施说明](docs/02b-1-implementation.md)

## 合成数据演示

仓库附带 [10 万条合成企业数据](demo-data/README.md)，包含独立 SQLite 下载包、生成脚本和校验清单。所有记录均为虚构，不包含真实企业数据库或 API 密钥。

