# GlobalLead AI V8 — 供应链关系分析真实 QA 验收报告（`/supply-chain`）

- **任务编号**：`GL-V8-P3-TRADE-001` · **TASK-07（Supply Chain）**
- **日期**：`2026-12-06`
- **环境**：独立 QA `globallead-mvp`（`https://47.114.117.145`），经 V8 同源代理 `http://127.0.0.1:3008/api/v1`
- **结构化结果**：`PHASE-3-TRADE-RESULTS.json`、`docs/v8/phase-3/trade-api-probe.json`

---

## 验收结果清单

| 检查项 | 状态 | 实测证据 |
|---|---|---|
| 未登录 401 门禁（`GET /trade/relationships`） | **PASS** | 未登录返回 `401` |
| 正式授权数据集（`authorized_dataset`）空态 | **PASS** | HTTP `200`（`51ms`），`0` 节点 / `0` 边，页面如实展示空态，不生成虚假节点 |
| 真实 QA 关系图谱构建（`synthetic`） | **PASS** | HTTP `200`（`40ms`），SVG 准确渲染 **`6` 个真实节点**（出口商 + `HS 870829` + 进口商）与 **`3` 条关系边** |
| 节点点击与关联贸易记录联动 | **PASS** | 选中 `Synthetic V6 Buyer` 后右侧面板实时展示角色、关联边及 `GET /trade/records?party=...` 返回记录 |
| ID 映射边界保护（`party_key` vs `catalog_id`） | **PASS** | 未关联正式目录 UUID 时明确提示「未关联正式目录 UUID（不混用贸易哈希与目录 ID）」 |
| 已关联 `catalog_id` 跳转 `/companies/[id]` 与 CRM 联动 | **BLOCKED** | QA `authorized_dataset` 贸易记录为 `0`（`synthetic` 禁止绑定正式目录 `TradeIdentity`），待导入授权贸易批次并建立身份关联后复测 |
| 5 视口 × 双主题零横向溢出（10 组） | **PASS** | `1440 / 1280 / 768 / 390 / 320` × Light / Dark 全部 `overflow_px === 0` |
| 图谱三栏桌面比例与缩放控件 | **PASS** | 1440px 桌面三泳道完整可见（见 `supply-chain-1440-light.png`），支持放大/缩小/重置 |
