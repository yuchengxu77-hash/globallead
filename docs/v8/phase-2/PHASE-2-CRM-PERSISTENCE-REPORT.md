# GlobalLead AI V8 — CRM 首次入库与持久化验收报告

- **任务编号**：`GL-V8-P2-FINAL-001` · **TASK-02**
- **日期**：`2026-12-06`
- **环境**：独立 QA `globallead-mvp`（`https://47.114.117.145`），经 V8 同源代理 `http://127.0.0.1:3008/api/v1`
- **原始日志**：`docs/v8/phase-2/phase-2-final-qa-probe.json`、`docs/v8/phase-2/phase-2.1-real-qa-results.json`

---

## 验收状态汇总

| 检查项 | 真实 QA 状态 | Mock 回归状态 | 实测结果 |
|---|---|---|---|
| CRM 现有记录查询（`GET /companies`） | **PASS** | — | HTTP `200`，测试前后均为 `3` 家企业，无脏数据写入 |
| 目录可入库候选检查（`GET /catalog/companies?page=1`） | **PASS** | — | HTTP `200`，共 `1` 家企业（`ZF Friedrichshafen AG`，ID `42f1bb3a-8613-4226-92d9-9f8a33d973d4`，`identity_status=confirmed`），**未入库候选数为 `0`** |
| **首次 CRM 入库（HTTP 200/201）及刷新持久化** | **BLOCKED** | **MOCK PASS** | QA 目录中不存在尚未进入 CRM 的 `confirmed` 测试企业；遵守不伪造正式业务数据与不改库的约束，未强行造数 |
| **CRM 重复入库保护（HTTP 409）** | **PASS** | **MOCK PASS** | 提交 `POST /api/v1/catalog/companies/42f1bb3a-8613-4226-92d9-9f8a33d973d4/crm`（`{ request_id, confirmation: true }`）返回 **`409 Conflict`**（`Company already reviewed into CRM`），CRM 总数维持 `3` |
| 关联补充：目录收藏数据库持久化 | **PASS** | **MOCK PASS** | `PUT .../favorite?saved=true`（`200`）→ 整页刷新后 `favorites=true` 返回 `1` 条 → 恢复 `saved=false`（`200`）→ 刷新归零 |

---

## 阻塞原因与下一步条件

- **阻塞原因**：`globallead-mvp` 当前租户目录仅含 1 家企业（`ZF Friedrichshafen AG`），且该企业已存在于正式 CRM（ID `309228af-eef9-47d5-a402-0eeaabedb1a6`），无法在不违反数据隔离的前提下验证「新企业首次入库 → 刷新持久化 → 二次提交 409」完整闭环。
- **解除条件**：由批准的 QA 数据准备流程在 `globallead-mvp` 目录中导入 1 家标记为 QA 测试用途、且 `identity_status=confirmed` 的未入库企业后重新执行 TASK-02。
