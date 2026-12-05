# GLOBALLEAD AI V8 DESIGN SYSTEM

> 版本：2.0（基于已验收 V3-FINAL-ACCEPTANCE 正式冻结）· 日期：2026-12-05 · 分支：`feature/globallead-v8-apple-redesign`

## 1. 视觉基准与设计优先级

- **最高优先级**：Apple Design Skill（`C:/Users/axgea/.codex/skills/apple-design/SKILL.md`）原则、无障碍与工艺标准。
- **架构范式**：**Atlas Command × Horizon Glass** — 全宽命令式工作空间（零固定左侧栏）+ Apple Spatial 环境微光与浮动玻璃命令坞 + 100% 不透明多层阴影数据卡片。
- **正式品牌色**：**Pacific Cobalt（深海钴蓝）**，默认浅色主题，支持用户切换深色主题。
- **文案原则（去解释化）**：面向商业用户的国际一线 SaaS 简洁文案。**禁止**在生产界面堆砌 API 路径、工程术语或冗长免责声明；用清晰字段、状态徽章与克制短标签替代。

## 2. 信息架构与导航

- **单行悬浮 Liquid Glass 顶部命令坞（56px）**：左侧品牌标识 + 一级导航（`情报总览` / `AI 智能获客` / `企业库` / `海关与供应链` / `CRM`），右侧全局命令检索入口（`⌘K` / `Ctrl+K`）、主题切换与账户入口。
- **零固定左侧栏**：100% 释放水平宽度给 7 列企业对比表与行内证据带。
- **`<900px` 响应式导航**：自动收起顶部标签至原生 `<dialog>` 导航抽屉，保留紧凑 `⌘K`、主题切换与菜单按钮。
- **全局快捷键（IME 安全）**：`⌘K` / `Ctrl+K` 打开命令面板，`Esc` 关闭，`G → O` 跳转情报总览，`G → D` 跳转 AI 智能获客；输入法组合期（`compositionstart` / `isComposing`）自动屏蔽。

## 3. 色彩体系（Pacific Cobalt · WCAG AA/AAA 实算）

| 语义角色 | 浅色（默认） | 深色 | 对比度（浅 / 深） | 用途 |
| :--- | :--- | :--- | :---: | :--- |
| `canvas` | `#EEF2F7` | `#080D17` | `16.4:1` / `17.3:1` | 页面底色 + 顶部微弱环境光 |
| `surface` | `#FFFFFF` | `#0F1623` | `17.85:1` / `16.53:1` | 不透明卡片、表格、证据块 |
| `surface-2` | `#F7F9FC` | `#151F30` | — | 表头、次级承托、悬浮态 |
| `selected` | `#E8F1FD` | `#182942` | `15.1:1` / `13.2:1` | 选中行、激活态底色 |
| `ink` | `#0F172A` | `#F1F5F9` | `17.85:1` / `16.53:1` | 主标题、主数值、正文 |
| `secondary` | `#475569` | `#94A3B8` | `7.58:1` / `7.06:1` | 表头、辅助信息 |
| `accent` | `#0052CC` | `#60A5FA` | `6.82:1` / `7.12:1` | 主按钮、选中标识、焦点环 |
| `on-accent` | `#FFFFFF` | `#08101D` | `6.82:1` / `7.49:1` | 主按钮文字 |
| `positive` | `#116B45` | `#4ADE9E` | `6.5:1` / `9.6:1` | 已确认、已授权、审核通过 |
| `caution` | `#8A4F00` | `#F5BF5B` | `6.2:1` / `10.1:1` | 待核验、待审核 |
| `danger` | `#B4232C` | `#FF8E97` | `6.5:1` / `8.0:1` | 已过期、阻断、错误 |

## 4. 排版、材料与空间结构

- **字体栈**：`-apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "PingFang SC", "Segoe UI", sans-serif`；HS Code、费用与 ID 使用等宽字体并开启 `tabular-nums`。
- **App-Shell 视口结构（零遮挡）**：外层 `100dvh` 纵向 Flex：顶部悬浮玻璃坞（`flex-shrink: 0`）+ 中部 `<main>` 独立滚动区（`flex: 1; overflow-y: auto`）+ 底部专属 `#dock-slot`（含 `env(safe-area-inset-bottom, 0px)`），确保底部批量操作栏在折叠与展开态均**零遮挡正文**。
- **Liquid Glass 纪律**：仅用于顶部命令坞与底部操作坞（`blur(28px) saturate(1.6)` + 1px 顶边高光）；`prefers-reduced-transparency: reduce` 与 `prefers-contrast: more` 自动回退 100% 不透明实色。所有表格、卡片、证据区始终 100% 不透明。

## 5. 核心标志性元素：Inline Evidence Ribbon（行内三栏证据带）

点击任意企业行即在正下方无遮挡展开三栏结构化证据带（`<900px` 切换为专用企业卡片 + 纵向三段展开）：
1. **四维独立合规门禁**：企业身份 / 官网许可 / 人工审核 / 保留期限各自独立呈现，绝不合并为单一绿勾。
2. **CompanyEvidence 原始证据**：可复制原文片段、来源 URL、精确 `source_locator`、抓取时间与保留期限；到期自动隐藏原文仅留审计元数据。
3. **DeepSeek 商业判断与 CRM 门禁**：显式呈现 AI 结论与审核状态；审核通过后方可执行入 CRM 推进。

## 6. 业务边界与 AI 费用透明规范

- **免费检索与付费 AI 严格分离**：目录检索（`/catalog/companies`，25 条/页）与规则匹配（`/catalog/match`）不调用付费大模型；DeepSeek 分析（`/catalog/analyze-list`，上限 20 家）必须由用户手动勾选并二次确认。
- **四维无歧义费用显示**：明确区分「本次复用缓存 ¥0（另标历史分析费用）」「未调用（以实际返回为准）」「已阻断（¥0 · 缺已授权证据）」；超时后仅查询既有结果，禁止自动重提。
- **真实数据优先**：正式页面仅展示同源 `/api/v1` 返回数据，无数据时以诚实空状态或 `—` 呈现，绝不使用演示数据兜底。
