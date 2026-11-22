# 数据库设计

PostgreSQL 由 Alembic 管理。初始版本 `0001` 创建四张表。主键为 UUID，时间使用 `timestamptz`，初始时间由数据库生成，SQLAlchemy 写入时更新 `updated_at`。

| 实体 | 主要字段与约束 |
| --- | --- |
| Organization | name |
| User | organization_id 外键、全局唯一的规范化 email、password_hash、role |
| LoginSession | user_id 外键、唯一 token_hash、expires_at；索引支持过期清理 |
| Company | organization_id 外键、name、domain、country、industry、notes；组织加域名唯一约束 |

第一阶段每个用户归属一个组织。已登录用户的组织由其数据库记录确定。企业主键虽全局唯一，所有企业读取、统计和写入仍使用组织条件。在添加跨实体外键时，应使用 `(organization_id, id)` 组合外键约束归属。

企业域名接受域名或 HTTP(S) 网站地址，提取主机，按 IDNA 转换，转小写、去除尾点及常见 `www.` 前缀。同一组织的同一规范化域名只能保存一次，由数据库约束处理并发请求。未填写域名保存为 NULL，允许同组织多条无域名记录。人工维护的资料属于未验证档案。

## 后续实体

以下业务表拟统一包含 UUID、organization_id、created_at 和 updated_at。

| 实体 | 主要字段 | 数据语义 |
| --- | --- | --- |
| CompanyEvidence | company_id、field、observed_value、source_url、observed_at、verification_status、verified_at、verified_by | 企业事实来源与核验过程。核验状态和证据关联支持溯源 |
| Contact | company_id、name、business_email、title、source、verification_status | 组织内的业务联系人及验证状态 |
| SearchJob | requested_by、criteria、status、attempts、error_summary、finished_at | 搜索条件和异步任务生命周期 |
| LeadAssessment | company_id、search_job_id、score、rationale、model_version、evidence_ids | AI 推测及评分。企业核验信息保留原始证据 |
| EmailDraft | company_id、contact_id、subject、body、approval_status、approved_by、approved_at | 待审核开发信及审批轨迹 |
| EmailEvent | draft_id、event_type、provider_event_id、occurred_at | 邮件状态事件。服务商事件 ID 用于幂等 |
| SuppressionEntry | normalized_email、scope、reason、source、suppressed_at | 退订和禁止联系校验依据 |
| AuditLog | actor_user_id、action、entity_type、entity_id、event_time、summary | 追加式审计记录，避免写入凭证和完整敏感内容 |

后续多组织账号可引入带角色的组织成员关联，并为数据库级行隔离评估 PostgreSQL RLS。演示数据保存在前端源码中。
