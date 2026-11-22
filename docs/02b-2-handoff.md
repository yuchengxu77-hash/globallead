# 02B-3 交接

`SearchCandidate.website_url` 存规范化 URL，`normalized_host` 存 IDNA ASCII 主机。当前处理 HTTP(S)、主机大小写、尾点、默认端口、片段和空路径，拒绝凭证及非法格式。路径和查询参数保留。候选类型使用 unknown，来源为 fixture，registrable_domain 暂为空。结果按组织、任务与规范化主机去重，关联表保留每个查询的排名和命中 URL。

主机去重会折叠共享域名上的不同实体，也无法聚合同一企业的多个站点。下一阶段建议维护原始 URL、命中路径、重定向链、最终 URL、可注册域、PSL 版本，以及站点分类、置信度和身份判断依据。保留发现来源，避免用域名覆盖真实身份。固定 tldextract 版本与离线 PSL 快照，禁用运行时自动下载，按测试决定是否包括私有后缀。

复用 QuerySearchInput、QuerySearchProvider、normalize_url、StageWork 租约与查询关联。实际网站访问前补齐 DNS/重定向检查、SSRF 出站限制和采集授权。真实搜索、证据存储、展示及原始费用对账仍需审批。02B-3 可先使用当前的 fixture 候选离线测试。
