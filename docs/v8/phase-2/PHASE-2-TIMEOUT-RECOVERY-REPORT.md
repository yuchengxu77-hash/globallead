# GlobalLead AI V8 — 504 超时保护与历史任务恢复报告

- **任务编号**：`GL-V8-P2-FINAL-001` · **TASK-05**
- **日期**：`2026-12-06`
- **环境**：独立 QA `globallead-mvp`（`https://47.114.117.145`）真实登录态下的 V8 生产前端（`http://127.0.0.1:3008`）
- **实机截图**：`docs/v8/phase-2/screenshots/phase-2-final-qa/qa-504-timeout-guard-1440.png`
- **原始日志**：`docs/v8/phase-2/phase-2-final-qa-probe.json`、`docs/v8/phase-2/phase-2-final-b1-b5-playwright.log`

---

## 一、受控故障注入方案与执行结果

1. **注入方式**：在真实登录 `globallead-mvp` 的 V8 Discovery 页面上，通过 Playwright 浏览器网络层在请求抵达上游付费 AI 接口**之前**拦截 `POST /api/v1/catalog/analyze-list`，返回受控 HTTP **`504 Gateway Timeout`**（确保上游 DeepSeek 零调用）。
2. **验证步骤与实测结果**：
   - 勾选真实 QA 目录企业 `ZF Friedrichshafen AG`，点击「DeepSeek 分析」并确认发起分析。
   - 拦截器捕获到恰好 **`1` 次** `POST /api/v1/catalog/analyze-list` 并返回 `504`。
   - V8 顶部立即展示告警条：**「响应超时，请先查询已有结果」**。
   - 再次点击分析入口打开弹窗，前端展示黄色保护徽章：**「上次请求状态未知，已禁止重复提交」**，主操作按钮切换为只读 **「查询已有分析」**，不会发出第二次 `POST`。
   - 立即移除拦截规则恢复正常 QA 配置（`route_restored: true`）。
   - 校验真实 QA `GET /api/v1/deepseek/usage`：`model_calls` 测试前后均为 **`16`**，`search_calls` 测试前后均为 **`140`**（**零新增费用**）。

---

## 二、结论与边界声明

| 检查项 | 状态 | 说明 |
|---|---|---|
| 504 后仅发出 1 次 POST，禁止自动/手动重复提交 | **PASS** | 真实 QA 登录态受控上游前 504 注入实测通过（见截图 `qa-504-timeout-guard-1440.png`） |
| 零额外 DeepSeek 费用与零重复任务 | **PASS** | `model_calls: 16 → 16`、`search_calls: 140 → 140` |
| 故障注入配置恢复 | **PASS** | 仅作用于单次测试会话的浏览器路由拦截，测试结束已 `unroute` 并关闭浏览器 |
| `GET /analysis` 恢复已有历史载荷渲染 | **MOCK PASS** / 真实 QA **BLOCKED** | Mock 用例 2（`tests/v8-v3-prod.spec.ts`）验证 504 后调用 `GET /analysis` 恢复展示；真实 QA 无非空历史分析样本（同 TASK-03） |

> **边界声明**：本测试验证的是**客户端超时保护、禁止重复 POST 提交及只读恢复查询入口机制**，未模拟也**不冒充**已经验证了「真实上游处理计费后网关连接中断」的生产故障场景。
