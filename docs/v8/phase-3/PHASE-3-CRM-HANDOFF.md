# GlobalLead AI V8 — Phase 3 CRM 交付与交接说明（Handoff）

- **任务编号**：`GL-V8-P3-CRM-001`
- **日期**：`2026-12-07`
- **分支**：`feature/globallead-v8-apple-redesign`
- **QA 部署环境**：`globallead-mvp`（`i-bp15s1ulwuehxyr6x9q0` / `https://47.114.117.145`）

---

## 一、已完成交付与实境部署摘要

1. **部署前备份与回滚保障**：
   - 数据库（`postgres.dump` 3.9 MB）与 `compose.yaml`、`.env`、`infra/`、`public-edge/` 已备份至 `/opt/globallead-mvp-backups/v8-crm-20261207-predeploy/`。
   - 通过独立 override `/opt/globallead-mvp/infra/mvp-v8-crm-qa.compose.yaml` 仅将 `globallead-mvp-web-1` 切换至 `globallead-mvp-web:v8-crm-qa`，保留既有 `globallead-mvp-api:v72-knowledge-qa`、数据库、2.76M DuckDB、旧镜像 `globallead-mvp-web:v72-knowledge-qa` 及旧业务服务器不受影响。
2. **CRM 六大模块与跨工作台联动**：
   - 全部新增/重构前端文件严格控制在 **≤ 200 行**（最大 199 行），涵盖 CRM 总览、客户企业、联系人管理、规则开发信中心（¥0/不发信）、跟进任务中心、活动时间线以及 Company Profile `/companies/{uuid}` 深度联动。
3. **真实 QA 服务器端到端验证（全部 PASS）**：
   - 经真实 `globallead-mvp-web-1` → `globallead-mvp-api-1` → PostgreSQL 实测通过：所有 V8 页面 `200`、未登录 `401`、企业 CRUD、联系人核验/偏好/退出禁止联系（`suppressed`）/版本冲突 `409`、模板多版本与复制、规则开发信预览与审核流（含已批准修改回退 `needs_review`）、跟进任务动态逾期/完成/取消、活动时间线（17 条真实系统与 `manual` 事件）。
4. **视觉与响应式验证**：
   - Playwright 5 视口 × Light/Dark 10 组零横向溢出 PASS，10 张截图归档至 `docs/v8/phase-3/screenshots/`。

## 二、后续路线与边界保持

- 正式授权贸易数据接入任务保持独立 `BLOCKED` 状态。
- 已具备全部条件进入下一阶段 `GL-V8-P3-PRODUCT-001`（智能产品匹配中心）。
