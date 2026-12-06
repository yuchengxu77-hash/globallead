# GlobalLead AI V8 — 供应链关系分析实现说明（`/supply-chain`）

- **任务编号**：`GL-V8-P3-TRADE-001` · **TASK-03**
- **日期**：`2026-12-06`
- **源码文件**：`apps/web-v8/app/supply-chain/page.tsx`、`apps/web-v8/components/SupplyChainPage.tsx`、`apps/web-v8/components/AppShell.tsx`

---

## 一、三栏响应式工作台与图谱架构

1. **左侧面板（筛选与贸易实体）**：
   - 支持 URL 参数承接（从 `/trade` 点击「供应链图谱 →」自动带入 `scope`、`hs_code`、`keyword`）。
   - 支持商品关键词、HS Code、国家代码服务端过滤，以及当前图谱企业节点的实时定位与选中。
2. **中间面板（确定性 SVG 供应链关系图谱）**：
   - 完全由真实 `GET /api/v1/trade/relationships` 返回的 `nodes` 与 `edges` 构建，**零随机节点、零虚构关系边**。
   - 采用三泳道分层布局：**出口商 / 供应商 → 商品 / HS Code → 进口商 / 采购商**，桌面端（`>=1120px`）采用 `minmax(250px,285px) minmax(480px,1.9fr) minmax(270px,320px)` 比例保证三泳道免滚动完整可见；提供放大、缩小、重置缩放控件，移动端支持横向平滑滚动查看。
3. **右侧面板（企业关系详情与画像联动）**：
   - 选中企业节点后按需拉取 `GET /api/v1/trade/records?scope=...&party={node.id}` 展示关联贸易记录与关联贸易边。
   - **严格 ID 映射边界**：仅当后端在 `authorized_dataset` 下返回已核验的 `node.catalog_id` 时才提供直达 `/companies/{catalog_id}` 企业深度画像入口；未关联时明确提示「未关联正式目录 UUID（不混用贸易哈希与目录 ID）」，并提供前往 `/database` 检索入口。
4. **全局导航整合**：`AppShell.tsx` 桌面顶栏、移动端抽屉及命令面板新增「海关情报（`/trade`，快捷键 `G → T`）」与「供应链（`/supply-chain`，快捷键 `G → S`）」，保持 Overview、Discovery、Database 零破坏。
