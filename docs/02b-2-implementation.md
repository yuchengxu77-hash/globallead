# 02B-2 实施说明

## 变更

- `query_planner.py` 与 `query_vocabulary.py` 提供版本化确定性扩词，支持汽车零部件和机械设备样本。
- 迁移 `0003` 新增 `search_queries`、`search_query_candidates` 和候选复合唯一键。通过组织、任务和资源 UUID 的外键关联。原 0001、0002 迁移保留。
- `query_provider.py` 提供查询级输入、响应、错误与测试适配器。旧的 02B-1 provider 和执行器可用于旧契约测试。
- `query_runner.py` 在现有任务租约下持久化计划并顺序执行，查询之间查取消标记，完成一条就原子保存结果、关联和用量。已完成查询在恢复时跳过，旧租约不能提交。站点候选每任务最多 20 条。
- 下一步仍经现有四个占位阶段。新增只读查询 API，搜索页可启动、轮询、取消模拟任务并查看逐查询状态。

## 失败与预算

Query UUID 用作稳定逻辑调用键，SearchUsage 继续记录阶段尝试与此键的组合。预留、释放和已确认调用结算位于任务行锁内。重复投递、旧租约和已结束查询均不会再次确认结算。429 通过原有 Outbox 延迟重投，失败查询和成功查询各自持久化。当前模拟成本为零，未接入真实对账或供应商。词库语言以英文为主，行业分类与完整搜索结果管理留给后续阶段。

请求参数、状态与授权见 [接口契约](02b-2-api-contract.md)。下一阶段数据边界见 [交接](02b-2-handoff.md)。

## 验证

- PostgreSQL 17.12 在已有 0002 库上升级至 0003，`alembic check` 无差异。空库迁移和原有会话及企业数据的升级回归在独立 schema 上通过。
- pytest 39 项通过，包括真实 Redis/Celery 回归。Next.js Webpack 构建及 TypeScript 校验通过。
- 独立服务下 Playwright 2 项通过，覆盖同源 API 的四条查询、搜索页提交与展示、登录、八个页面和企业 CRUD。
- 独立 Compose 项目完整启动。先经 Engine 预拉取 Python 和 Node 基础镜像，解决首次构建的 Docker Hub 令牌连接超时。PostgreSQL 17.12 与 Redis 7.4.12 正常，迁移容器以 0 退出且数据库版本为 0003，API、Web、Worker 和 Dispatcher 均运行。
- 实际停止 Redis 后提交任务，Outbox 记录投递故障。重启 Redis 后，同一任务恢复到 completed，四条查询完成，确认模拟调用 4 次，外部调用 0 次。容器环境再次通过 Playwright 2 项。
