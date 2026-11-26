# V7.2 数据使用与验收契约

本轮复用独立清洗引擎与既有 CSV 导入接口，不运行或复制 ETL。未完成的 warehouse、staging 和旧身份规则报告不能作为正式导入分片。

## 导入前置条件

先核对完成的 manifest、分片哈希、最新质量报告、源文件与行号，以及来源权利人的使用和传输许可。许可至少提供 reference、source_locator、expires_at；发送给模型还须 ai_allowed=true。缺项时保留在本地隔离目录，不上传 QA。首批建议最多 25 家身份可靠企业及其少量有产品、日期、交易双方依据的贸易记录，人工复核后再扩大；这是业务导入步骤，不是重新清洗。

沿用 `/catalog/imports/preview`、`/catalog/imports`、批次审核。新增可选 `permission` 对象；包含 identity_status 的真实公司 CSV 及 leads 批次必须提供有效许可。旧批次的既有授权契约保留。新贸易许可对象会强制批次进入人工审核，处理时再次检查期限。

公司映射仍为 name/domain/country/industry/notes。清洗成果 display_name 映射 name；identity_status、registration_id、address、is_branch、source_record_id、quality_score 作为原始列保留。名称加独立注册号、企业域名或地址与国家才能归入 confirmed。清洗引擎的 confirmed 不覆盖平台的独立信号检查；candidate、lead 和分支限制继续保留。质量字段和审核记录不等于法人核验或采购事实。

`kind=leads` 使用 company_id（可空）、lead_id、name、source_record_id、identity_status 列。联系人 company_id 可空；产品仍须有效外部 company_id。各分片 source_namespace 必须一致。无身份线索和联系人在 `/catalog/quality-records` 分开查看，不计入企业数。合成数据仍使用 synthetic 来源，不出现在正式推荐或 CRM 中。

贸易沿用 `/trade/imports` 与现有字段契约。方向、HS 版本及适用条件不得从产品词猜测。缺少交易日期、双方身份或方向依据的行继续隔离，不能用汇总贸易统计补成企业采购记录。

## 数据库与企业名单

`/acquisition/tasks` 默认 mode=database，不要求搜索开关，不生成联网查询。mode=online 必须显式指定。数据库零命中不触发自动搜索。任务 metrics 给出有界数据库命中、身份可靠企业、高潜力、采购已核验、耗时和零增量调用成本；没有有效企业时单客成本为空。人工准确率和召回率由独立标注集计算，不由模型置信度填充。

`/catalog/match` 复用行业知识库及评分引擎，支持产品、下游应用、行业描述和关联产品分片、已人工关联的贸易产品检索；显式 ids 从企业名单出发评分。结果 evidence_layers 分为 purchase_facts、company_products、application_matches、inference。采购事实仍要求产品相关的已关联进口记录或已核验官网采购声明，竞争侧不得晋升为采购商。

`/catalog/companies/{id}/research-seed` 从既有企业创建 catalog_seed 调查候选，不调用搜索、不生成 CompanyEvidence、不确认官网身份。网站采集须另行取得 WebsitePermission 并沿既有授权路径执行；保留独立来源标记、原始定位与保留期限。采集后仍须人工确认候选及身份关联。

`/catalog/analyze-list` 每批最多 20 家，复用已有已审核关联证据、DeepSeek 凭据、缓存和人民币用量统计。未取得有效 AI 数据许可、缺少证据或跨租户名单都会阻止相应操作。该入口不自动搜索。开发信保留草稿审核，CRM 写入保留人工确认且要求身份可靠，不发送真实邮件。

## 独立验收

评测登记文件为 `docs/evaluation/v72-independent-manifest.json`，初始 records 为空，状态 blocked。真实采购正例、潜在客户、竞争对手、无关企业分别由独立人工标注并提供来源；采购正例必须提供 purchase_evidence_locator。不得把开发、修复或历史调参企业改名后放入独立集。

`app.acquisition_evaluation.evaluate` 拒绝重复实体及 development_keys 中的实体，缺标签、缺正例或类别覆盖不足时返回阻塞；空分母返回 null。对四款产品分别计算。合成测试仅验证代码契约，不构成商业验收或人工准确率证据。V7.1 联网结果只作为历史基线，不冒充同数据、同标签的 A/B 测试。
