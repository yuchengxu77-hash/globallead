# 02B-4 测试报告

- 本地使用 Windows、Python 3.12、PostgreSQL 17.12、Redis 8.10.3、Celery 5.7.0 与 Trafilatura 2.3.1。测试库独立于主库。
- pytest 130 项通过，含原 60 项及新增 70 项。输出包含已有 Starlette HTTPX 弃用提醒和测试环境缺少可选 SOCKS 依赖提醒。阶段执行没有使用 SOCKS。Next.js 生产构建和 TypeScript 检查通过。
- 独立本地服务上 Playwright 2 项通过，覆盖原搜索、登录、审核、企业 CRUD，以及新增网页资料、来源和产品片段的浏览器展示。
- PostgreSQL 验证 0004 增量到 0005、空库完整迁移及 `alembic check`。历史迁移与本轮备份一致。
- 离线样本矩阵包括 5 个行业样式与 4 种语言交叉的 20 页，以及 10 个异常 HTML 变体；可在 `tests/test_html_extraction.py` 重现。固定整站包含首页、介绍、产品、联系四页。Brake components 必须出现于产品观察证据及其来源原文。
- 证据测试验证精确摘录、定位标签、页面哈希、内容变化、拒绝后隐藏、过期筛选、级联清理及推断失效。另测试同组织作用域、跨组织 API 返回 404、错误外键拒绝、一次入库及重投恢复。
- 安全用例覆盖注入式 DNS、连接发生身份不一致、TLS、跳转、代理环境、超时、大小和 HTTP 异常等。实际生产网络尚未验证。测试过程中未访问任何企业网站。

## Docker Compose

- 隔离项目完成 PostgreSQL 17.12、Redis 7.4.12、FastAPI、Next.js、Celery、Dispatcher 启动。迁移容器以 0 退出，版本为 0005。沿用旧测试卷时，迁移前后保留 12 条候选和 1 条审核记录。
- 停止 Redis 后提交任务，Outbox 记录投递失败。恢复 Redis 后同一任务完成四条查询和四页离线提取，从 API 回查产品片段及 SHA-256。
- 容器环境 Playwright 2 项通过。首轮镜像构建遇依赖下载不稳定，分层复用基础依赖后完成构建。业务验收通过。
