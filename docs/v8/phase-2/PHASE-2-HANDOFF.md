# GlobalLead AI V8 — Phase 2 核心页面正式开发交接（PHASE-2-HANDOFF）

> 日期：2026-12-05 · 工作区：`C:\Users\axgea\.codex\worktrees\globallead-v8\globallead` · 分支：`feature/globallead-v8-apple-redesign`
> 基准架构：**Atlas Command × Horizon Glass** · 正式品牌色：**Pacific Cobalt** · 设计规范：[GLOBALLEAD-V8-DESIGN-SYSTEM.md](../design/GLOBALLEAD-V8-DESIGN-SYSTEM.md)（v2.0 正式冻结）

## 1. 本阶段正式完成内容

1. **全新可扩展前端架构（`apps/web-v8` · Next.js 16.4.6 / React 19.3.1 / TypeScript 5.9.3）**
   - **Design Tokens & 样式体系**：[app/globals.css](../../../apps/web-v8/app/globals.css) 完整落地 Pacific Cobalt 浅/深双主题、`100dvh` Flex App-Shell（底部 `#dock-slot` 与 `<main>` 零遮挡 + `safe-area-inset-bottom`）、Liquid Glass 顶部命令坞（含 `prefers-reduced-transparency` / `prefers-contrast: more` / `prefers-reduced-motion` 自动降级）。
   - **全局壳层与命令导航**：[components/AppShell.tsx](../../../apps/web-v8/components/AppShell.tsx) 实现零固定左侧栏、悬浮顶部导航、IME 安全的 `⌘K` / `Ctrl+K` 命令面板、`G → O` / `G → D` 连按导航、浅/深主题切换、移动端导航抽屉及真实 `/auth/login` / `/auth/logout` 账户弹窗。
   - **核心标志性组件**：[components/InlineEvidenceRibbon.tsx](../../../apps/web-v8/components/InlineEvidenceRibbon.tsx) 实现行内三栏结构化证据带（四维独立合规状态 / 原始商业证据与过期自动隐藏 / DeepSeek 分析与 CRM 门禁），按展开懒加载 `/catalog/companies/{id}` 与 `/search-jobs/{job}/candidates/{candidate}/website-evidence`。
2. **Overview（情报总览）正式重建**：[components/OverviewPage.tsx](../../../apps/web-v8/components/OverviewPage.tsx)
   - 命令式产品启动栏（支持回车与快捷词跳转检索）+ 4 张带趋势折线的实时 KPI 卡（对接 `/catalog/overview` 与 `/usage/current`）+ 优先核验队列（`/catalog/companies?identity_status=candidate`）+ 区域分布条（`overview.distributions.country`）+ CRM 待跟进任务（`/follow-up-tasks?status=todo&page_size=3`）。
   - 正式页面无任何演示数据兜底；未登录或数据缺失时如实展示登录提示或 `—`。
3. **AI Lead Discovery（AI 智能获客）正式重建**：[components/DiscoveryPage.tsx](../../../apps/web-v8/components/DiscoveryPage.tsx)
   - 对接真实 `GET /catalog/companies`（服务端 25 条/页分页、`q / country / industry / domain / identity_status / favorites` 筛选、租户隔离会话恢复）。
   - 桌面端（`≥900px`）保留 100% 全宽 7 列表格 + 行内三栏证据带；平板与手机端（`<900px`）自动切换专用企业卡片流 + 纵向证据展开。
   - 对接真实免费规则匹配（`POST /catalog/match`）、单企业收藏（`PUT /catalog/companies/{id}/favorite`）、非遮挡可折叠底部批量操作栏及 DeepSeek 显式二次确认（`POST /catalog/analyze-list`，上限 20 家，105s 超时保护 + `GET /search-jobs/.../analysis` 既有结果恢复，绝不自动重提）。
   - 四维无歧义 AI 费用显示：`本次复用缓存 ¥0`（另行标示 `历史分析 ¥0.04 CNY`）/ `未调用（以实际返回为准）` / `已阻断（¥0）`。
4. **商业文案去解释化精简**：全面移除原型中的技术说明、API 路径、工程术语与冗长防御性文本，保留清晰简洁的一线 SaaS 商业文案。
5. **同源安全代理保持**：[app/api/v1/[...path]/route.ts](apps/web-v8/app/api/v1/%5B...path%5D/route.ts) 保持原样，保留 HttpOnly Cookie、`x-globallead-request`、`no-store`、固定 HTTPS 网关与服务端秘密文件策略。

## 2. 真实构建、测试与 Apple Design Skill 视觉审查

- **TypeScript 校验**：`tsc --noEmit` 退出 `0`（0 错误）。
- **Next.js 生产构建**：`next build --webpack` 退出 `0`（`/`、`/discovery`、`/api/v1/[...path]` 全部构建通过）。
- **Playwright 真实浏览器业务测试**：[tests/v8-v3-prod.spec.ts](../../../apps/web-v8/tests/v8-v3-prod.spec.ts) 针对本地 `127.0.0.1:3008` 生产服务运行并通过（日志：[docs/v8/phase-2/v3-prod-test.log](v3-prod-test.log)），验证：
  - Overview 浅/深双主题渲染与真实 API 字段呈现
  - 产品检索跳转 Discovery 且零误触付费 AI（`analyzeCalls === 0`）
  - 免费规则匹配（`/catalog/match`）回填主营产品与 HS 候选
  - 点击行展开 Inline Evidence Ribbon 并读取 `website-evidence`
  - 底部 `#selection-dock` 零遮挡断言（`mainRect.bottom <= dockRect.top + 1`）
  - 显式确认 DeepSeek 后渲染 `本次复用缓存 ¥0` 与 `历史分析 ¥0.04 CNY`
  - `1440×900`、`1280×800`、`768×1024`、`390×844`、`320×800` 五档视口 0px 横向溢出
- **Apple Design Skill 实机审查修复**：首拍 `390px / 320px` 发现顶栏 4 枚按钮略挤占品牌文字，已通过 `≤480px` 紧凑 36px 图标胶囊修复并重测通过。

## 3. 生产实机截图（`docs/v8/phase-2/screenshots/v3-prod/`）

- Overview：`prod-1440-overview-light.png` / `prod-1440-overview-dark.png`
- Discovery：`prod-1440-discovery-light.png` / `prod-1440-discovery-dark.png` / `prod-1280-discovery-light.png` / `prod-768-discovery-light.png` / `prod-390-discovery-light.png` / `prod-320-discovery-light.png`

## 4. 本地运行与真实联调说明

```powershell
Set-Location 'C:\Users\axgea\.codex\worktrees\globallead-v8\globallead\apps\web-v8'
$node = 'G:\ds\resources\runtime\primary-runtime\dependencies\node\bin\node.exe'
& $node .\node_modules\next\dist\bin\next start -p 3008 -H 127.0.0.1
```

> 说明：测试夹具仅存在于 `tests/v8-v3-prod.spec.ts` 中，生产代码零假数据；真实后端/QA 网关凭据请通过服务端环境变量或现有秘密文件注入，未修改 V7.2、后端、数据库、清洗引擎或采集引擎。
