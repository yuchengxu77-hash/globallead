# GlobalLead AI V8 — RBAC 与多租户隔离验证报告

- **任务编号**：`GL-V8-P2-FINAL-001` · **TASK-04**
- **日期**：`2026-12-06`
- **环境**：独立 QA `globallead-mvp`（`https://47.114.117.145`），经 V8 同源代理 `http://127.0.0.1:3008/api/v1`
- **原始日志**：`docs/v8/phase-2/phase-2-final-qa-probe.json`

---

## 验收状态汇总

| 场景 | 测试内容 | 真实 QA 状态 | 实测结果 |
|---|---|---|---|
| **未登录** | 核心接口与离线知识层 401 门禁 | **PASS** | `GET /auth/me`、`GET /catalog/overview`、`GET /catalog/companies?page=1`、`GET /companies`、`GET /catalog/local/knowledge/offline/stats`、`POST /catalog/local/knowledge/offline/search` 全部返回 **`401`** |
| **同组织管理员** | 登录后访问授权业务（`mvp-admin@example.com`，`role: admin`，组织：`GlobalLead 汽车零部件演示`） | **PASS** | `/auth/login` `200` → `/auth/me` `200` → 概览/目录/规则匹配/离线知识层均 `200`；退出登录 `POST /auth/logout` `204` 后 `/auth/me` 恢复 `401` |
| **同组织普通成员** | 角色权限校验（CRM 写入、AI 分析等受限操作按后端契约返回 403/拒绝） | **BLOCKED** | 既有 QA 秘密存储仅提供单个管理员账号（`account-password.txt`），未提供普通成员账号；遵守不绕过认证、不私自建库/造账号约束 |
| **第二组织测试账号** | 跨组织企业目录、CRM、Evidence、离线知识层数据隔离校验 | **BLOCKED** | QA 未提供第二组织测试账号 |

---

## 阻塞原因与下一步条件

- **阻塞原因**：当前独立 QA 环境秘密存储中仅配置了 1 个管理员测试账号（`mvp-admin@example.com`），缺少同组织普通成员账号与第二组织测试账号。
- **解除条件**：由 QA 管理流程提供普通成员账号与第二组织账号（写入既有秘密存储路径，不写入代码仓库），随后按各接口现有后端契约分别执行角色权限与跨租户读写隔离复测（不将单一接口的 403/404 规则硬套到所有接口）。
