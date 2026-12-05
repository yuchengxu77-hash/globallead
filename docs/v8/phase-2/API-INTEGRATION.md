# Phase 2 — API 接入清单

2026-12-05。以指定 V8 worktree 后端源码为契约基线；运行服务版本尚未通过登录后的字段回归。所有浏览器业务请求使用同源 /api/v1，服务端固定目标地址；未改变后端。

| 能力 | 请求与参数 | 响应与认证 | V8 状态 |
| --- | --- | --- | --- |
| 当前账户 | GET /auth/me | id/email/organization/role；Cookie 必需 | 已接入；真实未登录401 |
| 现有账户登录/退出 | POST /auth/login {email,password}；POST /auth/logout | HttpOnly Cookie / Set-Cookie；x-globallead-request:1 | 对话框已接入，夹具验证；真实账户未登录 |
| 概览 | GET /catalog/overview | company_count/valid_enterprises/pending_review_rows；租户范围 | 已接入；真实401 |
| 企业目录 | GET /catalog/companies?q&country&industry&domain&favorites&identity_status&page | items/total/page/page_size；固定25条，名称+ID顺序 | 已接入；真实401；不假设可逆排序 |
| 产品匹配 | POST /catalog/match {product,ids,country,language,include_applications:false} | 本页具体ID最多25；summary/evidence_layers/company_products/trade_history | 显式免费规则核对；夹具验证；非付费AI |
| 单企业详情 | GET /catalog/companies/{id} | identity_records/sources/related_records/reviewed_research | 详情对话框与证据展开；真实探测使用无业务含义测试UUID，401 |
| 收藏 | PUT /catalog/companies/{id}/favorite?saved=true或false | favorite；用户+租户范围；WRITE header | 单企业接入；无前端循环批量 |
| 官网证据 | GET /search-jobs/{job}/candidates/{candidate}/website-evidence | status/pages/source_url/source_type/fetched_at/retain_until/evidence/source_locator/verification_status | 仅当详情有 reviewed_research 时按需读取；后端过滤保留与拒绝状态；无链接不伪造依据 |
| AI分析 | POST /catalog/analyze-list {ids,model:auto} | 最多20家；管理员与凭据owner检查；items/status/reason/analysis/usage/estimated_cny/cached | 主动确认后才调用；真实付费调用未执行；estimated_cny不称实际扣费 |
| 已有分析 | GET /search-jobs/{job}/candidates/{candidate}/analysis | status/history/created_at/analysis/evidence等；按证据有效性过滤 | 超时或未知状态先读既有分析，禁止自动重提；无法找到关联时说明限制 |
| 跟进任务 | GET /follow-up-tasks?status=todo&page_size=3 | total/items/title/due_at/company_id；当前租户 | Overview只读接入；真实401 |
| 月度用量 | GET /usage/current | period_start/end/timezone/metrics.ai_analyses.used/reserved | Overview只读接入；人民币实际扣费和缓存汇总没有可靠字段 |
| 贸易记录 | GET /trade/records | 每页50条、has_more；汇总/企业级分层约束 | 只核对源码及未登录门禁；未重建海关页面 |
| 关系与趋势 | GET /trade/relationships、/trade/trends | 有界关系/趋势，需实际权限与过滤 | 只核对源码及未登录门禁；未实现其余页面 |

## 请求安全检查

代理保持 Cookie、x-globallead-request、Set-Cookie、no-store、redirect:manual。API_GATEWAY_PASSWORD_FILE 仅服务端读取；提供秘密文件时必须固定 HTTPS origin 与 API_GATEWAY_ORIGIN 一致。没有 NEXT_PUBLIC_ 密钥，没有浏览器端供应商凭据。没有关闭 TLS 校验。

catalog/analyze-list 的代理等待预算为100秒；浏览器105秒。取消浏览器等待不等于后端取消。异常后分析按钮变为只读查询，不自动提交新的计费任务。没有可靠预估接口，因此调用前明确无法估计；实际费用字段缺失时显示未提供。

## 待接入与边界

没有发现目录批量收藏、批量CRM、批量导出接口；全部明确待接入，不以前端循环冒充。现有单企业CRM写入保留后端审核门禁，本阶段未调用或扩展。全组织最近业务活动聚合没有接口，现有 /companies/{id}/activities 为单企业CRM范围，不冒充全组织活动。

新贸易证据队列、产品类目与企业类型在目录列表没有可靠直接字段；显示未知。免费匹配只用后端返回主营产品与企业级关联记录数量，不用AI补事实。HS仅作为文本候选；没有编码归类能力承诺。

## 真实接口运行结果

初始默认127.0.0.1:8000无后端，六项502，保留 real-api-local-unconfigured.json。随后通过 Node --env-file 直接引用现有服务端环境（不复制秘密）连接固定网关；11项均由后端返回401“请先登录”。证明网关可达和未登录门禁有效，**不证明登录后契约、租户隔离与写入操作已联通**。完整时间见 real-api-results.json。
