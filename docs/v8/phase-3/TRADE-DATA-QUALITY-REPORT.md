# GlobalLead AI V8 — 贸易数据来源与质量监控报告（TRADE-DATA-QUALITY-REPORT）

- **任务编号**：`GL-V8-P3-DATA-UNBLOCK-001` · **TASK-06**
- **日期**：`2026-12-06`
- **数据依据**：真实 QA `GET /api/v1/trade/imports`（`200 OK`）与 `GET /api/v1/trade/relationships`

---

## QA 现有贸易批次质量审计

| 指标 | 当前 QA 真实值 | 说明 |
|---|---:|---|
| 贸易导入总批次数（`GET /trade/imports`） | `3` | 全部为历史 `synthetic` 测试批次（2 批 `completed`，1 批 `rejected`） |
| `authorized_dataset` 有效记录数 | `0` | 尚未导入正式授权批次 |
| `synthetic` 有效记录数 | `4` | 仅供内部测试，已与正式授权数据严格隔离 |
| 已关联目录企业数 / 未关联交易方数 | `0 / 5`（synthetic） | 正式授权数据导入并映射后按 `nodes.filter(n => n.catalog_id)` 实时统计 |
| 失败记录数 / 重复记录数 / 名称异常数 | 依批次 `summary` 读取 | 后端未单独暴露名称异常统计字段时明确标注「暂不可用」，不编造数值、不改 Schema |
