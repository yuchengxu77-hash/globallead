# GlobalLead AI V8 — Phase 3 CRM QA 验收报告

- **任务编号**：`GL-V8-P3-CRM-001`
- **验收日期**：`2026-12-07`
- **QA 部署实例**：`i-bp15s1ulwuehxyr6x9q0`（`47.114.117.145`，Compose 项目 `globallead-mvp`）
- **部署镜像**：`globallead-mvp-web:v8-crm-qa`（回滚镜像 `globallead-mvp-web:v72-knowledge-qa` 与备份 `/opt/globallead-mvp-backups/v8-crm-20261207-predeploy/` 均已完整保留）
- **环境区分原则**：严格区分「静态/构建检查」「真实 QA 服务器端到端验证」「Mock UI 浏览器视觉测试」。

---

## 一、静态检查与生产构建（PASS）

| 检查项 | 命令 | 结果 |
|---|---|---|
| Next.js 路由类型生成 | `next typegen` | **PASS**（0 errors） |
| TypeScript 严格检查 | `tsc --noEmit` | **PASS**（0 errors） |
| Next.js 生产构建 | `next build --webpack`（本地 & 服务器 Docker 构建） | **PASS**（8/8 路由构建成功，含 `/crm` 与 `/companies/[id]`） |
| 单文件行数约束（≤200 行） | 16 个新增/重构 CRM 文件逐一统计 | **PASS**（最大 199 行） |

## 二、真实 QA 服务器部署与端到端验证（`globallead-mvp-web:v8-crm-qa` → `globallead-mvp-api-1` → PostgreSQL）

| 验证模块 | 实测结果 | 真实服务器证据 |
|---|---|---|
| V8 页面路由可用性 | **PASS** | `/`、`/crm`、`/discovery`、`/database`、`/trade`、`/supply-chain` 均返回 `200`；`/api/v1/health` 返回 `200` |
| 未登录安全门禁（401） | **PASS** | 经 `web-v8` 代理访问 `companies`、`contacts`、`email-templates`、`outreach-drafts`、`follow-up-tasks`、`sales-assignees` 均返回 `401` |
| 真实账户登录与租户隔离 | **PASS** | `qa-org2-admin@example.com` 登录 `200`，`/auth/me` 返回 `role=admin`、`organization=QA Second Org` |
| CRM 企业 CRUD & 持久化 | **PASS** | 创建企业 `c765bb10-d02f-4642-9cbf-df42a3b75e8f` 并读回验证通过 |
| 联系人全链路 + 409 + 禁止联系 | **PASS** | 创建 → 核验 → 过期版本号 `409` 拦截 → 联系偏好 `allowed` → 第二联系人 `opted_out` 生效（`email_eligibility=suppressed`）→ 归档 |
| 英文模板全链路 | **PASS** | 创建 → 编辑（v1→v2）→ 版本历史（2 版）→ 复制 → 归档 |
| 规则开发信（¥0 · 不发信） | **PASS** | `preview=true` & `preview=false`（`generation_method=rule_based`）→ 提交审核 → 退回修改 → 再提交 → 管理员批准 → **修改已批准草稿自动回退 `needs_review`** → 归档 |
| 跟进任务与动态逾期 | **PASS** | 获取 `sales-assignees` → 过去到期时间触发 `overdue=true` → 完成任务 → 新建并取消任务 |
| 企业活动时间线 | **PASS** | 写入 `source_type=manual` 人工沟通记录，拉取时间线共返回 `17` 条真实系统与人工事件 |

## 三、Mock UI 浏览器功能与 10 组响应式视觉测试（Playwright）

测试套件：`apps/web-v8/tests/crm-phase3.spec.ts`（`2 passed / 7.9s`）。
- 5 视口（`1440×900`、`1280×800`、`768×1024`、`390×844`、`320×800`）× Light/Dark 共 10 组全部零横向溢出（`scrollWidth - clientWidth <= 2px`）。
- 全部 10 张截图已归档至 `docs/v8/phase-3/screenshots/crm-*.png`。
