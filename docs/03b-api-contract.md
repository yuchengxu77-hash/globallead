# 03B API 契约

路径均位于 `/api/v1`。读取使用组织会话。写操作需要统一安全标头及组织管理员。

| 接口 | 行为 |
|---|---|
| GET `/email-accounts`、`/email-accounts/{id}` | 读取测试账户、连接状态及模拟同步时间 |
| POST `/email-accounts/mock`、`/email-accounts/{id}/disconnect` | 创建限于 mock.invalid 的账户或停止计划 |
| POST `/email-send-jobs/preview` | 返回资格布尔值、阻止原因及计划时间 |
| POST `/email-send-jobs` | 使用 operation_id、account_id、draft_id、draft_version 和可选 UTC 计划时间创建计划 |
| GET `/email-send-jobs`、`/email-send-jobs/{id}`、`/email-send-jobs/{id}/events` | 列表、详情及时间排序事件 |
| POST `/email-send-jobs/{id}/cancel` | 取消未提交计划 |
| POST `/email-send-jobs/{id}/acknowledge-unknown` | 追加人工复核记录，保留未知结果 |
| POST `/email-send-jobs/{id}/mock-events` | 显式开启的隔离测试接口。需要任务对应 mock 消息 ID，可交事件键及事件时间 |
| GET `/companies/{id}/email-conversations` | 企业相关模拟邮件记录 |
| GET、PUT `/followup-automation-rules` | 组织规则，间隔 1–90 天 |
| GET `/email-activity-summary` | 计划、模拟事件和当前关联任务统计 |
| GET `/contacts/{id}/privacy-review` | 管理员查看历史自由文本复核范围 |

任务状态包括 scheduled、queued、submitting、provider_accepted、submission_failed、outcome_unknown、cancelled、blocked。验证及限流作为事件记录。独立投递状态包括 not_confirmed、delivered、bounced，回复状态包括 no_reply、replied。分页由 page、page_size 控制。

重放同一操作 ID 返回原任务。一版审核唯一。跨组织返回 404，权限或写保护失败返回 403，状态、幂等冲突及资格变更返回 409，输入非法返回 422。接口不接收可覆盖审核结果的主题或正文。

Provider 协议包含可信服务端构建的 Submission 和带结果、消息标识、错误及等待时间的 Receipt。真实 Gmail 和 Graph 适配器仅可在进程内构造请求，对提交返回禁用结果。
