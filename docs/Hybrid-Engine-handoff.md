# GlobalLead AI 混合式获客引擎交付

## 可体验范围

- 管理员在「AI 客户搜索」填写汽车零部件与德国，运行模拟搜索。候选的「网页资料与证据」展示来源、提取时间、内容哈希及模板版本。真实模型可以从「模拟分析报告」对合成证据试算匹配评分。
- 采用 Scrapling 0.5.1 基础解析包与 Trafilatura 2.3.1。新增通用官网与汽车零部件两个模板。模板使用 CSS 和 XPath，受控 JSON-LD 用于读取组织名称、说明和国家自述。模板提取结果标为「已观察」。原有证据权限、用途、留存及授权撤销检查继续适用。
- 授权测试分支先由现有 Fetch Worker 走 Gateway 和 Authority，dispatcher 验证签名、任务和授权后才把收到的 HTML 交给解析器。模拟搜索另用内置合成页面。Scrapling 不负责网络访问，生产公网采集在体验环境关闭。
- 现有 CRM 保留。合成候选禁止导入正式企业库。已在合成演示企业下保存两封真实模型生成的英语草稿。真实候选的审核、入库与跟进仍待实测。未发送邮件。

## 真实模型与搜索准入

Flash 和 Pro 分别成功返回合成企业评分 21/100 和 11/100，并各生成一封英文草稿。首次四次入账共 908 输入 Token、146 输出 Token，缓存命中率 0%，缓存节省 ¥0。按配置的空闲及高峰单价折算为 ¥0.003726–¥0.007452。该样本没有证明 98% 命中率。测试用系统指令保持固定，不填充无业务价值的 Token。

DeepSeek 独立搜索使用与现有模型相同的 Bearer 鉴权，公开价格为每千次非空成功请求 0.75 美元。当前账户的独立搜索权限、拟使用来源的商业处理权限仍未核实。德国真实企业检索和 CRM 入库保持关闭。现有搜索入口支持候选来源链接与域名分组。搜索摘要不能作为完整画像或已验证事实。 [DeepSeek 搜索文档](https://api-docs.deepseek.com/guides/search/) · [开放平台条款](https://cdn.deepseek.com/policies/en-US/deepseek-open-platform-terms-of-service.html)

## 实际证据

- 本地 Python 3.12 解析测试 37 项通过。覆盖德语、西语、中文的不同目录结构，组织 JSON-LD，结构变化后缺失值，以及产品名不会被录为企业名。前端生产构建和 TypeScript 检查通过。
- [Flash 评分](mvp-evidence/live-deepseek-flash.png) · [Pro 评分](mvp-evidence/live-deepseek-v4-pro.png) · [Flash 草稿](mvp-evidence/live-draft-flash.png) · [Pro 草稿](mvp-evidence/live-draft-pro.png)
- Scrapling 的 BSD-3-Clause 授权声明保留于 [许可证](../licenses/Scrapling-BSD-3-Clause.txt)。基础包的直接依赖为 lxml、cssselect、orjson、tld、w3lib 和 typing-extensions。使用包内保留的第三方许可元数据，无 Fetcher 或浏览器扩展。 [Scrapling 0.5.1](https://pypi.org/project/scrapling/0.5.1/)

## 后续未验收

真实获客试点须确认搜索账号能力、来源资料的用途许可及目标范围，并完成对应出站验收。模板管理页面、自定义 JSON/YAML 编辑、隔离的自适应定位及改版复验尚未交付。知识库跨任务复用和增量更新、自动模型路由、批量异步进度与取消、动态渲染及 PDF 解析未交付。

## 独立 QA 部署

已更新独立阿里云体验站的 Web、API、Worker 和 dispatcher。健康接口返回应用和数据库正常。Web 与 API 无宿主发布端口。既有数据库、账号、CRM 和密钥继续使用，数据库没有新增迁移。Linux Worker 的离线依赖检查和无网络容器解析验证通过。

[体验站模板证据截图](mvp-evidence/hybrid-template.png)

合并后的本地定向回归为 42 通过、1 失败。失败项是 Windows 下旧密钥文件写入测试。另一次在 Windows 上尝试收集授权采集专项时，测试依赖的 UnixStreamServer 不可用。现有真实 Gateway 网络验收未在此轮重复运行。

## 最终浏览器复验

- 最终镜像保留既有的模型评分和草稿界面。合成搜索生成的证据页实际显示 `automotive-parts@1` 与 Scrapling 版本。 [模板及证据截图](mvp-evidence/hybrid-template.png)
- Pro 开启思考的复测已收到供应商响应，因未生成完整 JSON，接口返回 `503 incomplete_response`。该次上游用量已独立入账，包含 1,208 思考 Token。关闭思考的 Pro 评分和英文草稿已通过。
- 管理员用量看板实际显示 5 次已入账模型调用、1,307 输入 Token、1,354 输出 Token，缓存命中率 0%，搜索 0 次。按配置空闲及高峰单价估算，今日及本月均为 ¥0.0218295–¥0.043659。Flash 2 次，估算 ¥0.000765–¥0.001530。Pro 3 次，估算 ¥0.0210645–¥0.042129。该统计来自应用已记录的供应商用量，仍需与供应商完整账单核对。 [用量看板截图](mvp-evidence/live-usage.png)
