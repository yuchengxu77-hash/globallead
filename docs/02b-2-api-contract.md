# 02B-2 接口契约

## 查询规划

`RuleBasedQueryPlanner.plan(product_keyword, target_countries, target_customer_types, *, language="en", industry=None, synonyms=())` 返回最多 4 条 `QueryVariant`。每项包含 query_text、normalized_query、target_country、language、customer_type、generation_method、generation_version 和从 1 开始的 sequence。输入使用 Unicode NFKC、空格折叠和大小写归一化。保留原产品的规范化词，行业词汇取自独立版本化词库。同一版本及同一输入产生相同顺序。默认 REST 任务仍使用既有三个字段，语言为 en，行业由产品词推断。可选参数属于规划器接口。FutureAIQueryPlanner 是预留协议。

## Provider

`estimate_query(QuerySearchInput)` 必须同步、无网络 I/O，并给出四位小数 USD 上界。`search_query(QuerySearchInput)` 返回有序 SearchHit 和可选请求 ID。输入包含查询 UUID、关键词、目标国家、语言、客户类型、最大返回数和 5 秒超时预算。查询 UUID 是稳定逻辑调用键，阶段尝试号另存。适配器须设置实际传输超时。当前测试适配器无网络，Worker 检查耗时并限制整段执行，Compose prefork worker 有 40 秒硬时限。

状态为 pending、running、retry_wait、completed、failed、cancelled，另预留 reconcile。零结果为 completed。rate_limited 和明确可重试的 connection_failed 可携带 0–30 秒 Retry-After，在持久化阶段重试中遵守它，每查询最多三次尝试。timeout 和 invalid_response 结束该查询。成功与失败混合产生 partial，全部失败产生 failed。停机后的未知模拟调用可以释放零金额预留，保留尝试记录。未来真实调用的未知结果需原地保留预算并进入待对账，确认供应商幂等或账单后才允许重放。当前 Worker 只接受 fixture 供应商。

持久化白名单包括 URL、规范化 URL、主机、可空公司名、候选类型、fixture 来源、查询 UUID、排名和受控测试请求 ID。原始标题、摘要、响应及附加供应商元数据均无持久化通路。现阶段只接受 .invalid 测试域名，候选不能导入 Company。广告和摘要不进入企业证据。

## REST

```http
POST /api/v1/search-jobs
Content-Type: application/json
X-GlobalLead-Request: 1

{"request_id":"86e68aab-b4a4-4476-952f-571fee47cbb0","product_keyword":"Automotive Parts","target_countries":["Germany"],"target_customer_types":["Distributor"]}
```

通过现有 Cookie 会话获得 202 和任务 UUID。轮询 `GET /api/v1/search-jobs/{id}` 和 `GET /api/v1/search-jobs/{id}/queries`。查询接口按 sequence 排序，返回来源、状态、错误、结果数、费用、尝试次数和时间。跨组织返回 404，未登录返回 401。用 `POST /api/v1/search-jobs/{id}/cancel` 请求取消任务。

## Brave 接入边界

官方 Web Search 使用查询、两字母国家代码、搜索语言和单页计数。未来适配器需显式映射国家代码、按套餐预算计费、从服务端读取密钥，并对日志脱敏。官方条款对存储、数据库化、衍生使用及再分发设有限制。启用前须取得适用合同对 URL 和其他字段存储、摘要进模型、商业客户数据库、SaaS 用户展示、留存与分发范围的确认。live_search_enabled 固定为 false。[官方 Web Search](https://api-dashboard.search.brave.com/documentation/services/web-search) · [官方条款](https://api-dashboard.search.brave.com/documentation/resources/terms-of-service)
