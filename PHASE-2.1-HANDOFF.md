# GlobalLead AI V8 — Phase 2.1 交接报告

- **分支**：`feature/globallead-v8-apple-redesign`
- **代码交付提交号**：`1e5f97d`（完整 SHA：`1e5f97d58eee89641f3746f43b4c6ee7466e5bb8`）
- **视觉基线**：Atlas Command × Horizon Glass · Pacific Cobalt · Apple Design Skill（与 `V3-FINAL-ACCEPTANCE.md` 锁定规范一致，未做视觉体系重设计）
- **隔离边界**：未修改 V7.2、FastAPI 后端、数据库 Schema、`website-collector` 或数据清洗引擎；未提交任何 `.env` / `.local` / 秘密文件。

---

## 一、B1–B5 业务缺陷修复结果

| 编号 | 修复项 | 实现位置与说明 | 状态 |
|---|---|---|---|
| **B1** | AI 分析结果按 ID 关联 | `apps/web-v8/components/DiscoveryPage.tsx`：`POST /catalog/analyze-list` 响应严格按 `item.id`（兼容 `item.company_id`）建索引关联，严禁按数组下标匹配；自动去重重复 ID，对请求中缺失返回的企业标记 `status: 'missing'`（结果缺失）。 | 已修复并验证 |
| **B2** | CRM 真实业务闭环 | `apps/web-v8/components/DiscoveryPage.tsx` & `apps/web-v8/lib/api.ts`：通过 `#crm-dialog` 调用真实 `POST /catalog/companies/{id}/crm`（`{ request_id, confirmation: true, link_company_id }`）；按后端规则校验 `confirmed` + `admin`，处理 409 重复入库与已有 CRM 匹配关联（`link_company_id`），持久化 `已入 CRM` 状态。 | 已修复并验证 |
| **B3** | Overview 数据真实性 | `apps/web-v8/components/OverviewPage.tsx`：删除全部硬编码 `<Sparkline>` 趋势数组；严格区分 **未登录（401）**、**加载失败（非 401，带重试按钮）** 与 **暂无数据**，仅渲染 `/catalog/overview`、`/catalog/companies`、`/follow-up-tasks`、`/usage/current` 真实返回字段。 | 已修复并验证 |
| **B4** | 证据状态与权限解耦 | `apps/web-v8/components/InlineEvidenceRibbon.tsx` & `apps/web-v8/lib/api.ts`：独立读取并展示 `identity_status`、`sources[].permission` + `web.status`、`verification_status`、`retain_until`；正确处理 `revoked`、`rejected`、过期与无效日期（`isValidFutureDate`），失效/撤销证据自动隐藏正文摘录；展示 `purchase_facts` 统计；CRM 按钮仅遵循后端真实权限，不人为附加额外门禁。 | 已修复并验证 |
| **B5** | DeepSeek 费用、缓存与容错 | `apps/web-v8/lib/api.ts` & `apps/web-v8/components/DiscoveryPage.tsx`：`formatEstimatedCny()` 兼容 `{ peak, off_peak }` 对象、数字与 `null`；`classifyAiBucket()` 保证 `cached / completed / pending / blocked / missing` 统计严格互斥且总和等于已选企业数；区分历史费用、本次实际费用、估算费用与 `应用缓存复用 ¥0`；基础检索与规则匹配不调用付费 AI；验证取消确认（0 次调用）、504 超时阻断重复提交并通过 `GET /search-jobs/{job}/candidates/{candidate}/analysis` 恢复结果。 | 已修复并验证 |

---

## 二、工程构建、Mock 回归与 20 组视觉矩阵

> **声明**：以下 Playwright 测试基于与后端真实契约对齐的路由夹具（Mock），**不计入真实后端/QA 登录联调结果**。

| 验证项 | 命令 / 路径 | 结果 |
|---|---|---|
| TypeScript 类型检查 | `tsc --noEmit`（Node v24.21.0） | **PASS（0 错误）** |
| Next.js 生产构建 | `next build --webpack`（路由 `/`、`/discovery`、`/api/v1/[...path]`） | **PASS（exit 0）** |
| Playwright 业务 & 负例 & 视觉回归 | `apps/web-v8/tests/v8-v3-prod.spec.ts`（日志：`docs/v8/phase-2/phase-2.1-playwright.log`） | **4 / 4 PASS（13.0s）** |
| 20 组视觉矩阵 | 2 页面 × 5 视口（1440×900 / 1280×800 / 768×1024 / 390×844 / 320×800）× 2 主题（浅/深） | **20 / 20 零横向溢出** |

- **负例与专项验证覆盖**：
  1. B1/B2/B4/B5 综合：乱序返回 `[C, A, 重复 A]` + 缺失 `B`、`{ peak: "0.06", off_peak: "0.03" }` 费用对象、`cached: true` + `estimated_cny: null`（`应用缓存复用 ¥0`）、真实 CRM POST 与 409 重复处理、`revoked` 与无效 `retain_until` 隐藏摘录。
  2. B5 超时容错：504 超时后阻断重复提交并通过 `GET /analysis` 恢复（`analyzeCalls === 1`）。
  3. B3 真实性：Overview 存在 `0` 个 `svg.spark`，分别验证 401 未登录与 502 接口失败重试态。
  4. 900px 断点单挂载优化：`DiscoveryPage.tsx` 通过 `matchMedia('(max-width: 899px)')` 仅挂载桌面表格或移动端卡片之一，避免重复拉取证据接口；`app/globals.css` 修正 `<= 480px` 顶栏按钮尺寸避免挤压。
- **截图目录**：`docs/v8/phase-2/screenshots/v3-prod/p21-*.png`（共 20 张）。

---

## 三、真实业务 API 联调状态（与 Mock 严格分离）

- **探测日志**：`docs/v8/phase-2/phase-2.1-real-api-check.json`
- **检查目标**：本地后端 `http://127.0.0.1:8000`（`/api/v1/auth/me`、`/catalog/overview`、`/catalog/companies?page=1`）
- **实际结果**：`reachable: false`（`WinError 10061`，本地 FastAPI 后端进程当前未启动）。
- **结论**：本轮**未将** 401 或 Mock 响应计入真实业务通过结果；真实登录态下的后端接口读写及 CRM 数据库持久化仍待在运行中的本地后端或 QA 环境（`globallead-mvp`）使用真实账号会话复测。

---

## 四、尚未解决的问题

1. **真实登录态端到端联调待执行**：当前会话内本地 `127.0.0.1:8000` 后端未运行且无可用 QA 登录凭据，尚未完成真实认证 Cookie 下的搜索分页、收藏持久化、已有 AI 分析记录读取与 CRM 写入实测。
2. **遗留组件清理（非阻塞）**：`apps/web-v8/components/workspace.tsx` 为旧版未使用组件，目前保留且通过 `tsc --noEmit`，可在 Phase 3 确认无引用后移除。

---

交付已完成并提交至 `feature/globallead-v8-apple-redesign`，请交由 ChatGPT Work 进行独立源码与测试复验。
