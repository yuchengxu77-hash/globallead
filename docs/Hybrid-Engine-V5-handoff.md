# GlobalLead AI V5 海关数据中心交接

## 基线与复用

基于 V4.4 应用提交 `751c442` 与上线记录 `b9f0d0f`。V5 应用提交为 `75fd295`，QA 分页修复提交为 `96b1e83`，新增 Alembic `0016`，沿用当前分支 `codex/globallead-v4`。独立目录中找到评分、行业知识与清洗引擎源码。海关中心复用既有行业评分、企业库、认证、CSV 读取器和 Acquisition Celery Worker。

`G:\globallead\data-cleaning-engine` 的 `0.1.0` 提供 CLI、测试与贸易 CSV 导出。V5 接入导出契约，在 API 边界接收有界分片。使用者需确认导出的 `company_name` 和 `supplier` 分别代表进口商和出口商，并清除港口、仓库或缺少主体的数据。清洗版 CSV 按同一编码、版本和方向分片。填写导出格式时，由管理员提供这三项适用条件。国家名称通过现有行业知识库归一，无法确定的国家需在上游修正。CSV 缺失的数量单位保留为空，趋势只汇总已知单位和币种。

## 企业贸易记录

- `GET /api/v1/trade/records` 支持 HS 前缀、版本、产品关键词、国家、日期范围、方向和企业筛选。数据范围默认授权，合成数据需显式选择。
- `GET /api/v1/trade/relationships` 从企业记录形成出口商、商品、进口商三段关系。按企业筛选可复查历史供应商和客户，支持通过已有目录审阅记录关联身份。同名同国是贸易侧的匹配线索，正式目录关联须管理员提供核对依据。
- `GET /api/v1/trade/trends` 给出按月记录数、分单位数量、分币种金额和相邻月份变化。数据不足时工作台显示空态。
- 订阅按用户、组织、数据范围和筛选条件保存。首次导入命中的记录生成站内提醒，跨批重复仅增加来源，不重复提醒。
- 企业评分使用交易方、商品及所选贸易记录、可用的已审核目录档案和现有工业汽车零部件行业知识引擎。界面可选 DeepSeek 解读，只发送分项数值、数据范围、角色和目录关联布尔值。使用既有凭据与人民币用量、Token 缓存账本。应用层沿用既有不限额模式。
- 合成数据使用独立范围、来源标签与记录键，无法关联正式企业库。导入不会自动创建 CRM 记录或启动发信。

## 增量导入与来源

`POST /api/v1/trade/imports/preview` 和 `POST /api/v1/trade/imports` 共享导入契约。管理员提交 `request_id`、稳定的 `source_namespace`、`source_label`、`source_type`、`usage_authorized: true`、`format` 及 UTF-8 CSV `content`。每批最多 4,000,000 字节和 10,000 行。原生表头必填 `record_id,hs_code,hs_version,product,origin,destination,direction,trade_date,importer,exporter`，可附数量、单位、金额、币种与来源行标识。批次采用原子处理，保留批次 SHA-256、原始文件行号和来源定位。稳定来源命名空间内按交易行 ID 与贸易维度跨批增量合并。相同记录保留首次入库数值，并追加后续来源；来源更正当前需单独复核。不同数据商之间的身份、交易合并需可核验的共同标识。

## 官方汇总

`GET /api/v1/trade/official` 使用固定端点查询 UN Comtrade、美国 Census 和 Eurostat，返回整年或相应月度统计、报告方、伙伴方、分级编码、金额、计量单位及查询来源。官方统计实时查询且与企业记录分开，公开服务的修订可通过重新查询取得。企业舱单来源保留 `EnterpriseTradeProvider` 增量游标接口，等待 CBP、ImportYeti 或 Volza 的授权接入。

- UN Comtrade 公共预览无需订阅密钥，单次最多 500 条。澳大利亚 2023 年 HS 8708 自全球进口返回 2,606,013,021.481 USD。[官方文档](https://comtrade.un.org/en/api-docs)
- Eurostat Comext DS-045409 的 2023 年丹麦自美国进口 HS 8708 返回 4,413,886 EUR。[官方文档](https://ec.europa.eu/eurostat/web/user-guides/data-browser/api-data-access/api-getting-started/comext-database)
- 美国 Census 通过既有秘密注入机制配置 `CENSUS_API_KEY`。无密钥时应用返回 503，公开端点匿名实测返回 HTTP 403。字段转换已用接口测试载荷验证。[官方示例](https://api.census.gov/data/timeseries/intltrade/imports/hs/examples.html)

## 验收与发布

- 2026-11-26（北京时间）通过既有 Workbench CLI 发布至独立 Compose 项目 `globallead-mvp`。首版部署标签为 `v5-75fd295-qa`。最终部署标签为 `v5-96b1e83-qa`，发布目录为 `/opt/globallead-mvp-releases/v5-96b1e83-qa`。仅切换 API、Web、获客 Worker 及其调度器。
- 首版部署前的数据库与配置备份为 `/opt/globallead-mvp-backups/v5-pre-20261126T063212Z`，分页修复发布前备份为 `/opt/globallead-mvp-backups/v5-pre-20261126T063605Z`。已核对数据库归档目录清单及全部备份 SHA-256。Alembic 已由 `0015` 升至 `0016`。API、Web 和 Authority 健康检查通过。应用回退时可使用备份中的 Compose 清单及 `v44-751c442-qa` 镜像。数据库恢复需先在独立库验证备份并核对发布后写入。
- 首版 V5 API 全量回归 218 项通过、2 项跳过。分页修复后的 V5 定向测试 2 项通过，QA 浏览器分页及采购趋势复验通过。最终全量复跑到 98% 后继续输出测试进度，本地 PostgreSQL 停止超时，pytest 未生成最终计数。V5 定向覆盖租户隔离、跨批去重与来源保留、企业图谱、订阅提醒、趋势、评分和统计分离。独立清洗模块测试集全部通过。TypeScript 和 QA Linux 生产构建均通过。
- QA 登录后通过应用 API 实时查询 UN Comtrade、Eurostat，分别返回 2,606,013,021.481 USD 和 4,413,886 EUR。Census 在 QA 缺少密钥，当前验收覆盖适配器字段和匿名响应。
- QA 管理员明确选择合成范围，将 3 条交易经线上 Celery 导入。按 HS、产品、国家、方向和日期得到 3 条记录。图谱显示 2 条交易关系，并可按企业收窄。最终版通过浏览器筛选、分页请求和采购趋势页面复验。2025 年 2 月相对 1 月金额增加 3,900 EUR，新增记录产生站内提醒，来源 SHA-256 可查。行业评分返回优先级 5/100，DeepSeek 数值解读返回 `completed`。已授权企业范围在本次验收未导入真实舱单。
- 实际浏览器截图见 [官方汇总](mvp-evidence/v5-official-statistics.png)、[供应链关系](mvp-evidence/v5-supply-chain.png)、[供应链移动端](mvp-evidence/v5-supply-chain-mobile.png)、[采购趋势](mvp-evidence/v5-purchase-trends.png)。
