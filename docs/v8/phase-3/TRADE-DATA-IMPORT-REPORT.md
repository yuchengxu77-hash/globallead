# GlobalLead AI V8 — 正式贸易数据导入链路与验收报告（TRADE-DATA-IMPORT-REPORT）

- **任务编号**：`GL-V8-P3-DATA-UNBLOCK-001` · **TASK-02**
- **日期**：`2026-12-06`
- **环境**：独立 QA `globallead-mvp`（`https://47.114.117.145`），原始日志 `PHASE-3-DATA-UNBLOCK-RESULTS.json`

---

## 一、导入契约实测（真实 QA · 只读预览 PASS）

| 检查项 | 真实 QA 状态 | 实测结果 |
|---|---|---|
| `POST /api/v1/trade/imports/preview`（合法原生 CSV） | **PASS** | HTTP **`200 OK`**，解析 `count: 1`，自动计算并返回 `source.sha256`（不写入数据库） |
| `POST /api/v1/trade/imports/preview`（非法表头 CSV） | **PASS** | HTTP **`422 Unprocessable Entity`**，拒绝格式错误文件 |
| 契约限制核对（`services/api/app/trade_routes.py`） | **PASS** | 单批 ≤ `4,000,000` 字节、UTF-8 CSV、`request_id` 幂等校验、`permission.current()` 有效期门禁、带 `permission` 强制进入 `review` 审核态 |
| 正式授权贸易批次写入（`source_type=authorized_dataset`） | **BLOCKED** | 缺少书面授权企业级贸易 CSV（见 `TRADE-DATA-SOURCE-REGISTER.md`），未伪造授权批次入库 |

---

## 二、原生 CSV 表头与清洗规则（已核对后端 Schema）

- **必填表头**：`record_id, hs_code, hs_version, product, origin, destination, direction, trade_date, importer, exporter`
- **可选表头**：`quantity, quantity_unit, amount, currency, source_row_id`
- **清洗约束**：企业名去噪标准化、国家转 ISO-2、HS 编码与版本保留、港口/仓库名不得作为交易主体、未知单位与缺失金额保持 `null` 不猜测。
