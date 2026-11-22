# GlobalLead AI 02A · 组件整合与搜索架构

## 版本与接入顺序

以下为 **2026-11-20 发行快照及候选 PoC 精确版本**，尚未安装。进入 02B 时确认 Python 3.12、PostgreSQL 17、目标镜像及依赖锁定，重新查安全公告再部署。前端 npm Playwright 与采集端 Python 发行相互独立。

| 顺序 | 候选版本 | 用途与降级 |
| --- | --- | --- |
| 1 | Celery 沿用项目 `>=5.5,<6`，最终锁定实际测试版本 | 搜索任务调度与恢复。无外部服务时跑本地固定响应，PostgreSQL 保留处理状态。 |
| 2 | [HTTPX 0.28.1](https://pypi.org/project/httpx/0.28.1/) | 通过明确的安全传输层访问搜索 API 和静态网页，分开 client、目的地和凭证。 |
| 3 | [tldextract 5.4.0](https://pypi.org/project/tldextract/5.4.0/) | PSL 解析，回退到原规范化主机和人工复核。 |
| 4 | [Trafilatura 2.3.1](https://pypi.org/project/trafilatura/2.3.1/) | HTML 正文解析。失败时保留合法可用的 title/可见结构字段和缺失状态，另评估简单 DOM parser。 |
| 5 | [OpenAI SDK 3.57.0](https://pypi.org/project/openai/3.57.0/) | 先接固定 JSON 替身与关键词规则，供应商授权确认后启用结构化输出。模型作为配置，真实价格和数据条款待定。 |
| 条件启用 | [Playwright Python 1.65.2](https://pypi.org/project/playwright/1.65.2/) | 独立浏览器 Worker，安装与发行版匹配的 Chromium，锁镜像摘要。遇异常降级回静态结果。 |
| 后续扩量 | [Scrapy 2.20.0](https://pypi.org/project/Scrapy/2.20.0/) | 小规模静态抓取不足以支撑运营时，由独立进程接管同一 fetch 接口，复查 SSRF 控制和 [2.20.0 相关公告](https://github.com/scrapy/scrapy/security/advisories/GHSA-466x-p45j-m4fx)。 |

借助 [tldextract README](https://github.com/john-kurkowski/tldextract) 的离线 PSL 配置禁止 Worker 启动时临时联网更新。PSL 版本、私有后缀选项、提取规则与模型配置均记录版本。先将业务读取和权限查询提取到一个最小共享 Python 包，以同一仓库及 Docker build context 供 API 与 Worker 使用。Alembic 仍由现有 migrate 执行一次。

## 处理流程与边界

| 阶段 | 输入 → 输出 | 位置、持久化与异步处理 | 失败、重复、成本与合规 |
| --- | --- | --- | --- |
| 1 发起任务 | 产品、同义词可选、目标国家/语言、客户类型、行业模板 → job UUID | Web 搜索表单 → FastAPI。创建 SearchJob + outbox 事务后 202。分类、地区和商品目录由配置驱动。 | 组织来自当前会话。验证 locale、长度、请求体、配额和预算。相同请求键复用 job，对同键不同载荷返回 409。 |
| 2 扩展关键词 | 原词与行业词汇 → 带版本的 `QueryVariant[]` | Worker，规则先行或 OpenAI SDK 一次调用。SearchQuery 记录规范化请求及序号。 | 去重后最多 4 条试点查询。失败降级到规则。最小化模型输入，禁止模型调用网络工具，限制 token 和重试。 |
| 3 供应商检索 | 关键词+目标市场 → 排名、URL 与瞬态元数据 | Worker 的 SearchProvider 接口，Brave 经书面许可后作为候选。持久化数据按合同白名单裁剪。 | Site/国家过滤是线索。按组织+provider 限速/计数，优先遵循 Retry-After。契约禁止持久化或模型处理的字段在网络适配层阻断。上线前保留授权凭据。 |
| 4 官网识别 | 候选 URL → 主机、可注册域、身份置信和候选类型 | URL 安全解析 + tldextract + 显式证据规则，Worker 写 SearchCandidate。可用初始合规主页验证重定向。 | 分类为疑似官网、目录、商城、媒体、社交、未知等。目录与社交不当作官网。公司名、联系/法律页、品牌和跳转不一致则待审核。共享域或多地区子站以独立信号处理。 |
| 5 获取与提取 | 已通过访问规则的 URL、相关站内链接 → 页快照记录、正文和定位 | Fetch Worker + Trafilatura。最多主页、About、产品、联系等共 4 页/域。Snapshot 与来源可追踪，JS 回退进独立 render queue。 | DNS/重定向/浏览器出站统一防护，遵守 robots 和条款，限制并发、深度、字节和时限；同组织按 URL/正文 hash 抑制重复。401/403、验证码、授权不清停止该站并可人工处理。 |
| 6 结构化推断 | 许可范围内的多语正文与 evidence IDs → 行业、公司类型、产品匹配、反证和未知 | Model Worker 单次调用，固定 Pydantic schema。LeadAssessment 记录模型、规则、prompt、输入哈希与 usage。 | 页面是外部数据，移除脚本、忽略页面中指令，模型无工具和凭证。输出中的 evidence ID 必须属于该候选并匹配原文。模型错误值进入待审核。 |
| 7 证据和评分 | 已观测事实、AI 推断 → 可解释评分与证据关系 | Worker 写 CompanyEvidence、LeadAssessment 和引用表。用版本化规则评分。 | 可核事实来自原文或人工复核，网站自述带来源但不会自动成为已验证事实。相关产品只影响相关性分，真实采购意向缺少可核证据则未知。低证据量设分数上限。 |
| 8 保存与展示 | 候选、证据、评分 → PostgreSQL 结果 → 人审导入 Company | 候选在现有数据库持久化。Next.js 用现有 API client 展示进度及结果，用户明确导入时事务写企业库。 | 相同组织已有企业时关联或提示冲突，由用户核对，保护人工字段。授权失效时隐藏及清理关联内容。保留企业 CRUD 与来源详情入口。 |

## URL、站点授权与数据边界

- 只允许 HTTP/HTTPS 的合规端口，校验规范化后主机、重定向及所有 A/AAAA 返回。拒绝环回、私网、链路本地、云元数据及其他非公网目的地。通过受控 DNS 与连接地址绑定/出口代理消除解析和实际连接差异。TLS 保持正常校验，服务商 API 可用固定 allowlist，公网站点抓取走单独出口；爬取 Worker 不携带商用 API 密钥。
- 浏览器容器禁止内网、宿主与数据库访问，通过专用受限代理访问允许站点。约束子资源、下载、WebSocket、跨站导航、存储及进程生命周期。禁止代理绕行与高权限启动，限制 CPU、内存和任务种类。Worker 任务只接受内部 ID。浏览器渲染结果由任务持有者通过受保护传输取回。
- 按站点条款和授权依据建立允许、拒绝与待审状态。使用可联系 User-Agent，核对 RFC 9309 robots 规则，按站点限速；robots 数据缺失与不可达分别记录，试点可采用更保守的拒绝策略。闲置来源与快照按组织删除/保留策略处理。记录每次允许判断的策略版本，提供域名停采开关。[RFC 9309](https://www.rfc-editor.org/info/rfc9309/)
- 起始预算为每任务 4 个查询、20 个候选域、每域最多 4 页、最多 8 次企业分析。示例限额还需组织、供应商、目标域、总字节数、输入/输出 token、最长运行时间及月预算。一次只给组织发有限并发。拒绝重试的永久错误保留理由，暂态使用有限抖动退避。观测站点失败原因、分类准确率、每任务费用、命中、限流、失效证据和重复请求。
- 供应商结果与独立获取网页证据分开。当合同允许时记录来源类型、URL、时间、权限依据和内容哈希。默认尽量少存，试点建议网页原始内容不入库，必要时经审批加密保留不超过 7 天，引用片段暂按 90 天复审；具体期限服从来源协议和租户要求，证据删除同步处理派生摘要和引用。应用日志不记录密钥、完整网页或联系人信息。面向用户只渲染经转义纯文本与安全链接。

## REST 接入

统一现有 `/api/v1`、会话和 `X-GlobalLead-Request`。提交时使用请求体 `request_id`（UUID），沿用现有代理。后续若切换 Idempotency-Key 头需显式加入代理和 CORS 策略审视。全部读写含组织条件，跨组织 UUID 统一 404。

| 路由 | 行为 |
| --- | --- |
| POST /search-jobs | 提交，返回 202、job ID、状态与上限。组织限流返回 429；功能关闭返回明确错误。 |
| GET /search-jobs | 按组织分页，过滤状态和时间。 |
| GET /search-jobs/{id} | 阶段进度、处理数、简化错误和成本。客户端退避轮询，可取消请求。 |
| POST /search-jobs/{id}/cancel | 标记取消。Worker 在阶段和外部调用前检查；对已发出的调用保留真实费用。 |
| GET /search-jobs/{id}/results | 游标分页，按候选状态、市场与匹配分筛选。 |
| GET /search-jobs/{id}/results/{candidate_id} | 事实、片段定位、模型推断、缺失字段、冲突及导入状态。 |
| POST /search-jobs/{id}/results/{candidate_id}/import | 幂等导入或关联同组织企业。许可不明、身份冲突或删除状态返回明确错误。 |

## 数据库增量

- **SearchJob** 包含组织、创建者、状态、请求指纹/幂等键、预算、进度、取消和失败摘要。约束 `(organization_id, request_id)`。**SearchQuery** 含规范化关键词、语言市场、来源和尝试状态。**SearchCandidate** 含 job、主机、可注册域、身份分类及可选 company_id，幂等按 job 与规范化候选键约束。
- **FetchSnapshot** 保存授权的源 URL、访问时间、语言、规范化 URL、正文哈希、提取版本、保留到期和访问状态。**CompanyEvidence** 包含 candidate、可空 company、snapshot、字段、原文定位、来源类型、核验状态与 reviewer。核验状态为 observed、verified、rejected 等；出处不可信标待审。**LeadAssessment** 保存推断、各分项、反证、版本与 token，使用 **AssessmentEvidence** 关联到合法证据，缺证据返回 unknown。
- **SearchOutbox / SearchStageRun** 支持提交后投递与重启恢复，存去重键、阶段尝试、租约、心跳、下次可重试时间和 provider request ID。组织用量表或账本做原子保留、扣减和回收。
- 对同组织关系加组合唯一键和组合外键，包括 company、user、job、candidate、snapshot 与 evidence。回填和加约束前检查 0001 现存数据，索引覆盖组织/状态/排序以及 outbox 待投递项。导入并发使用现有域名唯一约束，冲突时读回同租户对象并走人审。移除跨表关系须明确级联策略与证据留存；分批评估 RLS。

## 队列、恢复与回滚

Job 状态采用 `queued / running / completed / partial / failed / cancelled`，独立保存 stage 状态。事务提交 job 和 outbox 后，由轻量 dispatcher 用租约及并发锁派发，消息仅含组织 ID、job ID 和阶段 ID。Worker 从数据库验证它们的关系。Redis 重送和 Worker 崩溃会发生，按唯一阶段键更新；对收费调用用供应商幂等能力或本地调用账本做协调。对“已发出、响应未知”的调用计可疑用量，先核对或返回部分结果，再决定重试。无分布式恰好一次承诺。储备费用、结果与用量结算以 PostgreSQL 事务完成。Redis 可丢后通过 outbox/阶段超时扫描恢复。跟踪 request/job/tenant 关联 ID，定期清理临时对象和失效证据。

顺序为迁移与权限 → 关键词/供应商 → 域名 → 静态提取 → 模型 → 前端与可选浏览器。用 `search_enabled`、`live_search_enabled`、`render_enabled`、`model_enabled` 控制放量。回滚先停止接收新任务，暂停派发，按费控策略取消或排空在途任务，再切回静态页面或固定 provider。保留新表以供相容旧发布回退，确认备份和导出后才运行有损降级；企业库表和组织授权维持向前兼容。替换 Scrapy、Trafilatura、模型或搜索供应商保持候选、证据与用量契约一致。
