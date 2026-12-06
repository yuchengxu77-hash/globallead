# GlobalLead AI V8 — 现有贸易 API 能力盘点（TRADE-API-INVENTORY）

- **任务编号**：`GL-V8-P3-TRADE-001` · **TASK-01**
- **日期**：`2026-12-06`
- **源码依据**：`services/api/app/trade_routes.py`
- **真实 QA 探测环境**：`https://47.114.117.145`（经 `/api/v1` 同源代理），原始日志 `docs/v8/phase-3/trade-api-probe.json`

---

## 一、可用接口总览

| 接口路径 | 方法 | 权限与门禁 | 请求参数 / 载荷 | 返回结构 | 分页 / 上限 | QA 实测耗时 |
|---|---|---|---|---|---|---:|
| `/api/v1/trade/records` | `GET` | 登录必需（未登录 `401`），按租户隔离 | `scope`（`authorized_dataset` \| `synthetic`）、`hs_code`（前缀）、`hs_version`、`keyword`（品名模糊）、`country`（ISO-2，匹配起运或目的国）、`direction`（`import` \| `export`）、`start` / `end`（日期）、`party`（64位 hex `importer_key`/`exporter_key`）、`page`（1–10000） | `{ items: TradeRecord[], has_more: boolean }`；每条含 `id, scope, hs_code, hs_version, product, origin, destination, direction, trade_date, importer, exporter, importer_key, exporter_key, quantity, quantity_unit, amount, currency` | 固定 `50` 条/页 + `has_more` | `55–58 ms` |
| `/api/v1/trade/records/{trade_id}/evidence` | `GET` | 登录必需，租户隔离（越权/不存在 `404`） | 路径参数 `trade_id`（UUID） | `[{ batch_id, source, line, locator, ingested_at }]` | 最多 `100` 条 | `50 ms` |
| `/api/v1/trade/relationships` | `GET` | 登录必需，租户隔离 | 同 `Filters`（不含 `page`） | `{ nodes: TradeNode[], edges: TradeEdge[], records: number }`；`company` 节点在 `authorized_dataset` 下若有已审核 `TradeIdentity` 才附带 `catalog_id` | 最多分析 `5,000` 条记录（超出返回 `422`） | `40–51 ms` |
| `/api/v1/trade/trends` | `GET` | 登录必需，租户隔离 | 同 `Filters`（不含 `page`） | `[{ month, records, quantity, amount, change }]`（仅相邻月输出 `change`） | 最多分析 `5,000` 条记录 | `34–48 ms` |
| `/api/v1/trade/records/{trade_id}/score` | `POST` | 登录必需 + `X-GlobalLead-Request: 1` | `{ product, role: "importer"\|"exporter", explain_with_deepseek: false }` | `{ scores, explanation, scope, ai, trade_id, catalog_id, version }`；`explain_with_deepseek: false` 时为免费规则评分（`¥0`） | 单条记录 | `~55 ms` |
| `/api/v1/trade/subscriptions` | `GET` / `POST` | 登录必需（POST 需写入头） | POST 接收 `Filters` | `[{ id, scope, filters }]` | 每用户上限 `25` 条（超限 `429`） | `~45 ms` |
| `/api/v1/trade/subscriptions/{sub_id}` | `DELETE` | 登录必需 + 写入头 | 路径参数 `sub_id` | `204 No Content`（不存在 `404`） | — | — |
| `/api/v1/trade/alerts` | `GET` | 登录必需，用户+租户隔离 | `page`（1–10000） | `[{ id, read_at, created_at, trade }]` | `50` 条/页 | `~45 ms` |
| `/api/v1/trade/alerts/{alert_id}/read` | `POST` | 登录必需 + 写入头 | 路径参数 `alert_id` | `204 No Content` | — | — |
| `/api/v1/trade/records/{trade_id}/identity/{role}` | `POST` | 仅 `admin` + 写入头 | `{ catalog_id, evidence }` | `{ party_key, catalog_id }`；仅限 `authorized_dataset`（`synthetic` 返回 `422`） | — | — |

---

## 二、QA 当前数据覆盖与边界说明

1. **`authorized_dataset`（正式授权贸易数据）**：QA 当前返回 **`0` 条记录**（HTTP `200`，空状态正常）。前端默认加载 `authorized_dataset`，不虚构任何正式贸易记录。
2. **`synthetic`（QA 合成测试贸易数据）**：QA 当前含 **`4` 条记录**、**`6` 个图谱节点**、**`3` 条贸易边**、**`3` 个月度趋势桶（`2025-01`、`2025-02`、`2026-11`）**。前端提供显式数据源切换，并在所有 `synthetic` 视图上清晰标注 **`合成测试数据 · synthetic`**。
3. **能力缺口（明确标记，不假设存在）**：
   - `GET /trade/records` 仅支持按 `party`（64位哈希 `importer_key`/`exporter_key`）过滤，不支持直接按自由文本企业名模糊搜索（前端可通过选中关系节点或点击记录中的进口商/出口商哈希 `party_key` 实现精确下钻）。
   - `GET /trade/official` 需要特定官方统计参数（无参返回 `422`），本轮不强行接入未约定参数的官方汇总接口。
   - 实时外部海关增量推送未在后端启用；商机监控通过既有 `GET/POST/DELETE /trade/subscriptions` 与 `GET /trade/alerts` 真实对接。
