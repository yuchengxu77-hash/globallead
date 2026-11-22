# 03C API 契约

接口前缀为 `/api/v1`。登录后的组织取自会话。写操作使用安全标头 `X-GlobalLead-Request: 1`。邀请接受使用一次性令牌及预期受邀邮箱。

| 接口 | 行为 |
|---|---|
| GET `/plans`、`/plans/{id}` | 最新目录或指定版本 |
| GET/PATCH `/organizations/current` | 组织及订阅状态、管理员更新名称 |
| GET `/organizations/current/entitlements` | 权益和当期额度 |
| GET `/organizations/current/members` | 管理员读取成员 |
| PATCH `/organizations/current/members/{id}` | 修改角色或启用状态 |
| GET/POST `/organization-invitations` | 分页读取和创建邀请 |
| POST `/organization-invitations/{id}/revoke` | 撤销邀请 |
| POST `/organization-invitations/accept` | 按邮箱与令牌创建组织成员 |
| GET `/subscriptions/current`、`/subscriptions/current/history` | 当前订阅及管理员审计 |
| POST `/subscriptions/mock` | 模拟试用、激活、换档或取消续订 |
| GET `/usage/current`、`/usage/history` | 当前余量及最近完整月份的流量 |
| GET `/platform-admin/overview`、`/organizations`、`/organizations/{id}`、`/audit-logs` | 平台运营元数据，后面三项同属 `/platform-admin` |
| POST `/platform-admin/plans` | 发布独立套餐版本 |
| POST `/platform-admin/organizations/{id}/subscription`、`/quota-adjustments` | 模拟状态变更、当期额度调整，后者同属组织完整路径 |

当前订阅状态包括 trialing、active、past_due、grace_period、suspended 和 expired。取消续订将 renew 设为 false。组织管理员可以自行执行模拟试用、激活、换档和取消续订。暂停、恢复、到期、宽限、模拟支付失败和退款由平台人员处理。

订阅操作和额度调整携带 `operation_id`。同一操作者以相同参数重放时返回原结果，参数冲突或旧版本返回 409。套餐配额耗尽返回 429，订阅只读或权益缺失返回 403，越权资源或无效邀请返回 404。
