# 第一阶段开发记录

## 已交付

- Next.js 后台包含八个导航入口、登录页及联系人、开发信和任务详情页。企业表格支持关键词、分页、加载、错误重试、空状态和完整 CRUD。
- FastAPI 提供 REST API、Swagger UI 和数据库健康检查。管理员通过交互式命令初始化，登录会话可撤销，企业数据按组织隔离。
- PostgreSQL 初始迁移包含组织、用户、登录会话和企业。企业域名由 API 规范化，组织内去重由数据库约束执行。
- Compose 编排数据库、Redis、一次性迁移、API、Web 和 Celery Worker。PostgreSQL 和 Redis 使用命名卷。

## 验证记录

- PostgreSQL 18 临时实例完成 `alembic upgrade head`，版本为 `0001`。`alembic check` 无待生成变更。重启数据库后，通过 Next.js API 仍可访问同一条企业记录和原登录会话。
- pytest 9 项通过，覆盖输入校验、健康检查、未登录访问、Cookie 会话、域名去重、企业 CRUD 和组织间隔离。
- Next.js 的 standalone 生产构建和 TypeScript 检查通过。Playwright 在 Edge 上运行 1 项端到端用例，通过首页登录、八个菜单、搜索输入校验、联系人和开发信详情、新增企业后刷新、筛选、编辑、删除、移动导航及退出。
- 宿主机的 Turbopack 在启动 CSS 构建子进程时失败，项目的前端开发与生产构建命令使用 Webpack。
- 官方 Docker Compose CLI v2.39.4 执行 `config --quiet` 通过。尝试 `up -d --build` 时，宿主机不存在 Docker Engine 命名管道，无法运行完整容器编排。实际应用验证使用本机临时 PostgreSQL、FastAPI 和 Next.js。

## 后续阶段

真实企业搜索、公开资料采集、联系人挖掘、AI 评分与草稿生成、正式邮件审批与发送、业务统计、多组织成员管理和计费仍待开发。搜索页仅校验输入。联系人、开发信、任务和分析提供明确标注的演示界面。

下一阶段可先落实搜索任务与企业证据的数据模型，确定组织隔离、任务幂等和来源核验流程，再接入获准使用的数据源。

# 02B-1 · 搜索任务基础设施

- Alembic `0002` 新增任务、阶段、尝试、Outbox、用量、候选及四张证据/推断表。组合外键校验组织和候选关系，原 `0001` 保留。
- `/api/v1/search-jobs` 支持 202 创建、组织内列表、详情和取消。提交幂等、配额、预算预留和用量结算由 PostgreSQL 控制。Worker 按租约与尝试号推进，Dispatcher 恢复过期阶段并补投。
- PostgreSQL 17.12 上空库与升级测试通过，原登录会话和企业记录可用。pytest **29 项通过**，Playwright **2 项通过**，Next.js standalone 构建与类型检查通过。
- 独立 FastAPI、Next.js、Celery、Dispatcher 与 Redis 8.10.3 联调通过。实际暂停 Redis 后，任务被 PostgreSQL 保留，恢复服务后原任务完成，外部调用数为零。
- Compose 配置有效。宿主缺少 Docker Engine 命名管道，完整容器启动与 Redis 7 镜像联动尚待验证。
- 当前仅执行 FixtureProvider，候选有明确测试来源且不会关联企业档案。真实数据授权、外部费用未知状态对账、数据留存清理和大规模队列压测待后续工作。

[实施说明](02b-1-implementation.md) · [02B-2 交接](02b-1-handoff.md)

# 02B-2 · 查询规划与模拟搜索

- 新增版本化规则词库与确定性关键词规划，单任务最多 4 条查询、20 条候选。Celery 顺序执行，记录查询状态、候选来源和费用，支持重试、部分成功和取消。
- Alembic `0003` 新增查询和查询候选关联表。保留原迁移，PostgreSQL 17.12 的空库、增量迁移和模型一致性验证通过。
- 增加 `GET /api/v1/search-jobs/{id}/queries`，搜索页可运行模拟任务、查看逐查询状态和取消。当前只有 FixtureProvider，实际调用费用为零。
- pytest 39 项通过。Next.js 生产构建与 TypeScript 检查通过，Playwright 2 项通过，覆盖模拟搜索页面、同源 API、登录与企业 CRUD。
- Compose 预拉取基础镜像后完整联调通过，PostgreSQL 17.12、Redis 7.4.12、迁移 0003、API、Web、Worker 和 Dispatcher 均已验证。实际停止 Redis 后，排队任务由 Outbox 保留，恢复 Redis 后四条查询完成。容器环境 Playwright 2 项通过。
- 可审阅后进入 02B-3 离线开发。共享域名和企业身份待下一阶段处理。供应商授权、并发压测和真实费用对账待商用前验证。

[实施](02b-2-implementation.md) · [接口](02b-2-api-contract.md) · [02B-3 交接](02b-2-handoff.md)

# 02B-3 · 网站身份线索与复核

- 0004 迁移按规范化 URL 去重，保留同主机多路径、来源与排名。新增离线 PSL、八类网站分类、可解释评分和待复核信号。
- 开放候选列表、详情和组织管理员审核，搜索页展示 Fixture 标签及审核状态。确认候选仍保留未核实的身份状态。
- pytest 60 项通过，Playwright 2 项通过，Next.js 生产构建及类型检查通过。隔离 Compose 完整启动并验证 0003 旧数据升级、Redis 停机后 Outbox 补投和网站识别。
- 可审阅后启动 02B-4 离线工作。正式网页访问仍需站点授权和出站防护；历史原始命中缺失部分无法追溯。

[实施](02b-3-implementation.md) · [测试](02b-3-test-report.md) · [02B-4 交接](02b-3-handoff.md)

# 02B-4 · 离线网页提取与来源证据

- 0005 扩展现有快照、候选和推断记录。使用 Trafilatura 2.3.1 从四页内置 Fixture 提取观察内容，保存来源、SHA-256、定位、规则版本、页面状态及保留期限。证据到期即隐藏，清理时失效关联推断。
- `website_extraction` 阶段支持取消、租约检查、重投和幂等入库。新增候选网页证据接口与搜索页资料面板，保留前序网站识别和组织审核。
- pytest 130 项通过，独立本地服务下 Playwright 2 项通过，Next.js 生产构建和类型检查通过。
- 隔离 Docker Compose 完整联动通过，Playwright 2 项复跑通过。0004 → 0005 保留旧候选和审核；实测 Redis 停机后任务补投并完成四页证据提取。
- SSRF、安全授权及 robots 用注入传输验收。真实网站访问、原始 HTML 持久化及浏览器渲染均关闭。真实试点仍待生产出站与连接一致性验收、域名许可清单和单独批准。可审阅后进入 02B-5 离线开发。

[实施](02b-4-implementation.md) · [安全](02b-4-security-report.md) · [测试](02b-4-test-report.md) · [02B-5 交接](02b-4-handoff.md) · [试点方案](02b-4-live-pilot-plan.md)

# 02B-5 · 企业证据分析与评分

- `0006` 扩展分析版本、证据关联和人工反馈。Celery 在 `ai_analysis` 阶段运行模拟模型，统计维度分数及证据依据。拒绝、到期或权限变化后，接口停止展示失效分数。
- 搜索候选页可展开模拟分析报告并提交人工反馈。采购信号独立计算，合成证据的已核实采购得分为零。
- 后端 pytest 150 项通过，Compose 环境 Playwright 2 项通过，生产构建和类型检查通过。完成隔离 Compose 增量迁移和 Redis 停机补投验证。真实模型网络调用 0 次。通过 02B-5 审阅后可开始 02B-6 离线工作台。

[实施](02b-5-implementation.md) · [分析契约](02b-5-analysis-contract.md) · [测试](02b-5-test-report.md) · [交接](02b-5-handoff.md) · [模型启用计划](02b-5-model-activation-plan.md)

# 02B-6 · 获客工作台与受控入库

- AI 客户搜索页接通任务历史、六阶段进度、候选筛选排序分页、证据和评分详情、网站审核历史及分析反馈。企业客户库支持从重复提示深链接查看企业。
- 迁移 `0007` 增加疑似重复标记及入库审计。预览校验来源、证据、审核与重复企业。正式入库要求管理员确认并在事务内复验。Fixture 写入被服务端和原有数据库约束阻止。
- 后端 pytest 157 项、Compose 环境 Playwright 2 项通过。生产构建、类型检查、增量迁移和 Redis 中断后的补投通过。真实搜索、采集和模型调用均为零。真实数据试点准备等待审阅。

[实施](02b-6-implementation.md) · [接口](02b-6-api-contract.md) · [测试](02b-6-test-report.md) · [用户指南](02b-6-user-guide.md) · [交接](02b-6-handoff.md)

# 03A · 联系人、开发信草稿与销售跟进

- 联系人、AI 开发信和任务中心使用真实数据库记录。企业详情汇总联系人、草稿、跟进任务和客户开发时间线。
- `0008` 增加联系人来源、渠道偏好和禁止联系摘要、模板与版本、规则草稿、审核历史、跟进任务及人工活动。审核后修改重新进入待审核。
- 后端 pytest 166 项、Compose 环境 Playwright 3 项通过。生产构建、类型检查、增量迁移和 Redis 恢复通过。实际邮件发送和真实 AI 调用均为零。后续服务接入等待审阅。

[实施](03a-implementation.md) · [接口](03a-api-contract.md) · [测试](03a-test-report.md) · [用户指南](03a-user-guide.md) · [交接](03a-handoff.md)

# 03B · 模拟邮件发送队列与自动跟进

- 模拟账户、持久发送计划、发送前双重资格校验、组织与账户额度、联系人频率控制、模拟事件及 CRM 时间线已接通。结果未知进入人工复核。
- `0009` 保存邮件计划和事件，绑定草稿的审核版本及接收人摘要。联系人退出阻止后续提交。匿名化清理邮件任务摘要，历史自由文本进入人工复核范围。
- pytest 180 项、Compose 环境 Playwright 4 项通过。邮件 Redis 中断恢复实测两次发布、一次模拟提交。真实邮箱连接、收发和 AI 调用保持关闭。真实试点仅有审批方案。

[实施](03b-implementation.md) · [接口](03b-api-contract.md) · [测试](03b-test-report.md) · [安全](03b-security-report.md) · [用户指南](03b-user-guide.md) · [交接](03b-handoff.md) · [试点审批](03b-live-email-pilot-plan.md)
# 03C · 套餐订阅、组织成员、用量与平台运营

- `0010` 增加套餐版本、组织订阅、邀请与商业审计。组织管理员可以邀请及停用成员，查看额度和账期，在模拟模式中变更套餐。平台管理权限通过部署命令授予及撤销，所有变更写入审计。
- 业务入口执行服务端额度检查，异步查询、分析及邮件仍使用既有任务和账本。历史组织保留原有业务限制。平台运营页面提供汇总、套餐发布及组织额度调整。
- pytest 188 项、Compose 环境 Playwright 5 项通过。生产构建、类型检查、`0009` 至 `0010` 升级及 Redis 中断恢复通过。真实支付、邮件、外部搜索、网页采集与 AI 调用均为零。

[实施](03c-implementation.md) · [接口](03c-api-contract.md) · [测试](03c-test-report.md) · [安全](03c-security-report.md) · [用户指南](03c-user-guide.md) · [交接](03c-handoff.md) · [计费启用计划](03c-billing-activation-plan.md)

# 02B-4S · 真实采集安全基础的离线验证

- 03C 最终重建镜像和隔离空库验收通过。全量 pytest 188 项、Playwright 5 项。PostgreSQL 空库就绪探测改用 TCP。
- 独立 Worktree 新增无网络采集容器、签名任务和结果校验、数值地址拨号及本地 TLS 检查。pytest 回归 190 项，采集容器测试 8 项通过。运行中容器无法访问 QA PostgreSQL、Redis 和 API。
- **No-Go**。采集任务调度与授权、正式 Linux 出口、跨 Worker 限流、证据授权及撤销、SaaS 接入和漏洞审查仍待完成。数据库保持 0010，真实采集关闭。

[实施](02b-4s-implementation.md) · [安全审计](02b-4s-security-audit.md) · [测试](02b-4s-test-report.md) · [试点草案](02b-4s-pilot-runbook.md) · [交接](02b-4s-handoff.md) · [合并计划](02b-4s-changes-and-merge-plan.md)

# 02B-4S-2 · 批准测试采集链路

- 批准测试模式接通组织授权、持久任务租约、签名文件通道、独立无网络采集器、证据和模拟分析。撤销授权使相关证据及报告失效。迁移 `0011` 保留历史迁移。
- 复跑基线 pytest 190 项，接入后 pytest 195 项与 Playwright 6 项通过。空库及 0010 增量迁移和 Alembic 检查通过。
- **No-Go**。公网出口、生产 DNS 安全、请求级限流及即时撤销、正式漏洞扫描及试点授权仍待验收。真实访问保持关闭。

[实施](02b-4s-2-implementation.md) · [测试](02b-4s-2-test-report.md) · [安全审计](02b-4s-2-security-audit.md) · [API](02b-4s-2-api-contract.md) · [交接](02b-4s-2-handoff.md) · [合并计划](02b-4s-2-merge-plan.md)

# 02B-4S-3 · 采集传输和签名通道加固

增加默认拒绝的出口策略原型、DNS 等待与并发界限、拨号前和 TLS 握手中取消，以及暂存消息文件与尺寸检查。原 Worktree 和迁移 0011 保留。复跑 pytest 196、Playwright 6、采集专项 15 项通过。

**No-Go**。独立公网网关、生产动态授权和共享限流、正式 Linux 网络实测及 CVE 扫描仍未完成。真实采集继续关闭。

[实施](02b-4s-3-implementation.md) · [测试](02b-4s-3-test-report.md) · [安全](02b-4s-3-security-audit.md) · [供应链](02b-4s-3-supply-chain-audit.md) · [网络手册](02b-4s-3-network-runbook.md) · [交接](02b-4s-3-handoff.md) · [合并计划](02b-4s-3-merge-plan.md)

# 02B-4S-4 · 独立批准测试网关

批准测试路径接入独立网关与权威授权进程，使用现有审批与已预留额度。Redis 原子消费每任务请求额度并拒绝重复 URL。隔离 Docker 已联动验证两次实际许可、证据入库及撤销。采集器和网关仅有回环接口，公网出口保持关闭。

生产请求级全局和域名限流、正式 Linux 出口、实际重绑定和绕行测试、生产凭证隔离及 CVE 扫描仍待验收。当前为 No-Go。

[实施](02b-4s-4-implementation.md) · [测试](02b-4s-4-test-report.md) · [安全](02b-4s-4-security-audit.md) · [部署](02b-4s-4-network-deployment.md) · [供应链](02b-4s-4-supply-chain-audit.md) · [交接](02b-4s-4-handoff.md) · [合并](02b-4s-4-merge-plan.md)
