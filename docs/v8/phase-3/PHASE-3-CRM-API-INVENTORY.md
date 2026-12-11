# GlobalLead AI V8 — Phase 3 CRM 后端能力盘点（API Inventory）

- **任务编号**：`GL-V8-P3-CRM-001` · **TASK-01**
- **日期**：`2026-12-07`
- **分支**：`feature/globallead-v8-apple-redesign`
- **源码核对**：`services/api/app/contact_routes.py`、`outreach_routes.py`、`followup_routes.py`、`companies.py`、`main.py`
- **迁移核对**：`services/api/migrations/versions/0008_sales_workflow.py`（已包含 `contacts`、`contact_communication_preferences`、`contact_suppressions`、`email_templates`、`email_template_revisions`、`outreach_drafts`、`sales_follow_up_tasks`、`customer_activities`）
- **QA 探测环境**：`https://47.114.117.145`（仅未登录门禁实测，不伪造已登录写入结果）

---

## 一、CRM 现有接口盘点

| 模块 | 接口路径 | 方法 | 权限与门禁 | 版本 / 幂等与边界 | QA 未登录实测 |
|---|---|---|---|---|---:|
| CRM 企业 | `/api/v1/companies` | `GET` | 登录必需，租户隔离 | 分页 `page`/`page_size`，域名组织唯一约束 `409` | `401` (`257 ms`) |
| CRM 企业 | `/api/v1/companies/{company_id}` | `GET` | 登录必需，租户隔离 | 非本组织或不存在返回 `404` | — |
| 联系人 | `/api/v1/contacts` | `GET` / `POST` | 登录必需；`POST` 需 `X-GlobalLead-Request: 1` | 必填 `company_id/source_type/source_reference/collection_purpose` | `401` (`110 ms`) |
| 联系人 | `/api/v1/contacts/{id}` | `GET` / `PATCH` | 登录必需；`PATCH` 需写入头 + `version` | 版本冲突返回 `409`；归档联系人不可编辑 | — |
| 联系人合规 | `/api/v1/contacts/{id}/preference` | `POST` | **仅 admin** + 写入头 + `version` | `unknown/allowed/blocked/opted_out`；写入 `contact_suppressions` 禁止联系 | — |
| 联系人核验 | `/api/v1/contacts/{id}/verification` | `POST` | **仅 admin** + 写入头 + `version` | `verified` 需邮箱与人工证明；`opted_out` 不可改 | — |
| 联系人治理 | `/api/v1/contacts/{id}/{archive\|anonymize}` | `POST` | **仅 admin** + 写入头 + `version` | 匿名化仅清当前档案，历史活动/草稿标注 `privacy_review` | — |
| 邮件模板 | `/api/v1/email-templates` | `GET` / `POST` | 登录必需；`POST` 需写入头 | 白名单变量校验（8 个变量），创建即写初始修订 | `401` (`71 ms`) |
| 邮件模板 | `/api/v1/email-templates/{id}` | `GET` / `PATCH` | 登录必需；`PATCH` 需写入头 + `version` | `GET` 返回版本历史；归档模板 `409` | — |
| 邮件模板 | `/api/v1/email-templates/{id}/{copy\|archive}` | `POST` | 登录必需 + 写入头 + `version` | 复制生成新模板，归档递增版本 | — |
| 授权证据 | `/api/v1/companies/{id}/outreach-evidence` | `GET` | 登录必需，租户隔离 | 仅返回已审核且 `outreach_draft_authorized` / Wikidata 证据 | — |
| 开发信生成 | `/api/v1/outreach-drafts/generate` | `POST` | 登录必需 + 写入头 | 支持 `?preview=true`；最多 8 条证据；`ai_model=null` 走免费规则引擎（¥0） | — |
| 开发信草稿 | `/api/v1/outreach-drafts` | `GET` | 登录必需，租户隔离 | 支持 `company_id` / `contact_id` 筛选 | `401` (`112 ms`) |
| 开发信草稿 | `/api/v1/outreach-drafts/{id}` | `GET` / `PATCH` | 登录必需；`PATCH` 需写入头 + `version` | 修改已批准草稿自动回退 `needs_review` | — |
| 开发信审核 | `/api/v1/outreach-drafts/{id}/{action}` | `POST` | `submit-review` 成员；`approve/return/archive` **仅 admin** | 状态机校验 + 证据时效校验；**不触发真实发信** | — |
| 跟进任务 | `/api/v1/follow-up-tasks` | `GET` / `POST` | 登录必需；`POST` 需写入头 | `status` 仅 `todo/in_progress/completed/cancelled`；`overdue` 动态计算 | `401` (`250 ms`) |
| 跟进任务 | `/api/v1/follow-up-tasks/{id}` | `GET` / `PATCH` | 登录必需；`PATCH` 需写入头 + `version` | `due_at` 要求 `AwareDatetime`（带时区） | — |
| 跟进任务 | `/api/v1/follow-up-tasks/{id}/{complete\|cancel}` | `POST` | 登录必需 + 写入头 + `version` | 已结束任务返回 `409` | — |
| 销售负责人 | `/api/v1/sales-assignees` | `GET` | 登录必需，租户隔离 | 返回当前组织用户列表 | `401` (`140 ms`) |
| 活动时间线 | `/api/v1/companies/{id}/activities` | `GET` / `POST` | 登录必需；`POST` 需写入头 | `POST` 写入 `source_type=manual`，禁止未来时间（`422`） | — |

## 二、模板变量白名单（后端 `outreach_routes.py` 实核）

`{{company_name}}`、`{{contact_name}}`、`{{contact_title}}`、`{{product_name}}`、`{{product_category}}`、`{{target_market}}`、`{{sender_company}}`、`{{sender_name}}`

## 三、合规与架构结论

1. 既有 03A CRM 后端路由与 Alembic 迁移 `0008_sales_workflow.py` 完整可用，本轮**零新建数据库表、零重构后端路由**。
2. 所有写接口统一通过 `apps/web-v8/lib/api.ts` 自动附带 `X-GlobalLead-Request: 1` 及 `credentials: 'same-origin'`。
3. 本轮前端严格固定 `ai_model: null`、`ai_thinking: false`、`ai_use_evidence: false`，不产生任何付费 AI 调用，也不接入真实邮件发送。
