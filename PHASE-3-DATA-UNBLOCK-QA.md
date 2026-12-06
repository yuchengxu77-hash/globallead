# GlobalLead AI V8 — 正式贸易数据接入真实 QA 验收报告（PHASE-3-DATA-UNBLOCK-QA）

- **任务编号**：`GL-V8-P3-DATA-UNBLOCK-001` · **TASK-05**
- **日期**：`2026-12-06`
- **环境**：独立 QA `globallead-mvp`（`https://47.114.117.145`），经 V8 同源代理 `http://127.0.0.1:3008/api/v1`
- **原始日志**：`PHASE-3-DATA-UNBLOCK-RESULTS.json`
- **结论**：技术准备与安全防线 **PASS**；正式授权数据入库与正式身份映射 **BLOCKED**（缺少书面授权企业级贸易数据，严禁以 `synthetic` 替代正式验收）。

---

## 分项 QA 结果

| 验证项 | 真实 QA 状态 | 实测证据 |
|---|---|---|
| 导入预览合法 CSV（`POST /trade/imports/preview`） | **PASS** | `200 OK`，`count: 1`，返回 `source.sha256`，零入库污染 |
| 导入预览非法 CSV（`POST /trade/imports/preview`） | **PASS** | `422 Unprocessable Entity` |
| 历史贸易批次质量审计（`GET /trade/imports`） | **PASS** | `200 OK`，审计全部 `3` 批既有记录 |
| 合成数据拒绝绑定正式目录（`POST /trade/records/{id}/identity/importer`） | **PASS** | `422`（`Synthetic parties cannot link to the company catalog`） |
| `/trade` → `/supply-chain` 7 参数 URL 联动 | **PASS** | 完整还原 `scope / hs_code / keyword / country / direction / start / end` |
| 管理员 TradeIdentity 交互状态与多端零溢出 | **PASS** | `Unmatched` 徽章可见，`1440×900` 浅色与 `390×844` 深色均为 `0px` 溢出 |
| `authorized_dataset` 正式贸易记录入库与分页筛选 | **BLOCKED** | 缺少书面授权企业级贸易数据（当前 `0` 条） |
| `authorized_dataset` 进口商/出口商 TradeIdentity 映射与 `/companies/{catalog_id}` 跳转 | **BLOCKED** | 依赖正式授权贸易批次导入 |
| AI 费用与代码/DB 隔离 | **PASS** | `model_calls: 16 → 16`、`search_calls: 140 → 140`（**¥0 新增付费**），未改 V3/V7.2/Schema/DuckDB |
