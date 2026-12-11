# GlobalLead AI V8 — 安全与费用控制最终复验报告

- **任务编号**：`GL-V8-P2-UNBLOCK-002` · **TASK-05**
- **日期**：`2026-12-06`
- **环境**：独立 QA `globallead-mvp`（`https://47.114.117.145`），经 V8 同源代理 `http://127.0.0.1:3008/api/v1`
- **原始日志**：`docs/v8/phase-2/phase-2-unblock-002-results.json`

---

## 一、DeepSeek 费用与调用复验（真实 QA）

| 指标 | UNBLOCK-002 测试前 | UNBLOCK-002 测试后 | 差值 | 结论 |
|---|---:|---:|---:|---|
| `model_calls`（`GET /deepseek/usage`） | `16` | `16` | `0` | **PASS**（零未授权付费大模型调用） |
| `search_calls`（`GET /deepseek/usage`） | `140` | `140` | `0` | **PASS**（零未授权联网搜索调用） |
| 历史 AI 分析读取（`GET /analysis`） | — | — | `¥0` | **PASS**（纯只读恢复 `3d21477f-...`） |
| 非管理员调用 `/catalog/analyze-list` | — | — | `403` / `0 次调用` | **PASS**（权限门禁在计费前拦截） |

---

## 二、安全、脱敏与数据隔离复验

| 检查项 | 状态 | 实测证据 |
|---|---|---|
| 同源 `/api/v1` 代理、HttpOnly Cookie、`X-GlobalLead-Request` | **PASS** | 全程经 `apps/web-v8/app/api/v1/[...path]/route.ts`，退出后 Cookie 立即失效（`204 → 401`） |
| QA 密钥仅服务端读取、浏览器零暴露、日志脱敏 | **PASS** | 报告、JSON 与截图零密码/Cookie/Token；新建普通成员密码仅驻留运行内存 |
| 正式 CRM 与目录零污染 | **PASS** | 测试前后正式目录维持 `1` 家、正式 CRM 维持 `3` 家；合成批次 `4bed724f-...` 被隔离于正式目录之外 |
| DuckDB 与官网离线知识层只读 | **PASS** | 未修改 V3/V7.2、PostgreSQL Schema、DuckDB 或离线知识库 |
| 测试数据审计记录 | **PASS** | 本轮创建的合成测试批次（`batch_id: 4bed724f-4839-4784-9f60-0e4a9dce2968`）与普通成员账号（`qa-v8-rbac-20261206-5ff8@example.com`）均带明确 `20261206` QA 标记，可审计追踪 |
