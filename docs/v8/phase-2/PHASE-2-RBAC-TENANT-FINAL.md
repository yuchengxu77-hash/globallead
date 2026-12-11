# GlobalLead AI V8 — RBAC 与多租户隔离最终复验报告

- **任务编号**：`GL-V8-P2-UNBLOCK-002` · **TASK-03**
- **日期**：`2026-12-06`
- **环境**：独立 QA `globallead-mvp`（`https://47.114.117.145`），经 V8 同源代理 `http://127.0.0.1:3008/api/v1`
- **原始日志**：`docs/v8/phase-2/phase-2-unblock-002-results.json`

---

## 一、同组织普通成员 RBAC 阻塞已解除（PASS）

通过后端既有管理员邀请流程 `POST /api/v1/organization-invitations`（`201`）与 `POST /api/v1/organization-invitations/accept`（`200`）创建同组织普通成员账号（`qa-v8-rbac-20261206-5ff8@example.com`，`role: "member"`，密码仅驻留内存，未写入仓库或日志），并完成真实登录态全量接口权限验证：

| 接口与场景 | 管理员 (`admin`) | 普通成员 (`member`) | 未登录 | 契约结论 |
|---|---|---|---|---|
| `GET /auth/me` | `200` (`admin`) | `200` (`member`) | `401` | **PASS** |
| `GET /catalog/overview` | `200` | `200` | `401` | **PASS**（同组织只读） |
| `GET /catalog/companies?page=1` | `200` | `200` | `401` | **PASS**（同组织只读） |
| `GET /catalog/companies/{id}` | `200` | `200` | `401` | **PASS**（同组织只读） |
| `POST /catalog/companies/{id}/crm` | `409`（已入库） | **`403`**（`Administrator required`） | `401` | **PASS**（成员写入被阻止） |
| `POST /catalog/analyze-list` | 跳过（零计费） | **`403`**（`Administrator required`） | `401` | **PASS**（成员付费分析被阻止，0 调用） |
| `GET /search-jobs/.../website-evidence` | `200` | `200` | `401` | **PASS**（同组织证据只读） |
| `POST /search-jobs/.../website-evidence/{id}` | — | **`403`**（`仅组织管理员可审核字段`） | `401` | **PASS**（成员证据审核写入被阻止） |
| `GET /catalog/local/knowledge/offline/stats` | `200` | **`404`** | `401` | **PASS**（符合后端非管理员/隔离契约） |
| `POST /catalog/local/knowledge/offline/search` | `200` | **`404`** | `401` | **PASS**（符合后端非管理员/隔离契约） |
| `POST /auth/logout` → `GET /auth/me` | `204` → `401` | `204` → `401` | — | **PASS**（会话退出立即失效） |

---

## 二、第二组织跨租户隔离（BLOCKED）

- **状态**：**BLOCKED**
- **原因**：后端按多租户安全设计不开放公开注册接口（`auth.py` 仅提供 `/login`、`/me`、`/logout`），创建第二组织必须由 QA 服务器管理员在后端容器内执行 `python -m app.bootstrap`。
- **QA 管理员准备命令**：
  ```bash
  docker compose exec api python -m app.bootstrap --organization "QA Second Org" --email qa-org2-admin@example.com
  ```
  提供第二组织测试账号凭据（写入既有秘密存储，不提交 Git）后即可完成跨组织隔离复测。
