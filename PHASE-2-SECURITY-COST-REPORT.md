# GlobalLead AI V8 — 安全与费用控制检查报告

- **任务编号**：`GL-V8-P2-FINAL-001`
- **日期**：`2026-12-06`
- **分支**：`feature/globallead-v8-apple-redesign`
- **原始日志**：`docs/v8/phase-2/phase-2-final-qa-probe.json`、`docs/v8/phase-2/phase-2.1-real-qa-results.json`

---

## 一、AI 费用控制验证（真实 QA）

| 指标 | 测试前 | 测试后 | 差值 | 结论 |
|---|---:|---:|---:|---|
| `model_calls`（`GET /deepseek/usage`） | `16` | `16` | `0` | **PASS**（零新增付费大模型调用） |
| `search_calls`（`GET /deepseek/usage`） | `140` | `140` | `0` | **PASS**（零新增联网搜索调用） |
| 基础检索与规则匹配（`/catalog/companies`、`/catalog/match`） | — | — | `¥0` | **PASS**（不触发付费 AI） |
| 官网离线知识层（`/catalog/local/knowledge/offline/*`） | — | — | `¥0` | **PASS**（纯只读离线查询，不触发 AI、不入 CRM） |
| 取消 DeepSeek 确认弹窗 | — | — | `0 次 POST` | **PASS**（`analyze_post_calls === 0`） |
| 受控 504 超时保护 | — | — | `1 次拦截 / 0 次重提` | **PASS**（上游前拦截，未触达计费上游） |

---

## 二、安全与隔离检查

| 安全约束 | 状态 | 验证证据 |
|---|---|---|
| 同源代理 `/api/v1/[...path]` | **PASS** | `apps/web-v8/app/api/v1/[...path]/route.ts` 固定目标 HTTPS 源，校验 `API_GATEWAY_ORIGIN`，强制 `Cache-Control: no-store` 与 `redirect: manual` |
| HttpOnly Cookie 与写入头校验 | **PASS** | 真实 QA 登录下发 HttpOnly Cookie，写请求携带 `X-GlobalLead-Request: 1`，退出后会话立即失效（`204 → 401`） |
| 浏览器端零 QA 密钥暴露 | **PASS** | QA 网关密码仅由服务端 `route.ts` 读取 `API_GATEWAY_PASSWORD_FILE`，无 `NEXT_PUBLIC_` 秘密变量 |
| 日志与报告脱敏 | **PASS** | 所有报告、JSON 日志与截图均不含 Cookie、Token、密码或密钥明文 |
| 代码与数据库隔离 | **PASS** | 未修改 V3、V7.2、后端代码、PostgreSQL Schema、DuckDB 或官网离线知识库；CRM 企业数测试前后均为 `3` |
| RBAC 多角色与跨租户隔离 | **BLOCKED** | 未登录 401 与管理员会话 **PASS**；普通成员与第二组织账号待 QA 提供后复测（见 `PHASE-2-RBAC-TENANT-REPORT.md`） |
