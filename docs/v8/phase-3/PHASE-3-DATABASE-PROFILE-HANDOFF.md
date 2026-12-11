# GlobalLead AI V8 — Phase 3 模块交接：企业数据库中心与企业深度画像

- **分支**：`feature/globallead-v8-apple-redesign`
- **日期**：`2026-12-06`
- **设计基线**：Atlas Command × Horizon Glass · Pacific Cobalt · Apple Design Skill（未改动已验收的 Overview 与 Discovery 视觉体系）
- **QA 联调环境**：`globallead-mvp`（`https://47.114.117.145`），经 V8 同源代理 `http://127.0.0.1:3008/api/v1`
- **联调原始日志**：`docs/v8/phase-3/phase-3-db-profile-qa.json`

---

## 一、交付页面与工程实现

1. **企业数据库中心（`/database`）**
   - 文件：`apps/web-v8/app/database/page.tsx`、`apps/web-v8/components/DatabaseCenterPage.tsx`
   - 能力：
     - 4 张实时资产 KPI 卡：本地主档与贸易库（`GET /catalog/local/status` → `276万+`）、官网采集企业（`GET /catalog/local/knowledge/offline/stats` → `171,146`）、官网产品记录（`738,564`）、当前租户授权目录（`GET /catalog/overview` → `1`）。
     - 双模式免费检索（`¥0`）：
       - **官网产品知识库（¥0）**：对接 `POST /catalog/local/knowledge/offline/search`，支持产品词/品名、国家代码、条数选择与快捷词，桌面端全宽表格、`<900px` 移动端专用卡片流。
       - **276 万主档匹配（¥0）**：对接 `POST /catalog/local/match`，执行 DuckDB 规则匹配（同源代理为 `/catalog/local/*` 调整超时预算至 `45s`）。
     - 严格来源与审核标注：明确标记 `官网采集资料 · 未审核`，不冒充正式 `CompanyEvidence`，不自动写入 CRM。
2. **企业深度画像（`/companies/[id]`）**
   - 文件：`apps/web-v8/app/companies/[id]/page.tsx`、`apps/web-v8/components/CompanyProfilePage.tsx`
   - 能力：
     - 自动识别本地主档 `canonical_id`（调用 `GET /catalog/local/companies/{id}`）与租户授权目录 UUID（调用 `GET /catalog/companies/{id}`）。
     - Hero 摘要卡（企业名、法定名、国家/行业/官网、身份状态、质量分 `0.95`、官网产品数 `31`）+ 合规边界提示条（`offline_collector_unreviewed`）。
     - 响应式 Bento 档案区：主营业务与行业应用、企业身份与关联统计（产品/贸易/联系人）、可实时筛选的官网产品明细卡片（含来源链接）、正式授权证据（`CompanyEvidence`）与 AI 分析（`¥0`）独立边界区。
3. **全局导航整合**
   - 文件：`apps/web-v8/components/AppShell.tsx`、`apps/web-v8/lib/api.ts`、`apps/web-v8/app/api/v1/[...path]/route.ts`
   - 顶部导航、移动端抽屉、命令面板新增「企业数据库」入口及 `G → B` 快捷键。

---

## 二、构建与真实 QA 浏览器验收结果

| 验收项 | 结果 | 证据 |
|---|---|---|
| TypeScript 校验（`tsc --noEmit`） | **PASS（0 错误）** | 生产构建内同步通过 |
| Next.js 生产构建（`next build --webpack`） | **PASS（exit 0）** | 路由 `/`、`/discovery`、`/database`、`/companies/[id]`、`/api/v1/[...path]` |
| 未登录 401 门禁（`/catalog/local/knowledge/offline/stats`） | **PASS（`401`）** | `phase-3-db-profile-qa.json` |
| `/database` 真实 QA 数据渲染 | **PASS** | `171,146` 企业、`738,564` 产品、默认检索 `valve` 返回 `20` 条真实企业 |
| `POST /catalog/local/match`（276万主档） | **PASS（`200 OK`）** | 45s 代理超时生效，真实 QA 返回 `200` |
| `/companies/[id]` 真实 QA 深度画像 | **PASS** | `Mth Tool Campnay Inc.`（`customs:cmp_004cc963f854f1d26ac3`），完整展示 `31` 条产品与未审核合规隔离提示 |
| 多端与双主题零横向溢出（8 组） | **PASS（8/8 零溢出）** | `database` & `profile` × `1440×900` / `390×844` × Light / Dark 全部 `overflow_px === 0` |
| AI 费用与安全控制 | **PASS** | 测试前后 `model_calls: 16 → 16`、`search_calls: 140 → 140`（**¥0 新增付费调用**），零密钥泄露，未改 V7.2/Schema/DuckDB |

---

## 三、实机响应式截图（`docs/v8/phase-3/screenshots/`）

- 企业数据库中心：`database-1440-light.png`、`database-1440-dark.png`、`database-390-light.png`、`database-390-dark.png`
- 企业深度画像：`profile-1440-light.png`、`profile-1440-dark.png`、`profile-390-light.png`、`profile-390-dark.png`

---

## 四、后续 Phase 3 模块排期

下一批按既定规划推进：**海关数据中心（`/trade`）** 与 **供应链关系分析（`/supply-chain`）**，继续复用既有 `/api/v1/trade/*` 接口与冻结视觉规范。
