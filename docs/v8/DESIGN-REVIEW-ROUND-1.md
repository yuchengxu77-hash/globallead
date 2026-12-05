# GlobalLead AI V8 — 第一轮设计审查

日期：2026-12-05。对象 DESIGN-D0.md。模式：Apple Design Skill Improvement Mode。评价：Critical issues（草案存在数值明确的对比度问题）。属于文档方案自评，没有运行时 UI。

## 参考集

本轮 10 篇：cross-platform.md；hig/design-principles.md、accessibility.md、layout.md、typography.md、color.md、branding.md、lists-and-tables.md、searching.md、generative-ai.md。按 Web 原则转译，不套用原生平台交互。引文路径均相对已安装 Skill 的 references/。

## R1-01 — Critical：辅助文本与深色按钮对比度

**What**：浅色辅助 #8A969D 对 #FFFFFF 为 3.03:1；深色按钮白字对 #80D2E5 为 1.71:1，均不足 4.5:1。

**Why**：accessibility.md › Vision：“Strive to meet color contrast minimum standards.” color.md › Best practices 要求 light/dark/increased contrast 都可用。

**Fix**：辅助改 #51636D（6.26:1），深色按钮字改 #0D151B（10.76:1）；不以降低整个控件透明度表示禁用。最终列出允许配对与实算记录。

## R1-02 — Critical：放大与触控缺少规则

**What**：固定行高和三栏可能裁切 200% 文本；36px 触控目标不符合本产品拟定的 44px 目标。

**Why**：accessibility.md › Vision：“Support larger text sizes.” layout.md › Adaptability：“Be prepared for text-size changes.” 原生 pt 不直接等同 CSS px。

**Fix**：改用 rem、最小高度及可增长行；触控和紧凑布局目标最小 44×44 CSS px；320 CSS px 内容宽度和 200% 文本放大为验收点。复杂数据表可局部横滚，主要阅读流不能横滚。

## R1-03 — High：证据、身份、许可和审核混为一体

**What**：绿色核验标记及 AI 评分可能被误读为可入 CRM；来源数量不能证明授权或公司身份。

**Why**：design-principles.md › Responsibility：“Be fully transparent about what your product does and why.” generative-ai.md › Best practices：“Keep people in control.” 状态细分来自项目业务约束，是本产品判断。

**Fix**：证据摘要分别展示来源/定位/时间/保留、身份状态、使用许可、人工审核、AI 推断；只有后端允许时才显示可执行入 CRM 操作。缺失状态写“未知”，不映射为通过。

## R1-04 — High：产品特征让位于通用地图

**What**：以全球地图占据主视觉，与普通商业数据面板难以区分；没有国家覆盖数据时还可能制造完整覆盖印象。

**Why**：branding.md › Best practices：“Ensure branding always defers to content.” design-principles.md › Purpose：“Keep focused.”

**Fix**：取消地图作为必需主视觉，Overview 以待处理情报和可追溯来源为中心。唯一标志性元素保留证据摘要；国家分布只有真实分母、范围和更新时间可得时才呈现。

## R1-05 — High：窄屏证据抽屉丢失任务上下文

**What**：没有焦点返回、关闭和 URL 状态规则；筛选和选中结果可能在进入画像后丢失。

**Why**：layout.md › Adaptability：“Keep functionality the same as size classes change”；design-principles.md › Flexibility：“Preserve a person’s context.”

**Fix**：宽度不足时证据改独立详情视图或原生语义 dialog，保留 query/page 和返回位置。dialog 关闭回触发元素；实体完整画像采用可直达 URL；键盘可完成筛选、分页、打开和返回。

## R1-06 — Medium：批量与模型重试语义不足

**What**：未说明跨页是否全选；超时重试可能引发重复 AI 费用；排序入口可能超出后端能力。

**Why**：generative-ai.md › Transparency：“Set clear expectations about what your AI-powered feature can and can’t do.” searching.md › Best practices：“Clearly display the current scope of a search.” 费用与 API 边界来自项目要求。

**Fix**：批量默认当前页明确 IDs；未获接口支持不得全量选择。排序只提供实际 API 支持项。AI 超时先查询任务/缓存；无恢复接口则告知结果未知，重新付费调用必须显式触发且不可伪称可取消服务端任务。

## 修订顺序

R1-01/02 → R1-03/05 → R1-04 → R1-06。以上全部纳入 D1 最终规范。下一轮重点检查双主题、玻璃降级、图表可访问性和组件状态矩阵。
