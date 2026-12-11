# GlobalLead AI V8 — 海关数据中心真实 QA 验收报告（`/trade`）

- **任务编号**：`GL-V8-P3-TRADE-001` · **TASK-07（Trade）**
- **日期**：`2026-12-06`
- **环境**：独立 QA `globallead-mvp`（`https://47.114.117.145`），经 V8 同源代理 `http://127.0.0.1:3008/api/v1`
- **结构化结果**：`PHASE-3-TRADE-RESULTS.json`、`docs/v8/phase-3/trade-api-probe.json`

---

## 验收结果清单

| 检查项 | 状态 | 实测证据 |
|---|---|---|
| 未登录 401 门禁（5 个贸易接口） | **PASS** | `/trade/records`、`/relationships`、`/trends`、`/subscriptions`、`/alerts` 均返回 `401` |
| 正式授权数据集（`authorized_dataset`）空态 | **PASS** | HTTP `200`（`55ms`），返回 `0` 条记录，页面如实展示空状态，无虚构记录 |
| QA 合成贸易数据（`synthetic`）列表渲染 | **PASS** | HTTP `200`（`58ms`），渲染 `4` 条记录，页头与行内明确显示 `合成测试数据（synthetic）` |
| HS Code 查询（`hs_code=870829`） | **PASS** | HTTP `200`，精准命中对应记录 |
| 商品关键词查询（`keyword=seat` / 无命中） | **PASS** | `seat` 命中、`nonexistent-qa-999` 返回 `0` 条 |
| 来源证据溯源（`GET /trade/records/{id}/evidence`） | **PASS** | HTTP `200`（`50ms`），展示批次标签、行号与定位符 |
| 第一阶段免费规则评分（`POST .../score`, `explain_with_deepseek: false`） | **PASS** | HTTP `200`，返回 `globallead-scoring-1.0.0:v43` 分项得分，**0 次付费 AI 调用** |
| 采购趋势分析（`GET /trade/trends`） | **PASS** | HTTP `200`（`34ms`），返回 `2025-01`、`2025-02`、`2026-11` 共 3 个月度桶 |
| 商机监控（`/subscriptions` & `/alerts`） | **PASS** | HTTP `200`，实测展示已有 `2` 条订阅与 `4` 条提醒 |
| 正式授权贸易记录实测（非合成） | **BLOCKED** | QA 租户尚未导入已授权正式海关批次（`authorized_dataset` 记录数为 `0`），按约束不以合成数据冒充正式授权记录 |
| 5 视口 × 双主题零横向溢出（10 组） | **PASS** | `1440 / 1280 / 768 / 390 / 320` × Light / Dark 全部 `overflow_px === 0` |
| AI 费用控制 | **PASS** | 测试前后 `model_calls: 16 → 16`、`search_calls: 140 → 140`（**¥0 新增费用**） |
