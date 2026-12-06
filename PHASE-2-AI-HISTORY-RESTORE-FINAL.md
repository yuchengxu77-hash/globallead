# GlobalLead AI V8 — 历史 AI 分析读取与恢复最终复验报告

- **任务编号**：`GL-V8-P2-UNBLOCK-002` · **TASK-02（历史分析部分）**
- **日期**：`2026-12-06`
- **环境**：独立 QA `globallead-mvp`（`https://47.114.117.145`），经 V8 同源代理 `http://127.0.0.1:3008/api/v1`
- **原始日志**：`docs/v8/phase-2/phase-2-unblock-002-results.json`、`docs/v8/phase-2/phase-2-final-qa-probe.json`

---

## 一、真实 QA 历史 AI 分析阻塞已解除（PASS）

在全量扫描 QA 30 个 `search-jobs` 后定位到 3 条已完成的历史分析记录，并对主样本执行跨刷新只读恢复验证：

- **样本标识**：
  - `job_id`: `44730c81-8f45-4ffa-898b-6b6c94e9df7c`
  - `candidate_id`: `c855464d-cce1-4d63-b828-94fd18b1b7fd`
  - `assessment_id`: `3d21477f-5952-493b-9dfe-2763534c388b`
- **首次 GET 查询**：`GET /api/v1/search-jobs/44730c81-.../candidates/c855464d-.../analysis` → **`200 OK`**
  - `status: "completed"`、`provider: "mock"`、`total_score: 36`、`claims_count: 13`（每条结论均绑定具体 `evidence_id`）。
- **页面刷新后再次 GET 恢复**：返回 **`200 OK`**，返回完全一致的 `assessment_id: 3d21477f-5952-493b-9dfe-2763534c388b` 与完整分析载荷。
- **零新增计费校验**：全过程 `POST /catalog/analyze-list` 次数为 `0`，测试前后 `GET /api/v1/deepseek/usage` 均为 `model_calls: 16`、`search_calls: 140`。

---

## 二、与 504 超时保护机制的衔接

| 验收项 | 真实 QA 状态 | Mock 状态 | 说明 |
|---|---|---|---|
| 历史 AI 分析 GET 接口读取 | **PASS** | **MOCK PASS** | 真实 QA 返回 `200 OK`、完整评分与 13 条带 `evidence_id` 结论（已解除阻塞） |
| 刷新后重复 GET 恢复一致性 | **PASS** | **MOCK PASS** | 刷新前后 `assessment_id` 与载荷完全一致，零重复 POST |
| 受控 504 拦截阻断重复提交 | **PASS** | **MOCK PASS** | 上轮已在真实 QA 登录态验证（截图 `qa-504-timeout-guard-1440.png`），不重复计费 |
| 无新增 DeepSeek 费用 | **PASS** | — | `model_calls: 16 → 16`，`search_calls: 140 → 140` |
