# 02B-4S 测试报告

日期 2026-11-22。测试环境使用独立 PostgreSQL 数据卷与 Redis，采集容器另使用无网络的独立 Compose 项目。

| 范围 | 结果 |
| --- | --- |
| 03C 最终镜像回归 | 完整 pytest 188 项和 Playwright 5 项通过。TypeScript 和 Next.js 生产构建通过 |
| 03C 平台汇总 | 最新容器与宿主机源码哈希一致。平台权限 403 → 200 → 403。注入一条隔离失败记录后，搜索用量与失败数各增加 1 |
| 02B-4S 后端回归 | pytest 190 项通过，包括真实隔离 Celery/Redis 集成测试。用已验证的测试容器运行改动后的策略与测试 |
| 02B-4S 采集容器 | 8 项签名、模拟任务、局部资源限制与回环 TLS 测试通过 |
| 网络隔离 | 此采集容器无默认路由，实际连接 QA PostgreSQL、Redis 和 API 均不可达。容器无业务凭证配置，以非 root 运行、capabilities 为零、根文件系统写入失败 |
| 数据库 | 02B-4S 隔离项目空库迁移到 0010，Alembic check 通过。没有新增迁移。原数据卷保留 |
| 生产网络 | 未验证公网 DNS 重绑定、受控代理、正式 Linux egress 和宿主机隔离 |
| 故障恢复 | 旧 Celery/Redis 集成通过。新增采集任务持久恢复与重放未实现，未验收 |
| 外部访问 | 真实企业网站、真实模型、真实搜索、邮件发送及收费接口调用均为零 |

采集容器复验可在 Worktree 中执行。

```sh
docker compose -f infra/fetch.compose.yaml -p globallead02b4s-fetch up --build -d --wait
docker compose -f infra/fetch.compose.yaml -p globallead02b4s-fetch exec -T fetch-worker python - < services/fetch/tests/socket_checks.py
```

TLS 测试证书在容器临时目录生成并清理。依赖版本见 [本地清单](02b-4s-dependency-inventory.md)。

02B-4S 专用 Compose 的 PostgreSQL、Redis、API、Web、业务 Worker 和 Dispatcher 均已实际启动。Fetch Worker 在独立项目同时运行。前端沿用源码未变化的 03C 镜像。业务 Worker 使用已验收镜像和更新策略构建了 QA 镜像，隔离环境 Playwright 全量 5 项通过，耗时 40.7 秒。

在 02B-4S 专用 Redis 停止期间，通过 Web API 创建一条离线搜索，任务保留为 queued。Redis 启动后任务自动完成，4 次 Fixture 调用、0 次外部调用。采集进程的故障重放仍待实现。
