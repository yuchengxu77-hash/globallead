# GlobalLead AI V8 — B1–B5 核心业务回归报告

- **任务编号**：`GL-V8-P2-FINAL-001` · **TASK-01**
- **日期**：`2026-12-06`
- **分支**：`feature/globallead-v8-apple-redesign`
- **构建与类型检查**：`tsc --noEmit` **PASS（0 错误）**；`next build --webpack` **PASS（exit 0）**
- **测试日志**：`docs/v8/phase-2/phase-2-final-b1-b5-playwright.log`（Playwright `4 passed (18.3s)`）、`docs/v8/phase-2/phase-2-final-qa-probe.json`

---

## B1–B5 分项回归结论

| 编号 | 验收内容 | 真实 QA 状态 | Mock 回归状态 | 关键证据与说明 |
|---|---|---|---|---|
| **B1** | AI 分析结果按企业 ID 关联（乱序/重复/缺失） | **BLOCKED**（不触发真实付费 AI 调用） | **MOCK PASS** | `tests/v8-v3-prod.spec.ts` 用例 1 验证 `[C, A, dup A]` + 缺失 `B` 严格按 `item.id` 关联，禁止下标匹配，缺失项标记 `结果缺失`。 |
| **B2** | CRM 真实业务闭环（首次写入/重复保护/关联） | **PARTIAL**：409 重复保护 **PASS**；首次写入 **BLOCKED** | **MOCK PASS** | 真实 QA `POST /catalog/companies/42f1bb3a-.../crm` 返回 `409 Conflict`（CRM 维持 3 家）；首次 200/201 写入与 409 关联在 Mock 用例 1 通过。 |
| **B3** | Overview 数据真实性（无硬编码趋势/区分 401 与 502） | **PASS** | **MOCK PASS** | 真实 QA Overview 渲染真实 KPI（`1 / 1 / 0`）、`svg.spark` 数量 `0`、未登录 `401` 门禁生效；Mock 用例 3 额外覆盖 `502` 接口失败重试态。 |
| **B4** | 商业证据合规（身份/许可/审核/保留期独立判断） | **PARTIAL**：身份与未审核离线层隔离 **PASS**；有效/撤销/过期正文 **BLOCKED** | **MOCK PASS** | 真实 QA 验证目录详情 `identity_status=confirmed` 与离线知识层「官网采集资料 · 未审核」独立隔离；Mock 用例 1 验证 `revoked` 及无效 `retain_until` 自动隐藏正文。 |
| **B5** | AI 费用、缓存与 504 超时保护 | **PASS**（取消确认 0 调用 + 受控 504 阻断重提） | **MOCK PASS** | 真实 QA 确认 `model_calls: 16→16`，受控 504 故障注入后仅 1 次 POST 且禁止重复提交；Mock 用例 1 & 2 验证 `{ peak, off_peak }`、`null` 缓存复用（`¥0`）与 `GET /analysis` 恢复。 |

---

## 多端与双主题回归（含 Phase 2.2 官网知识层）

- **测试命令**：`playwright test tests/v8-v3-prod.spec.ts`（基于最新 `next build --webpack` 产物，含 `WebsiteKnowledgeSection.tsx`）
- **结果**：**MOCK PASS（4/4，18.3s）**
- **覆盖矩阵**：Overview & Discovery × `1440×900` / `1280×800` / `768×1024` / `390×844` / `320×800` × Light / Dark = **20 / 20 组零横向溢出**。
- **Phase 2.2 真实 QA 联动检查**：**PASS**（`GET /catalog/local/knowledge/offline/stats` 200、`POST /catalog/local/knowledge/offline/search` 200 命中 5 条、`GET /catalog/local/companies/customs:cmp_004cc963f854f1d26ac3` 200 返回 31 条产品与 `review_status: unreviewed`）。
