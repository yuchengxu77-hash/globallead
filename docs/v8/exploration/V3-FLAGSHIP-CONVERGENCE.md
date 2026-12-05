# GlobalLead AI V8 — V3 旗舰整合方案（V3-FLAGSHIP-CONVERGENCE）

> 日期：2026-12-05 · 分支：`feature/globallead-v8-apple-redesign` · 阶段：最终视觉整合与验收（未进入正式业务页面编码，未修改 V7.2 / 后端 / 数据库）

## 1. 收敛定位：Atlas Command × Horizon Glass

V3 旗舰原型将前期探索收敛为**单一统一方案**：
- **信息架构（方案 B 为主）**：全宽工作空间 + 单行悬浮 Liquid Glass 顶部命令坞 + `⌘K` 全局命令面板；**不引入固定左侧栏**，将 100% 水平视口留给高密度 B2B 企业对比表格与后续海关/供应链视图。
- **空间与卡片工艺（吸收 Horizon Glass）**：顶部微光环境层（ambient radial wash）+ 浮动玻璃坞内高光棱边（`blur(28px) saturate(1.6)` + 不透明降级）+ 100% 不透明多层微阴影数据卡片 + Stripe/Tremor 趋势折线 KPI 卡 + 企业首字母徽标 + 底部居中悬浮玻璃批量操作坞。
- **核心标志性元素**：**Inline Evidence Ribbon（行内三栏结构化证据带）**——点击任意企业行即在行下方无遮挡展开：`1. 四维独立合规门禁 | 2. 原始可追溯证据 CompanyEvidence | 3. DeepSeek 商业判断与 CRM 门禁`。

## 2. 本轮 4 项工程与交互问题修复清单

| 修复项 | 修复前问题 | V3 旗舰原型修复方案 |
| :--- | :--- | :--- |
| **1. 响应式适配** | 窄屏下多列表格易挤压或产生整页横滚 | `<1120px` KPI 与证据带平滑退化为 2 列/1 列；`<768px` 顶导隐藏冗余文字项，保留命令检索入口，非核心列通过 `.col-hide-sm` 隐藏并配合 `.table-scroll` 局部横滚，390px 实机验证无页面级溢出 |
| **2. 动态 `colSpan`** | 展开行硬编码 `colspan="8"`，窄屏隐藏列后会破坏对齐 | `getVisibleColCount()` 按实际媒体查询动态计算可见列数（桌面 `8` / 窄屏 `5`），并监听 `matchMedia("(max-width: 767px)")` 在视口变化时自动重算 |
| **3. 完整键盘快捷键** | 原型菜单标注了 `G O / G D` 但未实际绑定 | 实现 IME 安全（`e.isComposing` 保护且在输入框内自动跳过）的 `⌘K / Ctrl+K` 命令面板、`Esc` 关闭、`G → O` 跳转总览、`G → D` 跳转智能获客，且不抢占浏览器原生快捷键 |
| **4. 动态 AI 费用与门禁** | 静态文案容易被误读为“固定预估费用” | 实时按当前页勾选 IDs 动态拆分为 **复用缓存（¥0） / 待新调用（无可靠预估，以实际返回为准） / 缺证据自动阻断** 三类，点击触发前弹出原生 `<dialog>` 二次确认 |

## 3. 两套收敛品牌色对比（Pacific Cobalt vs Royal Indigo）

打开 [v3-flagship/index.html](prototypes/v3-flagship/index.html)，在顶部悬浮坞右侧点击 **「钴蓝 / 靛紫」** 与 **「浅色 / 深色」** 可实时对比：

| 品牌色 | 浅色（Canvas / Surface / Accent） | 深色（Canvas / Surface / Accent） | 主色对比度（浅 / 深） | 气质倾向 |
| :--- | :--- | :--- | :---: | :--- |
| **Pacific Cobalt（深海钴蓝）** | `#EEF2F7` / `#FFFFFF` / `#0052CC` | `#080D17` / `#0F1623` / `#60A5FA` | `6.82:1` / `7.12:1` | Apple Pro × Stripe 经典商务与全球贸易权威感 |
| **Royal Indigo（皇家靛紫）** | `#F1F2F8` / `#FFFFFF` / `#4338CA` | `#090A14` / `#111322` / `#8E9BFF` | `7.90:1` / `7.27:1` | Linear × Stripe 现代 AI 商业情报锐利通透感 |

## 4. 真实浏览器截图清单（Microsoft Edge `1440×960 @2x` & `390×844 @2x`）

- Pacific Cobalt：`v3-cobalt-overview-light.png` / `v3-cobalt-overview-dark.png` / `v3-cobalt-discovery-light.png` / `v3-cobalt-discovery-dark.png`
- Royal Indigo：`v3-indigo-discovery-light.png` / `v3-indigo-discovery-dark.png`
- 移动端响应式验证：`v3-mobile-discovery-light.png`
