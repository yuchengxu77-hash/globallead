# GlobalLead AI 混合引擎 V2 交接

## 搜索试点准入

独立阿里云 QA 使用已保存的密钥向 DeepSeek Search API 发起一次限定在 `api-docs.deepseek.com` 的验证。调用成功，返回 1 条结果，来源属于 DeepSeek 官方文档。当前账户的 Search API 调用已实证。该探测不检索企业，不保存结果摘要，也未启用体验站的企业搜索开关。

德国企业试点仍缺少获准来源及许可范围。需要确认目录检索和资料复用权限，以及企业域名、可访问路径、用途、留存和允许纳入 CRM 的字段。现有 Gateway 授权采集只接受已批准的测试用 HTML，真实企业目标尚未通过对应的出站验收。真实企业画像、个性化草稿及审核入库未验收。 [DeepSeek 搜索指南](https://api-docs.deepseek.com/guides/search/) · [开放平台条款](https://cdn.deepseek.com/policies/en-US/deepseek-open-platform-terms-of-service.html)

## Pro 与 Windows

- 结构化思考请求使用低思考强度，并为推理按预期 JSON 长度分配额外输出空间，业务请求每次仅发送一次。用量先记录，再验证业务输出。扩大空间后的第一次浏览器复测返回上游连接错误，后续调整延长思考请求的等待时间。
- 在替换密钥前先关闭临时文件，Windows 现可完成替换。POSIX 文件权限断言仍保留。依赖 Unix 域套接字的 Gateway 集成测试在 Windows 明确跳过。
- Windows 配合一次性本地 PostgreSQL，定向回归 43 项通过、1 项跳过。跳过项为 Unix 域套接字模块。既有账户、数据库、CRM 和密钥继续使用。原公网自动采集与真实邮件保持关闭。

## 模板评估

用三个已知字段的合成产品片段，各运行 50 遍。在这组以产品字段为目标的样本中，通用模板提取 0/3，平均 5.78 ms/页。汽车零部件模板提取 3/3，返回字段全部匹配，平均 4.19 ms/页。该计时是本地小样本，不能用于推断生产性能。三个不同结构同时匹配说明了静态规则的覆盖范围。网站改版后的自适应准确率尚未测量。

Crawl4AI 的声明式 Schema 可作为模板配置设计参考。Extruct 可扩大到 Microdata、RDFa 等元数据格式，目前样本的组织 JSON-LD 与产品字段已由现有提取器处理，暂未增加依赖。模板中心、自适应存储和 AI 规则生成，及知识库复用和批量调度未交付。 [Crawl4AI](https://github.com/unclecode/crawl4ai) · [Extruct](https://github.com/scrapinghub/extruct)

## 独立 QA 最终实测

API 和 Web 已更新，数据库健康检查通过，无数据库迁移。最终通过浏览器对一条合成汽车零部件候选执行 Pro 思考模式评分，HTTP 200，返回完整 JSON，评分 25/100。本次输入 320 Token，输出 1,716 Token，其中思考 1,695 Token。缓存命中 0，按已配置模型单价估算 ¥0.024606–¥0.049212。

管理员看板核实应用已累计 6 次模型调用。前述官方文档搜索是独立账号权限探测，因此未计入应用内搜索记录。

[Pro 思考模式实测](mvp-evidence/hybrid-v2-pro.png) · [用量看板实测](mvp-evidence/hybrid-v2-usage.png)
