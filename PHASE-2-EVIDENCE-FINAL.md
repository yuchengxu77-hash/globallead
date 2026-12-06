# GlobalLead AI V8 — CompanyEvidence 最终复验报告

- **任务编号**：`GL-V8-P2-UNBLOCK-002` · **TASK-02（证据部分）**
- **日期**：`2026-12-06`
- **环境**：独立 QA `globallead-mvp`（`https://47.114.117.145`），经 V8 同源代理 `http://127.0.0.1:3008/api/v1`
- **原始日志**：`docs/v8/phase-2/phase-2-unblock-002-results.json`

---

## 一、真实 QA 有效 CompanyEvidence 阻塞已解除（PASS）

- **真实样本定位**：`job_id: 44730c81-8f45-4ffa-898b-6b6c94e9df7c`、`candidate_id: c855464d-cce1-4d63-b828-94fd18b1b7fd`（`GlobalLead Fixture`）。
- **真实 API 响应**：`GET /api/v1/search-jobs/44730c81-.../candidates/c855464d-.../website-evidence` 返回 **`200 OK`**：
  - 采集许可：`decision: "allowed"`、`reason: "bundled_fixture_license"`、`policy_version: "site-access-1"`
  - 保留期限：`retain_until: "2027-02-22T14:42:05.884904+00:00"`（有效期内）
  - 证据载荷：共 **4 个抓取页面**、**16 条 `CompanyEvidence` 记录**，每条均包含 `source_excerpt`、`observed_value`、`source_locator`、`verification_status: "observed"`、`extracted_at`。
- **离线知识层边界隔离**：`GET /api/v1/catalog/local/companies/customs:cmp_004cc963f854f1d26ac3` 返回 `review_status: "unreviewed"`，与正式 `CompanyEvidence` 严格隔离。

---

## 二、分项验收状态

| 验收项 | 真实 QA 状态 | Mock 状态 | 说明 |
|---|---|---|---|
| 有效 `CompanyEvidence` 正文、来源、许可与保留期读取 | **PASS** | **MOCK PASS** | 真实 QA 返回 4 页 / 16 条有效证据正文与完整元数据（已解除阻塞） |
| 正式 `CompanyEvidence` 与 `offline_collector_unreviewed` 隔离 | **PASS** | — | 真实 QA 验证未审核离线采集资料独立展示，不混入正式证据层 |
| 已撤销 / 拒绝证据正文自动隐藏 | **BLOCKED** | **MOCK PASS** | QA 现有抓取样本为 `fixture_html`，字段审核写入接口受 `approved_public_source` 条件约束返回 `404`，缺少带公开授权源的撤销对照样本；Mock 用例 1 验证通过 |
| 已过期（`retain_until` 过期）证据正文自动隐藏 | **BLOCKED** | **MOCK PASS** | QA 现有全部快照 `retain_until` 均为 `2027-02-22`，无过期对照样本（不篡改数据库）；Mock 用例 1 验证通过 |

---

## 三、解除剩余证据对照项所需 QA 条件

- 在 QA 提供 1 条带公开授权源的已撤销/拒绝 `CompanyEvidence` 对照样本，以及 1 条 `retain_until` 已过期的对照样本。
