# GlobalLead AI

- 从 [V4 交接](docs/Hybrid-Engine-V4-handoff.md) 和当前 Git 分支接管。集成前核对模块源码、版本、测试及配置。独立模块来源为 `G:\globallead`。
- 保留租户隔离、权限校验、真实账户和 CRM 记录。演示数据必须带独立来源标记。搜索来源和官网候选需要证据与人工审核后才能进入正式 CRM。
- 网页请求沿既有 Fetch Worker、Gateway 和 Authority 路径走授权流程。模板解析器接收已获准使用的 HTML。保留 CompanyEvidence 来源、定位和保留状态。
- 海关编码作为候选，保留适用条件及来源。汇总贸易统计与企业级记录分别呈现。
- DeepSeek 复用已有凭据配置。保留人民币用量和缓存统计。私密配置留在既有秘密存储内。
- 部署只使用独立 QA 项目 `globallead-mvp`。部署前备份数据库与配置，保留旧业务服务器，隔离真实发信与支付。
