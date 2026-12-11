# GlobalLead AI V8 — Phase 2.1 真实后端联调报告

- **分支**：`feature/globallead-v8-apple-redesign`
- **代码基线提交号**：`1e5f97d58eee89641f3746f43b4c6ee7466e5bb8`（短号 `1e5f97d`）
- **前置交接提交号**：`8705ad7`（`PHASE-2.1-HANDOFF.md`）
- **执行时间**：`2026-12-05T14:17:06Z`
- **联调原始结果文件**：`docs/v8/phase-2/phase-2.1-real-qa-results.json`
- **真实 QA 实机截图**：`docs/v8/phase-2/screenshots/real-qa/real-qa-overview-1440-light.png`、`real-qa-discovery-1440-light.png`

---

## 1. 实际运行的后端及环境

1. **本地后端检查**：
   - 本地仓库根与 `services/api` 无 `.env`；现有 Docker 容器（`globallead02b4s2-api-1`、`globallead02b4s-api-1`、`globallead03cgate-api-1`、`globallead02b2qa-api-1`）均为 11–13 天前的旧里程碑镜像，非 V7.2（`0020` Schema）；临时目录中的 PostgreSQL 数据目录已无 `PG_VERSION`。
   - 遵循「不自行创建新数据库、不修改 Schema」约束，未新建本地库。
2. **实际联调后端（已有独立 QA 环境 `globallead-mvp`）**：
   - 上游后端：`https://47.114.117.145`（已发布 V7.2 `v72-4e90723-qa`，Schema `0020`）。
   - V8 前端与同源代理：本地运行 `apps/web-v8` 生产服务 `http://127.0.0.1:3008`，所有浏览器业务请求均经 `/api/v1/[...path]` 转发至固定 HTTPS 源；QA 网关 Basic Auth 凭据仅由服务端读取既有秘密文件，不暴露至浏览器或日志。

---

## 2. 登录认证结果（真实 QA）

| 检查项 | 请求路径 | 状态码 | 结果 |
|---|---|---|---|
| 未登录门禁 | `GET /api/v1/auth/me`、`/catalog/overview`、`/catalog/companies?page=1` | `401` / `401` / `401` | **PASS**（均返回 `请先登录`） |
| 真实 UI 登录 | V8 `#account-dialog` 提交 `POST /api/v1/auth/login`（`mvp-admin@example.com`） | `200` | **PASS**（建立 HttpOnly Cookie 会话） |
| 登录后身份确认 | `GET /api/v1/auth/me` | `200` | **PASS**（`role: admin`，组织：`GlobalLead 汽车零部件演示`） |
| 退出登录与会话失效 | `POST /api/v1/auth/logout` → `GET /api/v1/auth/me` | `204` → `401` | **PASS** |

---

## 3. 真实 API 状态码与验证结果（严格区分真实 API 与 Mock）

| 能力 | 真实 API 路径 | 状态码 | 耗时 | 真实联调结论 |
|---|---|---:|---:|---|
| 概览统计 | `GET /api/v1/catalog/overview` | `200` | 871 ms | **PASS**（`company_count: 1`, `valid_enterprises: 1`, `pending_review_rows: 0`；UI `svg.spark` 数量 `0`） |
| 月度用量 | `GET /api/v1/usage/current` | `200` | 481 ms | **PASS** |
| 待跟进任务 | `GET /api/v1/follow-up-tasks?status=todo&page_size=3` | `200` | 478 ms | **PASS**（`total: 1`） |
| 企业目录 | `GET /api/v1/catalog/companies?page=1` | `200` | — | **PASS**（`total: 1`, `page_size: 25`, `ZF Friedrichshafen AG`） |
| 免费规则匹配 | `POST /api/v1/catalog/match`（`product: automotive chassis`） | `200` | 873 ms | **PASS**（¥0，未触发付费 AI；该企业无此产品匹配，`items_count: 0`） |
| 企业详情与证据带 | `GET /api/v1/catalog/companies/42f1bb3a-...` | `200` | 864 ms | **PASS**（`identity_status: confirmed`, `sources: 1`, `reviewed_research: 0`；V8 行内证据带正常展开） |
| 收藏写入与持久化 | `PUT /api/v1/catalog/companies/42f1bb3a-.../favorite?saved=true/false` | `200` / `200` | — | **PASS**（刷新后持久化确认并原样恢复） |
| CRM 重复入库防线 | `POST /api/v1/catalog/companies/42f1bb3a-.../crm` | `409` | — | **PASS**（`Company already reviewed into CRM`，CRM 总数维持 `3`） |
| 既有官网证据读取 | 扫描 30 个 `search-jobs` 候选 `/website-evidence` | — | — | **未命中有效样本**（见第 7 节） |
| 既有 AI 分析读取 | 扫描 30 个 `search-jobs` 候选 `/analysis` | — | — | **未命中有效样本**（见第 7 节） |

---

## 4. 搜索、筛选、分页与收藏持久化结果（真实 QA）

- **关键词搜索**：`q=ZF` → `200`（`total: 1`）；`q=nonexistent-qa-999` → `200`（`total: 0`）。
- **多维筛选**：`country=DE`（`1`）vs `country=JP`（`0`）；`identity_status=confirmed`（`1`）vs `identity_status=candidate`（`0`）。
- **服务端分页**：`page=1` 返回 `page_size: 25, count: 1`；`page=2` 返回 `page: 2, total: 1, count: 0`。
- **收藏持久化**：`PUT .../favorite?saved=true`（`200`）→ 整页刷新 → `GET /catalog/companies?favorites=true` 返回 `total: 1` 且 `favorite: true`；随后恢复 `saved=false`（`200`）→ 整页刷新 → `favorites=true` 返回 `total: 0`。

---

## 5. CRM 数据库持久化结果

- QA 目录内仅有 1 家企业（`ZF Friedrichshafen AG`，ID `42f1bb3a-8613-4226-92d9-9f8a33d973d4`），此前已审核进入 CRM（`/companies` 总数 `3`）。
- 通过同源代理发送真实 `POST /api/v1/catalog/companies/42f1bb3a-8613-4226-92d9-9f8a33d973d4/crm`（`{ request_id, confirmation: true }`），后端准确返回 **`409 Conflict`**（`Company already reviewed into CRM`），`/companies` 总数前后均为 `3`，证明 CRM 鉴权、路由与 409 重复保护在真实 QA 上闭环生效。
- **未覆盖项**：QA 目录中无第二家「尚未入库的已确认 QA 测试企业」，未对真实 QA 伪造导入数据，因此**全新企业首次 POST 入库（200/201）数据库持久化**尚未在真实 QA 实测（此前仅在契约对齐 Mock `tests/v8-v3-prod.spec.ts` 中通过，不计入真实 API 通过）。

---

## 6. 费用与安全验证结果

- **零新增付费 DeepSeek 调用**：联调前后 `GET /api/v1/deepseek/usage` 均显示 `model_calls: 16`、`search_calls: 140`（差值均为 `0`）。
- **取消确认不产生调用（真实 UI）**：在 V8 Discovery 勾选企业、点击「DeepSeek 分析」并在确认弹窗点击「取消」，浏览器请求监听确认 `POST /api/v1/catalog/analyze-list` 次数为 **`0`**。
- **超时不重复提交**：真实 QA 未注入网关 504，该项由契约对齐 Mock（`tests/v8-v3-prod.spec.ts`，4/4 PASS）验证，明确归类为 Mock 验证。
- **安全与敏感信息**：全程通过同源代理传输，报告、日志与截图中无任何 Cookie、Token、密码或密钥明文。

---

## 7. 未通过 / 受环境数据限制项目及原因

1. **全新企业首次 CRM 写入（200/201）数据库持久化（阻塞于 QA 测试数据）**：QA 目录仅 1 家企业且已入 CRM（触发真实 409）；需在 QA 提供 1 家未入库且 `identity_status=confirmed` 的 QA 测试企业后复测。
2. **已有官网证据正文与已有 AI 分析记录读取（阻塞于 QA 有效样本）**：`ZF Friedrichshafen AG` 的 `reviewed_research` 为空，扫描 QA 全部 30 个 `search-jobs` 亦未发现处于有效保留期内的非空官网证据或 AI 分析载荷。
3. **非管理员 403 权限与跨租户隔离实测（阻塞于 QA 账号）**：当前 QA 秘密存储仅提供单个管理员账号（`mvp-admin@example.com`），缺少普通成员账号与第二租户账号。
4. **504 超时恢复（仅 Mock 覆盖）**：真实 QA 未模拟网关超时，仅在 Mock 回归中通过。

---

## 8. 结论与提交状态

- 在不新建库、不改 Schema、不产生付费 AI 调用的前提下，已完成 `globallead-mvp` QA 环境的真实登录态核心链路联调（认证、门禁、概览、目录搜索/筛选/分页、收藏持久化、规则匹配、企业详情、CRM 409 重复保护、取消分析零调用），并如实列出 4 项受 QA 数据/账号条件限制的待补测项。
- 停止修改，等待 ChatGPT Work 独立复验；不进入 Phase 3。
