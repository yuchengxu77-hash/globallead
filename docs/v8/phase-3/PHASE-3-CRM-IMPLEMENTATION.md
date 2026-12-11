# GlobalLead AI V8 — Phase 3 CRM 前端实现报告（Implementation）

- **任务编号**：`GL-V8-P3-CRM-001`
- **日期**：`2026-12-07`
- **开发分支**：`feature/globallead-v8-apple-redesign`
- **前端目录**：`apps/web-v8`
- **视觉体系**：Atlas Command × Horizon Glass · Pacific Cobalt · Apple Design Skill

---

## 一、模块化文件清单（全部严格 ≤ 200 行）

| 文件路径 | 行数 | 职责 |
|---|---:|---|
| `apps/web-v8/app/crm/page.tsx` | 10 | `/crm` 路由入口（Suspense 包裹 `CRMPage`） |
| `apps/web-v8/lib/crm-types.ts` | 137 | CRM 扩展类型、状态标签、8 项白名单变量、时区 ISO 转换 |
| `apps/web-v8/components/CRMPage.tsx` | 193 | CRM 主工作台（5 项真实 API KPI、全局搜索、快捷入口、5 模块切换） |
| `apps/web-v8/components/crm/CRMCompaniesTab.tsx` | 124 | 客户企业管理列表、联系人/待办计数、跳转 `/companies/{uuid}` |
| `apps/web-v8/components/crm/CRMContactsTab.tsx` | 179 | 联系人多维筛选（姓名/邮箱/企业/职位/核验/归档/分页） |
| `apps/web-v8/components/crm/CRMContactCreateForm.tsx` | 88 | 联系人新建表单（强制独立来源、采集用途与合法依据字段） |
| `apps/web-v8/components/crm/CRMContactDetailPanel.tsx` | 108 | 联系人详情、关联草稿/任务统计、联系偏好历史 |
| `apps/web-v8/components/crm/CRMContactAdminActions.tsx` | 135 | 管理员核验、联系偏好与退出、归档与匿名化（含影响范围提示） |
| `apps/web-v8/components/crm/CRMOutreachCenter.tsx` | 77 | 开发信中心子标签切换与 ¥0/不发信合规横幅 |
| `apps/web-v8/components/crm/CRMTemplatesPanel.tsx` | 188 | 英文模板新建、编辑、复制、归档与版本历史查看 |
| `apps/web-v8/components/crm/CRMOutreachGenerate.tsx` | 198 | 规则开发信生成与 `preview=true` 预览、最多 8 条授权证据勾选 |
| `apps/web-v8/components/crm/CRMOutreachDrafts.tsx` | 199 | 开发信双栏编辑器、审核流（提交/批准/退回/归档）与版本快照 |
| `apps/web-v8/components/crm/CRMTasksTab.tsx` | 192 | 销售跟进任务筛选（状态/企业/负责人/逾期/排序）、完成与取消 |
| `apps/web-v8/components/crm/CRMTaskCreateForm.tsx` | 115 | 跟进任务创建（带时区 ISO `due_at`、关联企业/联系人/草稿/负责人） |
| `apps/web-v8/components/crm/CRMTimelineTab.tsx` | 196 | 企业客户活动时间线（分页）与 `source_type=manual` 人工沟通记录 |
| `apps/web-v8/components/crm/CompanyProfileCrmSection.tsx` | 138 | 企业画像页 CRM 联动区（联系人、开发信、待跟进任务、活动时间线） |

## 二、与 V8 其他工作台联动实现

1. **Discovery → CRM**：复用 `DiscoveryPage.tsx` 既有 `POST /catalog/companies/{id}/crm` 审核入库流程；入库企业直接出现在 `/crm` 客户企业列表。
2. **Database → CRM**：保持未审核官网资料仅作为候选资料的边界，不自动写入正式 CRM 或正式证据。
3. **CRM → Company Profile**：点击 CRM 企业卡片以真实企业 UUID 跳转 `/companies/{id}`；修复 `CompanyProfilePage.tsx` 兼容 `GET /companies/{id}` 与 `GET /catalog/companies/{id}`，不再因仅查目录表而误报 404。
4. **Company Profile → CRM**：在 `CompanyProfilePage.tsx` 挂载 `CompanyProfileCrmSection`，按当前企业 UUID 加载联系人、开发信、跟进任务与活动时间线，并提供直达 `/crm?tab=...&company=...` 入口。
5. **Overview → CRM**：保留 `OverviewPage.tsx` 既有待跟进任务卡片跳转 `/crm?tab=tasks`，由 `CRMPage` 自动同步 URL 参数切至任务标签。
6. **AppShell 全局导航**：复用既有桌面导航、移动端抽屉、命令面板及 `G → C` 快捷键（已核对无快捷键冲突）。

## 三、数据安全与合规边界落实

- 所有写请求经 `lib/api.ts` 自动携带 `X-GlobalLead-Request: 1`；所有更新/状态流转均传 `version`，后端 409 冲突错误直出提示。
- 开发信生成强制 `ai_model: null`、`ai_thinking: false`、`ai_use_evidence: false`，仅调用免费规则生成器（¥0），无真实邮件发送按钮或接口调用。
- 已退出（`opted_out`）或禁止联系（`suppressed`）联系人在开发信生成联系人下拉中自动过滤。
