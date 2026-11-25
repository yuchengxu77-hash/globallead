# 02B-4S-2 API 契约

所有路径位于 `/api/v1`。组织管理员使用既有 Cookie 会话，写请求要求 `X-GlobalLead-Request: 1`。不同组织的授权和任务返回 404。普通成员返回 403。

| 方法及路径 | 请求及结果 |
| --- | --- |
| POST /fetch-authorizations | 候选 ID、用途、依据、字段列表、到期及保留期限、请求和字节预算。返回 pending |
| GET /fetch-authorizations/{id} | 查看授权状态和审批范围 |
| POST /fetch-authorizations/{id}/review | action 支持 approve、reject、revoke。需要 reason |
| POST /fetch-jobs | authorization_id 与 operation_id。返回排队任务及可轮询 ID |
| GET /fetch-jobs/{id} | 查看状态、交接时间、快照与错误码 |
| POST /fetch-jobs/{id}/cancel | 未交接任务取消，已交接但无确定结果转 outcome_unknown |

任务状态包括 queued、leased、running、completed、blocked、failed、cancelled、outcome_unknown。重复操作 ID 且输入相同返回同一任务，输入变化返回 409。预算不足返回 429。原部署未开启批准测试功能时返回 503。普通客户端不能指定采集 URL 或来源类型。

签名按任务与结果用途使用独立 HMAC 密钥，包含组织、候选、授权和任务 ID。结果同步校验正文散列、大小、期限、最终 URL、任务租约与授权。完成状态只接受批准测试类型。操作写入既有组织审计。网页资料和评估使用原有 REST 路径，批准测试快照返回 `source_type=approved_test_html`。
