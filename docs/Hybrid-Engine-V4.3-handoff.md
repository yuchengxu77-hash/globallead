# GlobalLead AI V4.3 交接

## 接管与发布状态

从 `codex/globallead-v4` 的 `70321ac` 接管，保留了已有 V4.3 工作树。独立模块位于 `G:\globallead`，当前模板库、行业评分引擎沿用仓库已集成的 1.0.0 源码。

原独立 QA 项目 `globallead-mvp` 已通过 Workbench CLI 1.0.6 部署 `v43-fd82dfd-qa`，应用源码提交为 `fd82dfd`。数据库从 `0013` 升至 `0014`，新增获客任务、域名许可及模板发布状态。API、Web 登录页、Gateway 和 Authority 已复验。

两次数据库及 Compose 配置备份分别为 `/opt/globallead-mvp-backups/v43-precut-20261125T134429Z` 和 `/opt/globallead-mvp-backups/v43-pre-ted-20261125T141701Z`。归档目录可读，SHA-256 校验通过。当前发布参数在原 Compose 配置、第一轮发布目录 `v43-98c55ce-qa` 的 `runtime.env`、`fetch-images.compose.yaml` 以及当前发布目录 `v43-fd82dfd-qa` 的 `refresh-images.compose.yaml`、`fetch-spool-group.compose.yaml` 中。后一个覆盖层给 Fetch Dispatcher 补回结果卷所需用户组。采集密钥保存在原秘密目录。回退到 V4 时使用第一次备份的 Compose 清单与 `v4-07a1232-qa` 镜像。需要恢复数据库内容时，先在独立库验证归档并核对切换后写入。

## 代码状态

- 获客任务以产品、市场和买家类型生成多语查询，德国任务包含本地德语第二轮。未匹配产品可请求 DeepSeek 翻译。可按初步名称匹配目标结束。任务支持暂停、恢复、取消、明确限流的有限重试及不确定请求的中断标记。
- 搜索来源及保留期限入库，保留域名、页面地址、标题、摘要、哈希和查询出处。搜索结果进入同一组织的候选审核，来自搜索标题的名称仍待核验。企业候选库按组织和来源域名跨批归并展示。
- 域名许可页保存依据、官网入口、路径和有效期。批准后使用既有 Fetch Worker、Gateway 与 Authority 排队。已获准的首页 HTML 用于发现同源的企业介绍、产品和联系页，后续任务只接受许可范围内的路径。
- 官网字段、搜索证据及测试站点分别标记来源。解析复用现有十个内置模板和自适应提取。选定的组织模板草稿可以发布并随网站许可使用。字段核验带操作审计，CRM 入口要求当前有效的官网证据和人工审核。
- 官网采集可保存行业评分。相同候选、证据、产品和模型参数可复用有效的 DeepSeek 分析。费用账本保留已报告的人民币搜索费用，缺失金额单独计数。模型调用继续复用原有人民币估算及缓存统计。

## 德国真实试点

切换前在原 QA API 容器中以仅本次进程生效的开关调用已有 DeepSeek 凭据。三个产品分别使用德文搜索词。这组连通性复验未写入候选或 CRM。

| 产品 | DeepSeek 搜索调用 | 供应商结果 |
| --- | ---: | ---: |
| 汽车座椅骨架 | 1 | 50 |
| 汽车冲压件 | 1 | 50 |
| 汽车焊接总成 | 1 | 50 |
| 合计 | 3 | 150 |

结果包含 98 个不同来源域名，含媒体、行业目录及企业网站。该组试验的人民币实际搜索账单未取得。搜索按成功且有结果的请求计费。[DeepSeek 搜索计费](https://api-docs.deepseek.com/guides/search/)

本地完整搜索回执保存在 `.local/v43-qa-provider.log`，只含搜索结果元数据及运行摘要。

本地 PostgreSQL 回归覆盖迁移元数据、任务并发、许可隔离和撤销、证据、分析以及 Fetch 策略，72 项通过。Windows 跳过一项须在 Linux 执行的 Unix socket 测试。前端 Webpack 生产构建和 Compose 合并配置检查通过。

上线后的三项 DeepSeek 任务均进入人工审核。座椅骨架运行 12 次搜索得到 339 条结果，冲压件 14 次得到 443 条，焊接总成 12 次得到 424 条。合计 38 次、1,206 条结果和 370 个不同来源域名。按名称与域名初步匹配得到 7 个候选域名。账本对 38 次搜索均记录人民币实际费用未知。QA 模型账本显示已报告的累计缓存命中率为 0%。[批量获客截图](mvp-evidence/v43-live-acquisition.png)

首批许可记录已在 QA 审核中心录入，范围含 `books.toscrape.com` 首页与 `/catalogue/*`、`ted.europa.eu` 英德文公告路径以及 `api.ted.europa.eu` 的 `POST /v3/notices/search`。内部复核周期截至 2027-11-25。此前自动审批系统拒绝了对搜索来源批量标记许可，本轮仅对用户随后指定的三个域名录入批准范围。[许可审核截图](mvp-evidence/v43-live-permissions.png)

TED 官方接口返回德国采购方、CPV 343 类下 496 份命中。通过应用实际读取并保存前两页共 100 份，保守按法人名称去重得到 55 个中标企业候选。相同请求编号已验证可复用存档。CPV 343 覆盖较广的汽车零部件范围，试点产品适配及企业身份仍待核验。个人联系方式及外链未入库。[TED 公告证据截图](mvp-evidence/v43-live-public-sources.png) · [TED 法律说明](https://ted.europa.eu/en/legal-notice) · [自动访问说明](https://ted.europa.eu/en/simap/developers-corner-for-reusers) · [TED Search API](https://docs.ted.europa.eu/api/latest/search.html)

首轮三条 HTML 任务因 Fetch Dispatcher 缺少结果卷的读取组而标为结果未知。权限修复后，Books to Scrape 首页和第二页均经现有 Gateway、Authority 和 Worker 采集成功，各提取 20 条图书字段记录和 51 个分类链接。目录证据带 QA 沙盒来源标记，禁止导入正式企业库。修复后的两条 TED 公告 HTML 请求均被采集器拒绝，网页验证为 0/2，仍可审核由官方 API 获取的字段级证据。企业官网试点采集为 0，首批获准范围属于采购公告和测试沙盒。[Books to Scrape](https://toscrape.com/)

TED 接入专项在隔离 PostgreSQL 上通过 7 项，涵盖来源字段筛选、租户许可、幂等请求、入库隔离和撤销后拦截。最新 TypeScript 检查、QA Webpack 生产构建及发布健康检查通过。完整日志在本地 `.local/v43-*.log`。

另用 QA 已人工审核并入库的 ZF Friedrichshafen AG 复验评分和开发信。行业评分引用 3 条现存证据，供应链适配 30、客户类型适配 30、数据可信度 22.3、优先级 4.4。DeepSeek Flash 返回 20/100，供应商报告 4,685 Token，单次人民币估算为高峰 ¥0.0006492、低峰 ¥0.0003246。相同请求第二次命中持久化分析缓存，没有新增模型调用。成功保存 1 封无收件人的 DeepSeek 开发信草稿，未发送。复验后 QA 累计 14 次模型调用，供应商已报告的 Token 缓存命中率约 20.22%，累计人民币估算为高峰 ¥0.1952502、低峰 ¥0.0976251。该组结果来自已有 CRM 资料，独立于 TED 新发现。

## 尚待验收

- 核心搜索、候选库、企业画像、评分、网页证据与 CRM 审核入口已接真实 API。跨域法人归并、定时增量刷新和跨批分析复用尚未完成。TED 公告记录仍需独立的身份核验才能进入正式企业库。
- 德国试点新增 CRM 入库 0。已取得 55 个广义 CPV 343 法人中标候选，三种产品分别达到目标企业数及 20 家官网采集仍未验收。TED 网页采集保持现有限制，已获准的官方 API 管道继续可用。
