# 02B-4 实施说明

## 离线提取和证据

`html_extraction.py` 使用 Trafilatura 2.3.1 处理已有 HTML，使用所依赖的 lxml 解析可见结构并禁止解析器联网。首页同源链接发现限制为首页、企业介绍、产品服务和联系页。去除脚本、导航、侧栏、页脚、表单与嵌入资源。质量检查覆盖空正文、短正文、重复、未知语言、解析失败和静态内容不足。[Trafilatura 2.3.1](https://pypi.org/project/trafilatura/2.3.1/) · [上游安全公告页](https://github.com/adbar/trafilatura/security/advisories)

`fixture_html.py` 提供随代码版本发布的四页虚构站点。`fixture_extraction.py` 在 `website_extraction` 阶段对符合离线资格的候选执行。每个候选的决策、快照和证据整批事务提交，写入前重新验证租约、取消和审核。数据库提交失败由现有过期租约和 Outbox 重投机制恢复。已提交候选跳过重复处理；单页异常保存状态并继续其他页面。

支持展示名称、标题、语言、业务描述、制造/批发/分销自述、所在地自述、产品及服务类别。语种来自页面 `lang` 属性，缺失显示未知。文本字段用可见标题、产品列表/表格或提取后段落的空白归一化原文。证据定位明确标记文本来源类型，哈希对应原始字节，提取器版本独立记录。未生成联系人记录、采购意向或企业身份核实结果。

Trafilatura 发行许可为 Apache-2.0，PyPI 声明支持 Python 3.12。本轮核查时上游安全公告页没有已发布公告；传递依赖安全审计仍需在真实访问前完成。[项目元数据](https://pypi.org/project/trafilatura/2.3.1/) · [上游公告](https://github.com/adbar/trafilatura/security/advisories)

## 数据库与 API

0005 扩展现有 FetchSnapshot、LeadAssessment 和 SearchCandidate。FetchSnapshot 记录来源、SHA-256、页面详情、许可依据与期限。新非空 ingest_key 由 URL、内容 SHA-256 和版本组成，组织及候选范围内唯一。CompanyEvidence 沿用现有外键和精确引用字段，`excerpt` 同时作为观察值，状态为 observed。每页证据与该快照在同一事务保存。字段缺失以缺少证据表示，页面缺失在状态摘要中可见。既有 0001 至 0004 原样保留。

`GET /api/v1/search-jobs/{job}/candidates/{candidate}/website-evidence` 提供授权范围内的页面和观察证据。已拒绝候选立即隐藏内容。查询使用组织、任务和候选作用域，以数据库时间过滤到期。Dispatcher 定期分批清除到期的本阶段 Fixture 快照与关联证据，引用它们的推断在同一事务标记 invalidated_at。原始 HTML 只在 Worker 内存中处理，发布的虚构样本仍保存在源码中。缺少保留权的未来来源不应写入该流程。

前端在候选行内按需读取网页资料和证据，显示页面状态、语言、版本、来源和已观察文本。React 使用普通文本渲染。已有模拟候选、组织审核和搜索系统继续使用原流程。

## 授权和启用边界

`SiteAccessPolicy` 区分身份审核与授权。Fixture 只从唯一的保留测试站点读取已打包 HTML。真实模式的授权输入预留批准人、依据、批准/到期时间、作用域和停用标志。当前没有真实授权写入入口。默认可执行离线提取，`WEBSITE_EXTRACTION_ENABLED=false` 可停用。`FIXTURE_EVIDENCE_RETAIN_DAYS` 可配置为 1–90 天。真实访问、原始 HTML 持久化与浏览器渲染保持关闭，仅获批域名规则用于安全测试。

部署前暂停旧 Worker，执行增量迁移再重启。回滚优先恢复备份或保留新增列并回退应用，直接降级会丢失本轮新增列中的资料和失效标志。[安全报告](02b-4-security-report.md) · [测试报告](02b-4-test-report.md)
