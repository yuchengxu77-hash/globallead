# GlobalLead AI V8 — CompanyEvidence 与历史 AI 分析读取报告

- **任务编号**：`GL-V8-P2-FINAL-001` · **TASK-03**
- **日期**：`2026-12-06`
- **环境**：独立 QA `globallead-mvp`（`https://47.114.117.145`），经 V8 同源代理 `http://127.0.0.1:3008/api/v1`
- **原始日志**：`docs/v8/phase-2/phase-2-final-qa-probe.json`、`docs/v8/phase-2/phase-2.1-real-qa-results.json`

---

## 验收状态汇总

| 检查项 | 真实 QA 状态 | Mock 回归状态 | 实测结果 |
|---|---|---|---|
| 目录企业详情读取（`GET /catalog/companies/{id}`） | **PASS** | **MOCK PASS** | HTTP `200`，返回 `identity_status=confirmed`、`sources: 1`、`reviewed_research: 0`；V8 行内三栏证据带正常展开 |
| 有效保留期内 `CompanyEvidence` 正文读取 | **BLOCKED** | **MOCK PASS** | `ZF Friedrichshafen AG` 的 `reviewed_research` 为空；只读扫描 QA 全部 `30` 个 `search-jobs` 候选 `/website-evidence` 未发现非空有效保留期样本；探测 `/companies/{id}/evidence` 返回 `404` |
| 失效 / 撤销 / 过期证据自动隐藏正文 | **BLOCKED** | **MOCK PASS** | QA 无对应真实样本；Mock 用例 1（`tests/v8-v3-prod.spec.ts`）验证 `revoked` 及非法 `retain_until` 自动隐藏正文摘录 |
| 历史 AI 分析记录读取与恢复（`GET /analysis`） | **BLOCKED** | **MOCK PASS** | 扫描 QA 全部 `30` 个 `search-jobs` 候选 `/analysis` 未发现非空历史分析载荷；不发起新的付费分析调用（`model_calls` 保持 `16`） |
| 官网离线知识层与正式 `CompanyEvidence` 边界隔离 | **PASS** | — | 真实 QA `GET /catalog/local/companies/customs:cmp_004cc963f854f1d26ac3` 返回 `review_status: unreviewed`（31 条产品），V8 明确标注「官网采集资料 · 未审核」，不混入正式 `CompanyEvidence` |

---

## 阻塞原因与下一步条件

- **阻塞原因**：QA 环境缺少处于有效 `retain_until` 窗口内的已审核 `CompanyEvidence` 样本、撤销/过期对照样本，以及可读取的非空历史 AI 分析记录。按任务书规定，**严禁使用虚构数据或 Mock 结果替代真实通过，本项明确标记为 BLOCKED**。
- **解除条件**：通过批准的 QA 数据准备流程提供上述有效/失效证据样本与 1 条既有历史 AI 分析记录后复测（全程只读，不新增 DeepSeek 调用）。
