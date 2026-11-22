# 02B-6 API 契约

路径以 `/api/v1/search-jobs` 开头。现有任务、候选、证据和分析接口继续可用。任务历史新增每条任务的 `query_count` 和 `candidate_count`。

## 工作台

`GET /{job_id}/workbench` 返回 `items`、`total`、`page`、`page_size`、`stages` 和 `summary`。统计中的任务状态数量按组织计算，其余数字按当前任务计算。证据及分析计数以读取时的有效性为准。

| 参数 | 支持范围 |
|---|---|
| `website_type` | 现有八种网站类型 |
| `review` | pending、confirmed、rejected、needs_review |
| `analysis` | not_analyzed、completed、failed、needs_review、invalidated、insufficient_evidence |
| `has_evidence`、`duplicate` | 布尔值，可省略 |
| `product_match` | high、medium、low、unknown |
| `customer_type` | 02B-5 企业类型枚举 |
| `min_score`、`min_identity` | 0 到 100，分别对应客户匹配及官网识别 |
| `sort` | score、identity、discovered、reviewed |
| `page`、`page_size` | 页码从 1 开始，每页最多 50 条 |

排序降序，空值在末尾，候选 UUID 用于稳定处理同值。各筛选条件取交集。只有关联与输入都有效的已完成报告有当前匹配分。详情继续由候选详情、`website-evidence` 和 `analysis` 提供。网站审核可附加 `potential_duplicate`，近期历史由候选详情返回。

## 入库

在 `/{job_id}/candidates/{candidate_id}` 下使用 `GET /import-preview` 和 `POST /import`。预览返回字段映射、证据、候选来源、阻止原因、重复企业、预览哈希及历史操作。观察证据以自身状态标注，分析推断单独由分析接口提供。

写请求要求组织管理员、会话和 `X-GlobalLead-Request`。请求必须包含 UUID `operation_id`、`confirmation: true`、`preview_hash`，可附加 `link_company_id`。同操作者的完全相同请求可重放。授权、证据或重复候选变化后需重新预览。

| 响应 | 含义 |
|---|---|
| 401、403、404 | 会话缺失、权限或请求头校验失败、资源不可访问 |
| 422 | 请求体、分页、筛选或排序值非法 |
| 409 `import_blocked` | Fixture、授权或有效证据不足、官网审核不符或已有企业关联 |
| 409 `preview_changed`、`duplicate_decision_required` | 需重新预览或明确选择已有企业 |
| 409 `operation_conflict`、`already_imported`、`import_conflict` | 操作 ID 冲突、候选已有审计或数据库并发冲突 |
