# GlobalLead AI · 02B-1 实施说明

## 交付边界

搜索任务由 FastAPI 接收、PostgreSQL 持久化、Dispatcher 投递、Celery 执行。线上执行入口固定使用 FixtureProvider，产生带 `source_type=fixture` 的 `.invalid` 候选，企业库关联为空。六个阶段按顺序执行。当前业务计算只有固定搜索返回及最终状态更新，网页识别、采集和评分阶段是可验证的流转占位。现有 Next.js 页面布局和登录体系沿用，搜索 API 已通过同源代理验证。

## 模块与表

| 文件 | 职责 |
| --- | --- |
| `services/api/app/search_jobs.py` | 请求校验、租户级幂等、分页、排序、状态和取消 |
| `services/api/app/search_models.py` | SQLAlchemy 模型、所有权约束、索引与数据类型 |
| `services/api/app/search_state.py` | 事务内状态变更、配额配置、outbox 排程及数据库时钟 |
| `services/api/app/search_budget.py` | 预算检查、未用预留释放、幂等结算和用量计数 |
| `services/worker/search_provider.py` | provider 协议、固定候选、暂态错误类型 |
| `services/worker/search_runner.py` | 锁、租约、阶段执行、重试和过期恢复 |
| `services/worker/worker.py` 与 `dispatcher.py` | Celery 注册及独立投递进程 |
| `services/api/migrations/versions/0002_search_foundation.py` | 从 0001 增量升级，保留现有数据 |
| `services/api/tests/test_search_*.py` 与 `apps/web/tests/search-jobs.spec.ts` | API、真实数据库、Worker、Redis 和 Next.js 代理回归 |

| 表 | 内容与边界 |
| --- | --- |
| `search_jobs` | 请求、组织与创建人、市场和客户类型、状态、阶段、进度、时间、费用和用量。组织加 request_id 唯一。 |
| `search_stage_runs` | 每任务六个阶段，含状态、尝试数、错误、心跳、租约和下次重试时间。 |
| `search_stage_attempts` | 逐尝试记录开始、结束、结果和错误码。阶段加尝试号唯一。 |
| `search_outbox` | 每阶段的持久投递记录。包含下次尝试、派发序号、失败次数、成功发布时间及最近错误。 |
| `search_usage` | 按组织、任务、阶段、尝试与操作键唯一。fixture/external 类型、预留金额、确认金额与结算状态。 |
| `search_candidates` | URL、主机、可注册域、名称、类型、来源、审核状态及可空企业引用。同任务主机唯一，待 02B-3 评估共享域等场景。 |
| `fetch_snapshots` | 候选、来源 URL 与类型、许可依据、访问时间、到期时间、SHA-256 和提取版本。只规划元数据。 |
| `company_evidence` | 同候选快照、事实字段、原文定位、片段和核验状态。 |
| `lead_assessments` | 候选、模型/规则版本和结构化推断，独立于事实。 |
| `assessment_evidence` | 推断与同组织同候选证据的组合关联。 |

0001 未改动。0002 先给 users 和 companies 增加 `(organization_id, id)` 唯一约束，再创建搜索表。关系以组织、任务或候选上下文作为组合外键。删除 Company 将候选的 company_id 置空，候选归属与历史仍保留。候选与证据从属层级使用级联删除。证据的持久化权限、限期清理与推断失效必须在实际写入这些表前落实。持续集成用空 schema 从 0001 升起，并用另一个旧 schema 加载用户、组织、现有会话和企业后升级再验证。

## 状态流转

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running: 首阶段认领
    queued --> cancelled: 取消
    running --> running: 完成阶段或有限重试
    running --> completed: 六阶段完成
    running --> failed: 永久错误或重试耗尽
    running --> cancelled: 安全检查点或租约恢复
```

阶段顺序为 `keyword_planning → provider_search → website_identification → website_extraction → ai_analysis → result_processing`。每完成一阶段推进一次进度。终态稳定，重复取消返回原状。运行中的取消设置标记，Worker 在外部操作前及提交结果前检查。已经确认的尝试及用量仍保留。部分结果状态 `partial` 已加入契约，Fixture 流程目前只产出完整成功、失败或取消。

## 投递、租约与恢复

- API 在一个 PostgreSQL 事务创建 Job、六个阶段和首个 Outbox，快速返回 202。API 请求无需连接 Redis。
- Dispatcher 每秒检查过期阶段与到期投递。投递使用 `FOR UPDATE SKIP LOCKED` 租用，在事务提交后发消息。消息只有组织、任务和阶段 UUID，失败退避最高 60 秒。Broker 无法访问时保留可恢复的投递请求。
- 发布成功后仍保留 15 秒重投窗口，直到 Worker 在认领阶段的同一个事务停用 Outbox。这覆盖发布后消息被丢弃或 Redis 重启的情况。投递序号保护旧的发布回执。
- Worker 按租户与任务锁定当前阶段。阶段身份、状态和重试时间都匹配才可认领。60 秒数据库租约和尝试号共同保护结果提交。工作在事务外执行，成功时用同一事务写候选、结算、推进阶段并排程下一阶段。租约过期后，先前进程的结果不能覆盖新尝试。
- 暂态 provider 错误和租约过期最多三次尝试，阶段重试按 2 秒、4 秒退避。永久错误直接终止。Dispatcher 按新事务恢复超时工作，结果和错误历史均存数据库。Redis 投递是至少一次语义，数据库写入按认领和结算控制幂等。

## API 与权限

请求须有 Cookie 会话，POST 还需 `X-GlobalLead-Request: 1`。全部查询以会话组织为条件，跨组织只返回 404。以下为请求体示例。

```json
{
  "request_id": "86e68aab-b4a4-4476-952f-571fee47cbb0",
  "product_keyword": "Automotive Parts",
  "target_countries": ["Germany"],
  "target_customer_types": ["Distributor"],
  "budget_limit": "0"
}
```

| 方法与路径 | 行为 |
| --- | --- |
| POST `/api/v1/search-jobs` | 202 及任务对象。组织内同键、同规范化参数返回原任务，同键异参 409，超限 429，输入错误 422。 |
| GET `/api/v1/search-jobs` | 默认最新优先，支持 `page`、`page_size`、`status` 和 `sort=newest\|oldest`。 |
| GET `/api/v1/search-jobs/{id}` | 当前状态、阶段、进度、时戳、错误码、预算和用量。 |
| POST `/api/v1/search-jobs/{id}/cancel` | 排队或等待下个阶段时立即取消，正在执行时返回取消标记。在安全检查点查询终态。 |

示例 202 响应节选如下。

```json
{
  "id": "67f0c6ed-ad29-410b-9830-6b652acae07a",
  "request_id": "86e68aab-b4a4-4476-952f-571fee47cbb0",
  "status": "queued",
  "current_stage": "keyword_planning",
  "progress": 0,
  "cancel_requested": false,
  "execution_mode": "fixture",
  "currency": "USD",
  "budget_limit": "0.0000",
  "estimated_cost": "0.0000",
  "reserved_cost": "0.0000",
  "actual_cost": "0.0000",
  "external_call_count": 0,
  "fixture_call_count": 0
}
```

默认每组织每天 UTC 50 个任务、排队加运行合计 10 个、运行并发 2 个。配置项为 `SEARCH_DAILY_LIMIT`、`SEARCH_OPEN_LIMIT`、`SEARCH_RUNNING_LIMIT`。同组织的创建和并发入场由组织行锁串行化。费用使用 4 位小数 USD，任务预算默认 0、请求上限 USD 100。任务行锁内预留，数据库检查实际与预留费用之和不超预算。未使用的预留在确定无需支付时释放，已确认调用可幂等结算。模拟费用为零，固定调用与外部确认用量分别计数。已发出而结果不明的真实调用需独立的待对账状态，后续接入前完善。

## 启动与调试

Compose 按 [README](../README.md) 启动。迁移完成后才启动 API、Worker 与 Dispatcher，Worker 和 Dispatcher 使用同一镜像。单独运行时在 `services/api` 用 `python -m alembic upgrade head`，Worker 和 Dispatcher 使用相同的 `DATABASE_URL`、`CELERY_BROKER_URL` 与 API 源码 PYTHONPATH。用 API 查看 job，排查异常时按 job UUID 查询 `search_stage_runs`、`search_stage_attempts`、`search_outbox` 和 `search_usage`。更新后可先关闭新请求入口，再由 Dispatcher 和 Worker 排空任务；回退旧 API 可以保留新增数据库表。执行 0002 downgrade 会移除搜索数据，生产回滚前须明确数据处置。

## 验证与限制

- 02B-1 开发前以忽略目录内的 ZIP 保存 61 个现有项目文件和 SHA-256 清单。对备份版本在 PostgreSQL 17.12 上执行 9 项第一阶段后端测试，全部通过。
- PostgreSQL 17.12 实际执行空库迁移、0001 增量升级及 `alembic check`。独立测试 schema 验证原有会话、组织、用户和企业记录继续可访问。
- 后端 pytest **29 项通过**，含真实 PG/Redis 的 Celery 测试、旧库升级及回退、组合外键、同组织并发幂等、预算与取消、重复消息、租约过期重领和事务回滚。现有 Starlette TestClient 与 HTTPX 组合发出一条弃用提示。
- Next.js standalone 构建与 TypeScript 检查通过。Playwright **2 项通过**，覆盖原有登录、八个页面及企业 CRUD，也验证经同源代理提交任务、重放与完成。
- 单独关闭 Redis 后，API 仍接收并保存排队任务，Outbox 记录实际投递错误。恢复 Redis 后 Dispatcher 补投，原任务达到 100%，记录 1 次 fixture 和 0 次外部调用。
- 实际重启 PostgreSQL 后，经 Next.js 使用原 Cookie 读取同一已完成任务，查询结果与重启前一致。
- 使用隔离的 PostgreSQL 17.12、Redis 8.10.3 和 Celery 5.7.0 验证。Compose 的 Redis 目标为 7，Docker 容器完整联动仍需在可用 Engine 上运行。
- `docker compose config --quiet` 通过。`up -d --build` 无法连接本机 Docker Engine，Windows 命名管道 `//./pipe/docker_engine` 不存在。有 Docker 的 Windows 宿主应先启用 WSL 2 后端或配置可用的 Docker Engine，确认 `docker info` 返回 Server 信息，再执行 `docker compose up -d --build` 与 `docker compose ps -a`。迁移容器应以 0 退出，API、Web、Worker 与 Dispatcher 应在运行。
