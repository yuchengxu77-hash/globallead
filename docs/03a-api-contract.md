# 03A 接口契约

所有路径以 `/api/v1` 开头，读取要求会话。写操作同时要求 `X-GlobalLead-Request: 1`。更新和状态操作通过当前 `version` 防止覆盖并发修改。

| 路径 | 操作 |
|---|---|
| GET、POST `/contacts` | 组织联系人分页和手动创建。筛选支持 company_id、q、job_title、verification、archived |
| GET、PATCH `/contacts/{id}` | 联系人详情、当前渠道资格、最近偏好历史及编辑 |
| POST `/contacts/{id}/{action}` | preference、verification、archive、anonymize，要求管理员 |
| GET、POST `/email-templates` | 分页及创建英文模板 |
| GET、PATCH `/email-templates/{id}` | 读取模板及分页版本历史、保存修订 |
| POST `/email-templates/{id}/{action}` | copy、archive |
| GET `/companies/{id}/outreach-evidence` | 查找允许用于草稿的证据，结果最多 50 条 |
| POST `/outreach-drafts/generate` | 规则生成，可用 `preview=true` 仅预览 |
| GET `/outreach-drafts`、`/outreach-drafts/{id}` | 分页列表或含资格、证据有效性和历史版本的详情 |
| PATCH `/outreach-drafts/{id}` | 编辑主题和纯文本正文 |
| POST `/outreach-drafts/{id}/{action}` | submit-review、approve、return、archive，后三者要求管理员 |
| GET、POST `/follow-up-tasks` | 列表和创建，支持企业、联系人、负责人、状态、逾期及排序 |
| GET、PATCH `/follow-up-tasks/{id}` | 详情和编辑 |
| POST `/follow-up-tasks/{id}/{action}` | complete、cancel |
| GET `/sales-assignees` | 分页读取组织内负责人选项 |
| GET、POST `/companies/{id}/activities` | 分页活动时间线及人工记录 |

列表响应包含 `items`、`total`、`page` 和 `page_size`。401 表示未登录，403 表示写保护或角色不足，404 表示组织内对象不存在，409 表示版本、状态或引用变化，422 表示输入不合法。

草稿状态为 draft、needs_review、approved、revision_requested 和 archived。已审核草稿修改后再次待审核。跟进状态为 todo、in_progress、completed、cancelled，overdue 是动态视图。通讯偏好为 unknown、allowed、blocked 或 opted_out，邮箱核验单独记录，人工活动以 `source_type=manual` 标记。

联系人创建需要 `company_id`、`source_type`、`source_reference` 和 `collection_purpose`。联系许可依据可在后续编辑补充。记录已核验的邮箱必须提交人工核验记录。偏好接口接收 `channel`、`status`、`basis`、`reason` 和当前版本。

草稿生成需要 `company_id`、`template_id`、`product_name`、`sender_name` 和 `sender_company`。可选择 `contact_id`、`product_description`、`product_category`、`target_market`、`tone` 及最多八条 `selected_evidence_ids`。`language` 当前固定为 en。响应包含主题、纯文本正文、规则生成标记、模板版本、证据引用和待补信息。任务创建至少需要 `company_id` 与 `title`。到期时间与人工活动时间须带时区。
