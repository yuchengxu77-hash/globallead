# GlobalLead AI V8 — 供应链图谱与企业画像联动报告（TRADE-SUPPLY-CHAIN-LINKAGE-REPORT）

- **任务编号**：`GL-V8-P3-DATA-UNBLOCK-001` · **TASK-04**
- **日期**：`2026-12-06`
- **源码文件**：`apps/web-v8/components/TradeCenterPage.tsx`、`apps/web-v8/components/SupplyChainPage.tsx`

---

## 联动验收状态

| 联动场景 | 状态 | 说明 |
|---|---|---|
| `/trade` → `/supply-chain` 全量 7 参数 URL 传递 | **PASS** | 完整保留 `scope`、`hs_code`、`keyword`、`country`、`direction`、`start`、`end` 并在目标页自动还原筛选与图谱 |
| 图谱节点点击 → 右侧关联贸易边与记录拉取 | **PASS** | 选中公司节点实时请求 `GET /trade/records?scope=...&party={party_key}` |
| 未关联节点（无 `catalog_id`）边界保护 | **PASS** | 展示 `Unmatched` 徽章与「未关联正式目录 UUID」提示，提供前往 `/database` 检索入口 |
| 已关联节点（`catalog_id` 存在）跳转 `/companies/{catalog_id}` | **BLOCKED**（真实 QA 缺授权批次） | 代码路由已就绪（仅在 `node.catalog_id` 存在时渲染），待正式授权贸易数据导入并完成 TradeIdentity 映射后实机复验 |
| 响应式零溢出（`1440×900` 浅色、`390×844` 深色） | **PASS** | 截图 `docs/v8/phase-3/screenshots/data-unblock-identity-1440-light.png`、`data-unblock-identity-390-dark.png`，均 `0px` 溢出 |
