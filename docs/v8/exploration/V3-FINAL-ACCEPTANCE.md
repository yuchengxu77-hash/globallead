# GlobalLead AI V8 — V3 最终验收复核报告（V3-FINAL-ACCEPTANCE）

> 复核日期：2026-12-05 · 分支：`feature/globallead-v8-apple-redesign` · 品牌冻结：**Pacific Cobalt** · 架构冻结：**Atlas Command × Horizon Glass**（零固定左侧栏、桌面端 7 列表格 + 三栏 Inline Evidence Ribbon、移动端专用卡片流 + 纵向证据流）
> 隔离声明：本轮仅修复验收未通过项并补全实机证据，未重新设计、未开发正式业务页面、未修改后端、数据库或 V7.2。

## 1. 复核修复前后差异对照

| 复核问题 | 修复前状态（存在缺陷） | 修复后方案与实测证据 | 状态 |
| :--- | :--- | :--- | :---: |
| **1. `selection-dock` 遮挡正文** | 使用 `position: fixed; bottom: 14px` 悬浮覆盖在卡片与证据带上方；`320px` 下折叠摘要折成两行 | 重构为 Flex App-Shell（`100dvh`）：`<main>` 独立纵向滚动（`flex: 1; overflow-y: auto`），底部 `#dock-slot` 位于 `<main>` 下方独立占位并含 `env(safe-area-inset-bottom, 0px)`；`≤420px` 折叠态精简为单行 `已选 3 家 · 展开操作 ▴`（实测高 `32px`）。5 档视口 × 折叠/展开（10/10）实测 `mainBottom < dockTop`，**0px 遮挡** | **PASS** |
| **2. `imeSafe` 未通过** | 前一轮单线程服务超时且仅模拟 `isComposing` 属性，返回 `false` | 改为真实监听 `compositionstart` / `compositionend` 与输入框 `Enter` 守卫。实测中文输入法组合中按 `Enter` **不提交**（`imeBlockedSubmit: true`），确认候选词“汽车座椅骨架”后按 `Enter` 正常提交跳转（`imeConfirmedSubmit: true`） | **PASS** |
| **3. `chordNav` 未通过** | 前一轮返回 `false`，且未分别覆盖 Mac `⌘K` 与 Win/Linux `Ctrl+K` | 实测 Mac `Command+K`（`metaKey: true` → `macCmdK: true`）、Win/Linux `Ctrl+K`（`ctrlKey: true` → `winCtrlK: true`）均正常打开 `#cmd-dialog`；`G → O`（`chordGO: true`）与 `G → D`（`chordGD: true`）连按跳转全部通过 | **PASS** |
| **4. `aiCostClear` 未通过** | 前一轮返回 `false` | 实测页面与 `#ai-dialog` 完整区分并准确统计四类费用：`本次复用缓存 ¥0` + `历史分析 ¥0.04 CNY`（`hasCached: true`）、`未调用 / 新调用以实际返回为准`（`hasNew: true`）、`已阻断（¥0）/ 缺已授权证据`（`hasBlocked: true`）及确认弹窗明细（`dlgBreakdown: true`） | **PASS** |
| **5. Overview 截图覆盖不全** | 仅有 `1440×900` Overview，缺少 `1280 / 768 / 390 / 320` | 已补齐全部 5 档视口 × 浅/深双主题 Overview 与 Discovery 截图，并补充 `768 / 390 / 320` 底部操作栏展开态截图，报告与磁盘文件 100% 一致 | **PASS** |

---

## 2. 自动化实测结果（与 `acceptance-metrics.json` 一致，零伪造）

原始实测数据：[acceptance-metrics.json](screenshots/v3-final/acceptance-metrics.json)

### 2.1 DOM 横向溢出测试（Edge CDP `Emulation.setDeviceMetricsOverride`）
- 覆盖范围：`5 视口 (1440×900, 1280×800, 768×1024, 390×844, 320×800) × 2 页面 (Overview, Discovery) × 2 主题 (Light, Dark)` = **20 / 20 PASS**，全部满足 `scrollWidth === innerWidth` 且 `<main>` 无横向溢出。

### 2.2 底部操作栏零遮挡几何测试（折叠态 + 展开态）
| 视口 | 折叠态 `mainBottom / dockTop` | 折叠摘要行高 | 展开态 `mainBottom / dockTop` | 结论 |
| :--- | :---: | :---: | :---: | :---: |
| `1440×900` | `826 / 834`（间距 8px） | `32px` | `773 / 781`（间距 8px） | **PASS** |
| `1280×800` | `726 / 734`（间距 8px） | `32px` | `673 / 681`（间距 8px） | **PASS** |
| `768×1024` | `952 / 960`（间距 8px） | `32px` | `899 / 907`（间距 8px） | **PASS** |
| `390×844` | `774 / 780`（间距 6px） | `32px` | `677 / 683`（间距 6px） | **PASS** |
| `320×800` | `734 / 740`（间距 6px） | `32px` | `637 / 643`（间距 6px） | **PASS** |

### 2.3 真实交互测试（区别于 DOM 溢出测试）
- `imeSafe`：`imeBlockedSubmit: true` + `imeConfirmedSubmit: true` → **PASS**
- `chordNav`：`macCmdK: true` + `winCtrlK: true` + `chordGO: true` + `chordGD: true` → **PASS**
- `aiCostClear`：`hasCached: true` + `hasNew: true` + `hasBlocked: true` + `dlgBreakdown: true` → **PASS**

---

## 3. 完整实机截图覆盖清单（`screenshots/v3-final/`）

| 视口 | Overview（浅 / 深） | Discovery 折叠/默认（浅 / 深） | Discovery 操作栏展开态 |
| :--- | :--- | :--- | :--- |
| `1440×900` | `v3-1440-overview-light.png` / `v3-1440-overview-dark.png` | `v3-1440-discovery-light.png` / `v3-1440-discovery-dark.png` | 已含于默认桌面截图 |
| `1280×800` | `v3-1280-overview-light.png` / `v3-1280-overview-dark.png` | `v3-1280-discovery-light.png` / `v3-1280-discovery-dark.png` | 已含于默认桌面截图 |
| `768×1024` | `v3-768-overview-light.png` / `v3-768-overview-dark.png` | `v3-768-discovery-light.png` / `v3-768-discovery-dark.png` | `v3-768-discovery-expanded-light.png` |
| `390×844` | `v3-390-overview-light.png` / `v3-390-overview-dark.png` | `v3-390-discovery-light.png` / `v3-390-discovery-dark.png` | `v3-390-discovery-expanded-light.png` |
| `320×800` | `v3-320-overview-light.png` / `v3-320-overview-dark.png` | `v3-320-discovery-light.png` / `v3-320-discovery-dark.png` | `v3-320-discovery-expanded-light.png` |

- 原型入口：[v3-flagship/index.html](prototypes/v3-flagship/index.html)

> 本轮复核全部缺陷已关闭并具备真实测试证据，现停止修改，等待您的最终签收。
