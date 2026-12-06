# GlobalLead AI V8 — 正式贸易数据来源台账（TRADE-DATA-SOURCE-REGISTER）

- **任务编号**：`GL-V8-P3-DATA-UNBLOCK-001` · **TASK-01**
- **核查日期**：`2026-12-06`
- **核查结论**：**BLOCKED（尚无已签署书面授权的企业级贸易数据集，禁止启用 `source_type=authorized_dataset` 与 `usage_authorized=true`）**

---

## 一、工作区与现有台账核查结果

| 数据来源 | 数据类型 | 书面授权状态 | 合规边界 |
|---|---|---|---|
| 外贸邦企业级海关记录（`docs/data-license-requests-2026-11-26.md`） | 企业级进出口记录 | **未取得书面合同**（待签约主体补全后申请） | 普通会员资格不可视作多租户 SaaS 再分发与存储许可；**禁止导入 `authorized_dataset`** |
| UN Comtrade / 官方汇总统计 | 国家/商品/年度汇总统计 | 仅限官方统计展示边界 | 严禁将汇总统计转换为虚假的企业级进口商/出口商 `TradeRecord` |
| QA 既有 `synthetic` 贸易批次（3 批，4 条记录） | 合成测试数据 | 仅限内部技术测试 | 严禁将 `synthetic` 伪装为 `authorized_dataset` |
| `docs/licenses/` 目录 | 开源软件许可（`semi-design-2.105.2.LICENSE`） | 非贸易数据许可 | 不构成贸易数据授权 |

---

## 二、解除 BLOCKED 所需授权要素（导入前必录）

获得合法授权后，每批正式导入必须登记：数据提供方、来源批次、授权合同引用（脱敏编号）、允许存储/分析/展示范围、有效期限与导出时间；未齐备前继续保持 `BLOCKED`。
