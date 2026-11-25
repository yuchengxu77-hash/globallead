# GlobalLead AI 混合引擎 V4 接管

## 代码基线

`codex/globallead-v4` 从历史提交 `cf64fe1` 延续。提交 `195d96b` 保存已有 V3 工作树源码。此前 V3 实站的来源、功能与验收记录见 [V3 交接](Hybrid-Engine-V3-handoff.md)。

独立模块位于 `G:\globallead`。已集成 `scrapling-templates`、`knowledge-base` 和 `scoring-engine` 的运行时源码。模板独立分支 `feat/scrapling-template-library` 指向 `9ae125d`。独立 `globallead-ai` 仅用于比较。商业前端原型及截图已找到，本次在现有工作区实现模板中心、行业知识查询与评分展示。海关功能仍归 V5。

## 已集成

- 采集模板目录包含 10 个版本化内置模板。管理员可提交 HTML 预览、编辑并保存自定义草稿、浏览历史版本，或显式将 HTML 发送至 DeepSeek 请求受约束草稿。迁移 `0013` 保存组织级草稿版本。
- Fetch Dispatcher 在既有签名及授权检查后解析 HTML。可引用的高置信度标量字段进入现有证据流程，低置信度、冲突及自适应字段以待核验标记呈现。当前已接入 approved-test 流程。目录型和招标类模板可在预览页试用。
- 汽车知识库提供产品分类、六语词汇、买家画像和 HS 候选。行业 DeepSeek 分析使用与原始清单哈希一致的固定前缀。英文开发信识别已匹配的汽车零部件产品。
- 行业评分使用 `scoring-engine`，显示产品匹配、供应链适配、客户类型、可信度、采购证据、优先级和待核验项。评分引用已允许进入分析的证据。原有评分路径可继续使用。DeepSeek 分析可自动选择 Flash 或 Pro。
- DeepSeek Search 的来源域名可以保存到租户搜索历史。保存的来源仍需要身份和官网核验。Wikidata/GLEIF 路径继续可用。

## 验收与部署

- 在独立本机 PostgreSQL 上完成 API 回归，207 项通过，2 项跳过。最后一轮 V4、DeepSeek 和开放参考数据专项 12 项通过。模板库原有 83 项通过，35 页合成基准的字段准确率为 83.02%，完整度为 57.47%。前端通过 Webpack 生产构建和 TypeScript 检查。
- 两个评分引擎在同一批 27 例标注样本上比较。仅使用两边共有的产品、市场、企业和证据字段，同名包分别在独立进程加载。`scoring-engine` 的关系标签与标注一致 22 例。备用版按 `channel_prospect → channel_customer` 和 `low_relevance → unrelated` 映射后命中 8 例。这个统计使用首个引擎附带的标注集，存在口径和样本偏差。
- 在本机从 V3 Wikidata 快照载入 50 家候选，并用 V3 GLEIF 快照核验其中一家 ZF Friedrichshafen AG，LEI 为 `529900CAYOWB8YIG7X25`。企业名称、德国地域和业务描述作为评分参考。验证审核前入库受阻，确认审核后进入本地 CRM，随后引用一条证据保存英文规则草稿。
- 浏览器使用本机真实 API 测试了模板目录、合成 HTML 解析、六语知识查询、行业评分展示。[模板目录](mvp-evidence/v4-template-catalog.png) · [提取预览](mvp-evidence/v4-template-preview.png) · [汽车知识库](mvp-evidence/v4-automotive-knowledge.png) · [行业评分](mvp-evidence/v4-industry-score.png)
- 云端 `47.114.117.145` 的固定 SSH 主机密钥已核实，现有非交互身份无法认证。本轮数据库与配置备份、部署及 V4 线上复验尚未执行。现有 V3 实站的状态以 V3 交接为准。

## 后续事项

- 使用可访问的 QA SSH 身份，备份数据库和配置、更新镜像并进行上线复验。补测实际 DeepSeek 企业搜索、草稿供应商调用及付费统计。
- 为确有许可的企业官网开展采集试点。接通已保存的搜索候选、官网核验、授权采集和 CRM 全链路。补充低置信度字段人工裁定与自定义模板发布。
- 企业级知识库、跨批身份归并、增量刷新、分析复用、批量暂停及取消、商业原型全面接入仍待完成。当前缓存命中率尚未测量。
