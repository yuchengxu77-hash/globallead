# GlobalLead AI V8 — B1–B5 核心业务最终回归报告

- **任务编号**：`GL-V8-P2-UNBLOCK-002` · **TASK-04**
- **日期**：`2026-12-06`
- **分支**：`feature/globallead-v8-apple-redesign`
- **构建校验**：`tsc --noEmit` **PASS（0 错误）**；`next build --webpack` **PASS（exit 0）**
- **测试日志**：`docs/v8/phase-2/phase-2-final-b1-b5-playwright.log`（`4 passed (18.3s)`）、`docs/v8/phase-2/phase-2-unblock-002-results.json`

---

## B1–B5 最终回归矩阵（真实 QA 与 Mock 严格分离）

| 模块 | 最终验证要求 | 真实 QA 状态 | Mock 状态 | 更新说明 |
|---|---|---|---|---|
| **B1** | AI 结果按企业 ID 关联，禁止下标匹配 | **BLOCKED**（不触发付费 AI；保留边界） | **MOCK PASS** | Mock 用例 1 验证乱序/重复/缺失 ID；遵守禁止擅自产生 DeepSeek 费用原则，不将 MOCK PASS 改写为真实 PASS |
| **B2** | CRM 首次入库、持久化、409 重复保护 | 409 保护 & 合成隔离 **PASS** / 首次写入 **BLOCKED** | **MOCK PASS** | 真实 QA 确认 `409` 重复保护与 `synthetic` 隔离门禁生效；首次 200/201 写入待 QA 提供未入库的 `authorized_dataset` 企业 |
| **B3** | Overview 真实数据、区分 401 与接口失败 | **PASS** | **MOCK PASS** | 真实 QA 验证真实 KPI、`0` 条硬编码趋势、未登录 `401`；Mock 用例 3 覆盖 `502` 重试态 |
| **B4** | 四维合规状态独立、失效证据正文隐藏 | 有效 `CompanyEvidence` 读取 & 离线隔离 **PASS** / 撤销与过期对照 **BLOCKED** | **MOCK PASS** | 本轮已解除真实 QA 有效 `CompanyEvidence` 读取阻塞（4 页 / 16 条正文）；撤销与过期对照待 QA 样本补齐 |
| **B5** | 费用保护、504 阻断重提与历史恢复 | **PASS**（取消 0 调用 + 504 保护 + 历史分析 GET 恢复） | **MOCK PASS** | 本轮已解除真实 QA 历史 AI 分析读取与刷新恢复阻塞（`assessment_id: 3d21477f-...`，0 新增调用） |
