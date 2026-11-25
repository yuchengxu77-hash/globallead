# GlobalLead AI 混合引擎 V3

## 来源和范围

德国汽车零部件候选使用 Wikidata 结构化记录，行业或实体类型须匹配汽车供应商，且国家为德国。按 Wikidata 实体 ID 和域名去重，最多显示 50 家。Wikidata 的官网和行业关系都是待审核的来源自述。未对企业官网发起网络请求。 [Wikidata 许可](https://www.wikidata.org/wiki/Wikidata:Licensing) · [行业条目](https://www.wikidata.org/wiki/Q3477381)

GLEIF 以德国注册地址国家及法定名称唯一精确匹配核验身份，显示 LEI、法定名称、注册地址及实体状态。无唯一匹配时显示待核验。其参考数据为 CC0。 [GLEIF API](https://www.gleif.org/en/lei-data/gleif-api) · [GLEIF 数据使用条款](https://www.gleif.org/en/meta/lei-data-terms-of-use)

## 体验流程

在「AI 客户搜索」点击「发现真实企业」。候选可查看 Wikidata 原始链接、结构化证据及资料完整度，按需核验 GLEIF。管理员可对证据运行 Flash 或 Pro 评分。正式录入使用现有人工审核、重复检查及 CRM 入库预览，草稿继续使用既有证据选取机制。

当前官网采集成功率无样本，真实官网未获准的企业仍可凭开放证据进入审核。DeepSeek Search 的企业检索未启用。没有发送真实邮件。P1 模板中心及 P2 知识库、智能路由与批量任务尚未交付。

## 独立 QA 实际验收

- 体验站发现任务返回 50 家真实候选。50 家均有名称、德国国家标记、候选官网和 Wikidata 来源，26 家有英文描述（52%）。QA 即时查询失败后，使用从 Wikidata 官方接口取得的带时间戳快照。页面明确标记快照，数据未使用模拟记录补齐。
- 对 ZF Friedrichshafen AG 完成一条走查。Wikidata 来源为 Q136119，GLEIF 即时返回德国法定名称、注册地址、ACTIVE 状态及 LEI 529900CAYOWB8YIG7X25。其它 49 家未做同样的人工核验，无法给出全量人工准确率。
- 现有证据接口返回该企业 4 项结构化证据。Flash 返回匹配评分 20/100。本次 QA 使用管理员审核操作，在确认前验证入库受阻，随后复用既有 CRM 入库流程保存一条企业。并用 1 条开放证据和演示产品信息生成英文草稿，未发送。
- 该企业的评分及草稿共计 254 输入 Token、56 输出 Token，应用按空闲及高峰配置单价估算 ¥0.000478–¥0.000956。两次调用的缓存命中均为 0。
- 定向回归 44 项通过，需额外配置 PostgreSQL 的本地用量账本测试跳过。前端生产构建及 TypeScript 检查通过。独立 QA 数据库健康检查通过，无新增迁移。

[真实候选](mvp-evidence/hybrid-v3-candidates.png) · [CRM 企业详情](mvp-evidence/hybrid-v3-crm.png) · [英文草稿](mvp-evidence/hybrid-v3-draft.png)

最终浏览器复验通过。入库预览显示 Wikidata CC0 许可及已关联企业链接。 [审核与来源截图](mvp-evidence/hybrid-v3-review.png)
