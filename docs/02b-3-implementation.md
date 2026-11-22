# 02B-3 实施说明

## 规则与来源

`query_provider.normalize_url` 校验 HTTP(S)、拒绝带凭证的 URL，统一 IDNA 主机、默认端口、尾点和空路径，移除片段。版本化跟踪参数表定义可移除项。其余参数保持原字节、顺序和重复次数。原始 URL、路径、排名、来源名称及规则版本保存在查询关联的命中记录中。

`website_identity.WebsiteClassifier` 使用 tldextract 5.4.0 的内置 PSL 快照。配置空下载地址和禁用磁盘缓存，解析时无需 DNS 或 HTTP。默认包含私有后缀，可用 `WEBSITE_PSL_PRIVATE=false` 禁用，结果携带快照及模式版本。未知后缀不给出可注册域。[固定版本](https://pypi.org/project/tldextract/5.4.0/) · [BSD-3-Clause 项目](https://github.com/john-kurkowski/tldextract)

网站类别包括疑似企业官网、企业目录、交易平台、社交平台、新闻媒体、政府网站、其他、未知。平台规则按明确后缀边界匹配。来源名称与域名标签一致时得到 60 分和中等置信度，信息不足时得到 0 分和未知。各条记录保存解释、规则、PSL 版本、冲突信号、需复核状态和分析时间。类别规则、跟踪参数及版本集中在 `website_rules.py`。

tldextract 在现有 Worker 内部署，无额外服务。核对时上游仓库的安全公告页未列公开公告。依赖树的完整漏洞审计不在本次验收范围内。[上游安全公告](https://github.com/john-kurkowski/tldextract/security/advisories)

## 去重、审核和迁移

0004 用 `(organization_id, job_id, website_url)` 替换原主机唯一约束。所有查询命中仍通过原关联表保存，同 URL 的多个排名附在对应查询关联。主机相同但路径或业务参数不同，保留为独立候选。同主机、同可注册域和不同域名同名称返回依次优先的关联类型。关系由同任务已保存的字段推导，名字冲突保存为复核信号。企业库关联沿用原模型。

迁移保留旧任务、查询、全部候选 UUID、旧标准化网址、关联及排名。旧记录标记 `legacy-0003` 并保持待分析。旧系统未保存的原始命中无法回补。保留下来的旧路径仍可通过来源关联查看。当前固定样本每任务保留上限仍为 20 候选。已有重复主机时，降级的旧唯一约束会拒绝事务，数据保留供人工处置。

审核为追加审计，记录组织、任务、候选、管理员、时间、决定、备注与 Fixture 标志。组合外键保护候选及审核人归属。确认只表示人工接受候选作为网站线索，自动评估保持独立，身份核实始终显示为否。候选详情返回最近 50 次审核。

## 接入与 API

Worker 在已有 `website_identification` 阶段按候选提交。每次写入前复查租约和取消请求，恢复时跳过已分析记录，并重新计算冲突。单个无效 URL 保存分析失败，其他候选继续。混合分析结果使任务进入 partial。重复消息仍由原有阶段认领机制处理。

- `GET /api/v1/search-jobs/{id}/candidates` 返回候选及可选 `website_type` 筛选。
- `GET /api/v1/search-jobs/{id}/candidates/{candidate_id}` 返回来源、关系和历史。
- `POST /api/v1/search-jobs/{id}/candidates/{candidate_id}/review` 需要管理员 Cookie 和写请求头，接受 `{"decision":"confirmed","note":""}`，其他决定为 `rejected` 和 `needs_review`。

现有搜索页显示真实 API 结果，地址栏记录任务 UUID 供刷新恢复。Fixture 数据明确标记。真实网站权限、内容证据和企业主体核实属于下一阶段工作。测试与 Compose 结果见 [测试报告](02b-3-test-report.md)。
