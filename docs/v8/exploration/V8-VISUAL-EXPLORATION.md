# GlobalLead AI V8 — 视觉探索、双方案对比、Apple HIG 实机审查与技术架构建议（V8-VISUAL-EXPLORATION）

> 日期：2026-12-05 · 工作区：`C:\Users\axgea\.codex\worktrees\globallead-v8\globallead` · 分支：`feature/globallead-v8-apple-redesign`

## 1. 两套设计方向全景对比

| 维度 | Direction A：Meridian Studio（精密情报工作台） | Direction B：Atlas Command（现代命令式情报引擎） |
| :--- | :--- | :--- |
| **品牌气质** | 精密海事与国际贸易桌面工具（Porcelain & Pacific Cobalt / Obsidian Harbor） | 现代编辑式商业情报引擎（Mineral Ivory & Deep Indigo / Midnight Slate） |
| **导航与画布** | 可折叠左侧栏（236px → 68px）+ 悬浮 Liquid Glass 顶栏 | **零左侧栏**：单行悬浮 Liquid Glass 顶导 + `⌘K` 命令面板，100% 水平画布 |
| **首页重心** | 执行简报（快速检索条 + 3 指标卡 + 优先核验队列 + CRM/DeepSeek 侧栏） | **Command Hero 居中启动台**（产品输入为核心 + 4 格水平指标缎带 + 行动甲板） |
| **AI Lead Discovery** | **三栏主从分栏**：左 62% 5 列紧凑表 + 右 38% 粘性实时检视器 | **100% 全宽 7 列对比表** + 行内可展开三栏证据带 |
| **唯一标志性元素** | **Live Evidence Ledger**（右侧粘性实时四维合规矩阵 + 原文依据） | **Inline Evidence Ribbon**（行内展开三栏证据带，零遮挡、零弹窗） |
| **最适合的团队** | 习惯逐家深度核验官网证据、高频切换 10 类模块的专业情报研究员 | 习惯键盘/命令式检索、需要一次横向对比 7–8 列贸易与 HS 数据的外贸销售团队 |
| **交互原型入口** | `docs/v8/exploration/prototypes/direction-a/index.html` | `docs/v8/exploration/prototypes/direction-b/index.html` |

---

## 2. Apple Design Skill 实机浏览器审查（Design Improvement Mode · What / Why / Fix）

本轮严格加载并执行 `C:\Users\axgea\.codex\skills\apple-design\SKILL.md`，实际精读并引用 `design-principles.md`、`accessibility.md`、`color.md`、`typography.md`、`layout.md`、`dark-mode.md`、`branding.md`、`lists-and-tables.md`、`searching.md`、`generative-ai.md`、`sidebars.md`、`motion.md`、`liquid-glass.md` 及 `cross-platform.md`。

在 Microsoft Edge（Chromium `1440×960 @2x`）对两套原型完成真实截图后，执行 **What / Why / Fix** 审查并已完成首轮视觉修复与重拍：

### 发现 1（Critical → 已修复）：Direction A 侧边栏与顶栏切换出现多高亮及过渡截帧发暗
- **What**：首拍 `direction-a-discovery-light.png` 中，侧边栏 `AI 智能获客`、`全球企业库`、`企业商业画像` 三项因共用 `data-view="discovery"` 同时呈现选中态；同时顶栏分段切换按钮因 CSS color 过渡在截帧瞬间文字对比度不足。
- **Why**：`design-principles.md › Familiarity`（“Keep visuals and interactions consistent”）与 `accessibility.md › Vision`（“Strive to meet color contrast minimum standards”，常规文字 ≥ 4.5:1）；同一导航层级仅允许唯一 `aria-current="page"`。
- **Fix**：在 `direction-a/index.html` 与 `app.js` 中为每个侧栏项引入独立 `data-nav` 键，确保全导航仅唯一一项高亮并设置 `aria-current="page"`；移除高频切换控件上的延迟 color transition，切换瞬时清晰（0ms）。

### 发现 2（High → 已修复）：Direction B 顶导 `aria-current` 状态未随视图同步清除
- **What**：首拍 `direction-b-discovery-light.png` 中，切换到 `AI 智能获客` 后，`情报总览` 仍保留了残留的强调态文字。
- **Why**：`sidebars.md` / `layout.md › Visual hierarchy` 要求当前位置信号唯一且准确，避免双焦点误导用户当前所处模块。
- **Fix**：在 `direction-b/app.js` 中统一同步 `.active` 与 `aria-current="page"`，切换时显式移除非当前页标签的 `aria-current`。

### 发现 3（Medium → 已修复）：Discovery 页面同时出现 3 个实心主强调按钮
- **What**：两套方案首拍的 Discovery 视图中，“DeepSeek 深度分析”“检索企业”“人工复核后入 CRM”均使用了实心 `accent` 填充按钮。
- **Why**：`liquid-glass.md › Color budget`（引用 `buttons.md`）：“keep prominent buttons to one or two per view, never a row of them”；`branding.md › Best practices`：“Apply your app’s accent color judiciously”。
- **Fix**：将筛选栏中的“检索企业”调整为清晰的次级描边按钮（`btn-secondary`），整页实心主按钮严格控制在 1–2 个核心转化动作。

### Liquid Glass 克制核查（通过）
- 两套方案均严格遵守 `liquid-glass.md › Review checklist`：**仅顶部 1 条悬浮导航/工具栏**采用 Regular Liquid Glass（`blur(24px) saturate(1.4)` + 半透明填充 + 1px 细边）；所有数据表格、KPI 卡片、四维合规矩阵、CompanyEvidence 原文块 100% 不透明；并内置 `@media (prefers-reduced-transparency: reduce)` 与 `(prefers-contrast: more)` 全不透明降级。

---

## 3. 前端技术架构建议（零改动现有后端 / V7.2）

确认选定方向后，建议在既有独立 `apps/web-v8`（Next.js 16 + React 19 + TypeScript 5.9 + Tailwind CSS 4）基础上采用以下架构升级：

1. **Design Token 分层架构（CSS Custom Properties + Tailwind v4 `@theme`）**：
   - 将语义 Token（`--canvas / --surface / --ink / --secondary / --accent / --positive / --caution / --danger`）沉淀为独立 `styles/tokens.css`，严格通过 `prefers-color-scheme`、`prefers-contrast: more`、`prefers-reduced-transparency`、`prefers-reduced-motion` 与 `forced-colors` 媒体查询驱动，**不在业务组件内写死任何 hex**。
2. **数据层与安全代理（100% 复用现有同源 `/api/v1` 代理）**：
   - 保持 `HttpOnly Cookie`、`x-globallead-request: 1`、`no-store` 与固定 HTTPS 网关配置，浏览器绝不持有网关或 DeepSeek 密钥。
   - 列表状态（`q / country / industry / domain / favorites / identity_status / page`）与服务端 25 条/页分页严格对齐；详情与 `website-evidence` 按点击懒加载并带租户隔离缓存键，切换租户时自动清空内存缓存。
3. **重型模块按需分包**：
   - 后续十类页面中的海关趋势图与供应链关系图（≤50 节点/100 边初始预算，手动扩展上限 200/400）采用 `next/dynamic({ ssr: false })` 懒加载，确保 Overview 与 AI Lead Discovery 首屏 LCP ≤ 2.5s、INP ≤ 200ms、CLS ≤ 0.1。
4. **自动化无障碍与视觉回归门禁**：
   - 复用 `apps/web-v8` 既有 Playwright 套件，在 1440 / 1280 / 768 / 390 / 320 五档宽度与浅/深双主题下自动回归键盘操作、200% 缩放与实机截图对比。

---

## 4. 真实浏览器截图清单（Microsoft Edge `1440×960 @2x`）

- Direction A 首页（浅色）：`docs/v8/exploration/screenshots/direction-a-overview-light.png`
- Direction A AI 智能获客（浅色）：`docs/v8/exploration/screenshots/direction-a-discovery-light.png`
- Direction A AI 智能获客（深色）：`docs/v8/exploration/screenshots/direction-a-discovery-dark.png`
- Direction B 首页（浅色）：`docs/v8/exploration/screenshots/direction-b-overview-light.png`
- Direction B AI 智能获客（浅色）：`docs/v8/exploration/screenshots/direction-b-discovery-light.png`
- Direction B AI 智能获客（深色）：`docs/v8/exploration/screenshots/direction-b-discovery-dark.png`

---

## 5. V2 旗舰升级版探索（Apple 空间层次 × Stripe × Linear × Raycast）

根据您的进一步反馈（要求更强的空间层次与 Apple 质感、更有冲击力的全球商业情报视觉语言，并直接对标 **Apple 原生 / Stripe / Linear / Raycast** 及 GitHub 一线大厂开源 UI 生态），我们独立打造了两套 V2 旗舰原型：

### V2 旗舰双方案定位

| 维度 | V2-A：**Horizon Glass**（Apple Spatial × Stripe） | V2-B：**Vanguard**（Linear × Raycast Dark-First） |
| :--- | :--- | :--- |
| **视觉标杆** | macOS Tahoe / Apple Stocks / Stripe Dashboard | Linear / Raycast / Vercel / Bloomberg |
| **空间层次** | 柔和日光/海港径向环境光 + **圆角悬浮 Liquid Glass 侧边栏与胶囊顶栏**（内高光边缘 + 28px 模糊）+ 100% 不透明多层微阴影数据卡片 | **深色优先（Obsidian `#090A0F`）** + 顶部径向微光聚光灯 + 1px 镜面高光卡片边框 + **底部居中悬浮玻璃批量操作坞** |
| **商业情报可视化** | 3 张 Stripe/Tremor 级趋势折线 KPI 卡 + 演示样本区域走廊柱状图（显式标注样本分母，绝不虚构全球覆盖率） | Raycast 发光命令启动栏 + **四维证据治理漏斗条**（身份 → 许可 → 审核 → DeepSeek 缓存） |
| **交互原型** | `docs/v8/exploration/prototypes/direction-a-v2/index.html` | `docs/v8/exploration/prototypes/direction-b-v2/index.html` |

### 对标 GitHub 一线开源 UI 生态（正式编码推荐技术栈）

经调研 GitHub 当前高星一线 SaaS 生态，正式开发 `apps/web-v8` 建议组合以下开源基础设施（全部兼容 Next.js 16 + React 19 + Tailwind CSS v4，不锁定闭源主题）：

1. **组件底座（源码所有权）**：**shadcn/ui** (`shadcn-ui/ui`) + **Radix UI** / **Base UI** (`mui/base-ui`) —— Linear / Vercel 同款极简精致质感，完整继承无障碍焦点、键盘与 Dialog 协议。
2. **高密度 B2B 数据表**：**TanStack Table v8** (`TanStack/table`) —— 无头表格引擎，完美承载服务端 25 条/页分页、列宽控制、行展开证据带与当前页勾选。
3. **命令式全局入口**：**cmdk** (`pacocoursey/cmdk`) —— Linear / Raycast 同款极速 `⌘K` 命令面板。
4. **商业情报与贸易遥测图表**：**Tremor** (`tremorlabs/tremor`，Vercel 生态) —— Stripe 风格 KPI 卡片、Sparkline 趋势线、区域走廊对比条。
5. **克制物理动效**：**Motion** (`motiondivision/motion`) —— 仅用于证据展开与浮层微交互，严格绑定 `prefers-reduced-motion`。

### V2 实机浏览器截图清单（Microsoft Edge `1440×960 @2x`）

- V2-A Horizon Glass：[情报驾驶舱（浅色）](screenshots/v2-a-overview-light.png) · [AI 智能获客（浅色）](screenshots/v2-a-discovery-light.png) · [AI 智能获客（深色）](screenshots/v2-a-discovery-dark.png)
- V2-B Vanguard：[情报总览（深色优先）](screenshots/v2-b-overview-dark.png) · [AI 智能获客（深色）](screenshots/v2-b-discovery-dark.png) · [AI 智能获客（浅色）](screenshots/v2-b-discovery-light.png)

---

## 6. Horizon Glass（V2-A）四套色彩方案对比（已实算 WCAG AA/AAA）

在您选定 **Horizon Glass（V2-A：Apple Spatial × Stripe）** 布局架构后，新增以下 4 套独立配色方案（源码见 `prototypes/direction-a-v2/palettes.css`，打开 `prototypes/direction-a-v2/index.html` 可通过顶栏 4 色圆点实时切换）：

| 方案 | 品牌气质与对标 | 浅色（Canvas / Surface / Accent） | 深色（Canvas / Surface / Accent） | 主色对比度（浅 / 深） | 实机截图（浅 / 深） |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **方案 1：深海钴蓝 Pacific Cobalt** | Apple Pro × Stripe 经典商务、海事与全球贸易权威感 | `#EEF2F7` / `#FFFFFF` / `#0052CC` | `#080D17` / `#0F1623` / `#60A5FA` | `6.82:1` / `7.12:1` | `v2-a-discovery-light.png` / `v2-a-discovery-dark.png` |
| **方案 2：皇家靛紫 Royal Indigo** | Linear × Stripe 现代硅谷 AI 商业情报气质、锐利通透 | `#F1F2F8` / `#FFFFFF` / `#4338CA` | `#090A14` / `#111322` / `#8E9BFF` | `7.90:1` / `7.27:1` | `palette-2-indigo-light.png` / `palette-2-indigo-dark.png` |
| **方案 3：深翠绿 Deep Emerald** | 顶级资管 / 金融机构信任感、长时间调研低视觉疲劳 | `#F1F3EF` / `#FFFFFF` / `#0B6B50` | `#06110E` / `#0D1916` / `#34D399` | `6.50:1` / `9.35:1` | `palette-3-emerald-light.png` / `palette-3-emerald-dark.png` |
| **方案 4：石墨琥珀铜 Graphite Copper** | Dieter Rams × Apple Pro 工业极简奢华、中性底配单一铜色 | `#F3F3F5` / `#FFFFFF` / `#B2430E` | `#0B0B0E` / `#141418` / `#F59E56` | `5.67:1` / `8.67:1` | `palette-4-copper-light.png` / `palette-4-copper-dark.png` |

### Apple HIG 色彩语义备注（`color.md › Best practices`）
- **方案 1（深海钴蓝）**与**方案 2（皇家靛紫）**的主强调色与三种合规状态色（绿已确认 / 琥珀待审核 / 红阻断）色相完全分离，语义识别度最高。
- **方案 3（深翠绿）**与**方案 4（石墨琥珀铜）**若被选中，正式冻结 Token 时会将相近的状态色微调色相并强化几何图标区分，避免主动作色与状态色混用。
