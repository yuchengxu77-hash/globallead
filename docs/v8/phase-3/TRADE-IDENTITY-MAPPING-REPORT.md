# GlobalLead AI V8 — TradeIdentity 企业身份映射报告（TRADE-IDENTITY-MAPPING-REPORT）

- **任务编号**：`GL-V8-P3-DATA-UNBLOCK-001` · **TASK-03**
- **日期**：`2026-12-06`
- **前端实现**：`apps/web-v8/components/SupplyChainPage.tsx`
- **原始日志**：`PHASE-3-DATA-UNBLOCK-RESULTS.json`

---

## 一、后端契约与安全防线真实 QA 验证

| 检查项 | 真实 QA 状态 | 实测结果 |
|---|---|---|
| `POST /api/v1/trade/records/{id}/identity/{role}`（`synthetic` 数据拒绝） | **PASS** | 对真实 QA 合成贸易记录提交映射，后端返回 **`422`**（`Synthetic parties cannot link to the company catalog`），严格阻止合成数据关联正式目录 |
| ID 严格分层（`importer_key`/`exporter_key` vs `catalog_id`） | **PASS** | 前端明确区分 64 位交易方哈希与企业目录 UUID，严禁将哈希直接传入 `/companies/[id]` |
| 前端管理员身份映射交互（`/supply-chain` 右侧面板） | **PASS** | 已实现：`Verified · 已关联正式目录` / `Candidate Found · 待管理员确认` / `Unmatched · 未关联正式目录`；明确标注「管理员人工确认映射（直接写入 TradeIdentity）」，不虚构双阶段审批；`synthetic` 模式下明确提示拒绝 422 |
| 正式授权进口商 / 出口商首次 TradeIdentity 映射持久化 | **BLOCKED** | 依赖 `authorized_dataset` 正式贸易批次导入（当前为 `0` 条） |
