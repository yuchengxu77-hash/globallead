# GlobalLead AI V8 — CRM 首次入库与持久化最终复验报告

- **任务编号**：`GL-V8-P2-UNBLOCK-002` · **TASK-01**
- **日期**：`2026-12-06`
- **环境**：独立 QA `globallead-mvp`（`https://47.114.117.145`），经 V8 同源代理 `http://127.0.0.1:3008/api/v1`
- **原始日志**：`docs/v8/phase-2/phase-2-unblock-002-results.json`

---

## 一、QA 测试企业准备与合规门禁实测

1. 通过后端既有导入接口 `POST /api/v1/catalog/imports` 提交了明确标记的合成 QA 批次（`source_type: "synthetic"`，`batch_id: 4bed724f-4839-4784-9f60-0e4a9dce2968`，企业 `QA Test Precision Valve GmbH 20261206-528303`），返回 `202 Accepted`。
2. 待异步处理进入 `review` 状态后调用 `POST /api/v1/catalog/imports/4bed724f-.../review`（`approve`）返回 `200 OK`，批次摘要 `{"valid": 1, "failed": 0}`，最终状态 `approved`。
3. **合规门禁实测结果**：后端 `GET /api/v1/catalog/companies` 强制仅暴露 `source_type == "authorized_dataset"` 且具备有效 `DatasetPermission` 的批次，因此已批准的 `synthetic` 批次不会泄漏进入正式目录（目录总数仍为 `1`，CRM 总数仍为 `3`，**零污染**）。遵循「不得伪造 `authorized_dataset` 许可」原则，未冒充正式授权批次入库。

---

## 二、分项验收结果

| 验收项 | 真实 QA 状态 | Mock 状态 | 实测证据 |
|---|---|---|---|
| CRM 现有记录查询（`GET /companies`） | **PASS** | — | HTTP `200`，测试前后均为 `3` 家企业 |
| 合成测试数据与正式目录隔离门禁 | **PASS** | — | `synthetic` 批次 `4bed724f-...` 审批通过后未混入 `authorized_dataset` 目录 |
| 首次 CRM 入库（HTTP 200/201）及刷新持久化 | **BLOCKED** | **MOCK PASS** | QA 正式目录缺少未入库的 `authorized_dataset` + `confirmed` 测试企业 |
| CRM 重复入库保护（HTTP 409） | **PASS** | **MOCK PASS** | `POST /catalog/companies/42f1bb3a-.../crm` 返回 `409 Conflict`（`Company already reviewed into CRM`），无重复记录 |
| 目录收藏数据库持久化 | **PASS** | **MOCK PASS** | `PUT .../favorite?saved=true/false` 跨页面刷新持久化验证通过并原样恢复 |

---

## 三、QA 管理员所需准备事项

- 由 QA 管理员通过批准的 `authorized_dataset` 流程（带真实 QA 测试许可元数据）在 `globallead-mvp` 目录导入 1 家 `identity_status=confirmed` 且尚未入 CRM 的 QA 测试企业，随后即可完成首次入库 `200/201` 复验（测试后可按测试标记归档清理）。
