# GlobalLead AI V8 — 海关数据中心实现说明（`/trade`）

- **任务编号**：`GL-V8-P3-TRADE-001` · **TASK-02**
- **日期**：`2026-12-06`
- **源码文件**：`apps/web-v8/app/trade/page.tsx`、`apps/web-v8/components/TradeCenterPage.tsx`、`apps/web-v8/lib/api.ts`

---

## 一、功能与接口对接

1. **数据源边界与显式切换**：
   - 默认加载 `scope=authorized_dataset`（正式授权贸易数据），无数据时诚实展示空状态，不虚构任何海关记录。
   - 支持显式切换至 `scope=synthetic`（QA 合成测试数据），并在页头与记录行清晰标注 `合成测试数据（synthetic）`。
2. **多维筛选与 HS Code 获客**：
   - 对接 `GET /api/v1/trade/records`（服务端 50 条/页分页 + `has_more`），支持 `keyword`、`hs_code`、`country`（ISO-2）、`direction`（`import`/`export`）、`start`/`end` 日期范围及 `party`（64位哈希实体下钻）。
   - 点击表格中的进口商或出口商名称即可自动按 `importer_key` / `exporter_key` 下钻其贸易关系（竞争对手/供应商分析）。
3. **来源证据溯源与免费规则评分（第一阶段 · ¥0）**：
   - 展开任意贸易记录调用 `GET /api/v1/trade/records/{id}/evidence` 展示批次来源、行号、定位符与入库时间。
   - 点击「评估进口商（¥0）」或「评估出口商（¥0）」调用 `POST /api/v1/trade/records/{id}/score`（`explain_with_deepseek: false`），展示可解释规则评分（`globallead-scoring-1.0.0:v43`），**0 次 DeepSeek 付费调用**。
4. **采购趋势分析与商机监控**：
   - 趋势标签页对接 `GET /api/v1/trade/trends`，展示月度记录数、数量、金额与相邻月变化；不足 2 个月时明确提示「样本不足」。
   - 监控标签页对接 `GET/POST/DELETE /api/v1/trade/subscriptions` 与 `GET /api/v1/trade/alerts`、`POST /api/v1/trade/alerts/{id}/read`。
5. **响应式与双主题**：桌面端全宽 7 列表格 + 行内证据/评分带；`<900px` 移动端自动切换卡片流；完整支持浅色与深色模式。
