# GlobalLead AI V8 — 第二轮设计审查

日期：2026-12-05。对象 DESIGN-D1.md（已保留修订前快照）；模式 Apple Design Skill Improvement Mode 的 Critique again。初始评价 Good：第一轮的明确对比度缺陷已修订，证据摘要已成为产品特征，仍需以下细化。审查对象是方案文字与token，不是已运行的界面。

## 参考集

12篇：cross-platform.md；hig/accessibility.md、layout.md、typography.md、color.md、materials.md、dark-mode.md、motion.md、charting-data.md、liquid-glass.md、generative-ai.md、lists-and-tables.md。基础与关键章节重新打开，专门检查第一轮修订及双主题/玻璃/图表边界。

## R2-01 — Medium：更多对比只写原则，缺少可落实映射

**What**：D1要求适配更多对比，但只明确玻璃变不透明，尚无secondary/control-border的具体高对比值。

**Why**：color.md › Best practices：“Make sure all your app’s colors work well in light, dark, and increased contrast contexts.” dark-mode.md › Best practices 要求组合测试深色、更多对比、减少透明度。

**Fix**：新增规范第16节：更多对比时secondary与重要边界统一提升到ink，装饰分隔线改control-border；强制颜色使用Canvas/CanvasText/Highlight等系统角色，不用品牌色覆盖系统。变更后适用默认surface时文字/重要边界至少14.41:1。

**关闭证据**：最终规范第16节列出映射、禁用态与forced-colors策略；contrast-results.json包含高对比pair。属于设计层关闭，实际浏览器仍需测量。

## R2-02 — Medium：accent焦点环紧邻accent按钮可能融为一体

**What**：D1建议accent环和surface间隔，但未规定按钮、选中背景及浮动层实际边界关系，可能产生不可见焦点。

**Why**：accessibility.md › Speech：“Let people use the keyboard alone to navigate and interact with your app.” color.md › Inclusive color：“Avoid relying solely on color…” 环宽与双色结构是本产品Web判断。

**Fix**：第16节固定2px外环+2px不透明surface隔离带，主按钮也执行；禁止outline:none。选中面accent环对比实算浅色6.28:1、深色7.34:1；滚动/sticky不能遮住焦点。forced-colors使用系统Highlight并保留outline。

**关闭证据**：焦点对surface、canvas、selected-surface计算均收录JSON，全部≥3:1；动态背景仍优先用不透明隔离带。

## R2-03 — Medium：大图有渐进加载意图但缺少可执行预算

**What**：D1保留“节点/边预算待补充”，后续容易一次绘制过多关系，亦可能误导用户把局部图当完整网络。

**Why**：charting-data.md › Best practices：“Keep a chart simple…” layout.md › Visual hierarchy：“Use progressive disclosure…” 数量限制是项目性能预算，不是Apple标准。

**Fix**：第17节初始局部图≤50节点/100边，手动扩展上限200节点/400边；移动默认列表。接口不支持局部加载时不全量下载，在图位显示待接入，仍可用既有分页列表。清楚标注“已显示/可得总数（如果已知）/时间/范围”。超预算保留筛选和分页，不硬截断后称完整。

**关闭证据**：最终规范第17节明确负载、回退、无障碍替代与计数规则；没有宣称实际性能达标。

## R2-04 — Low：再移除一项可有可无的显示

**What**：若证据摘要每行同时显示身份、授权、审核、保留四个标签，重复徽章会分散阅读主营产品的注意力。

**Why**：layout.md › Visual hierarchy：“Group related items…” lists-and-tables.md › Content：“Keep item text succinct…”

**Fix**：第18节折叠态仅显示最相关的一条事实、来源时间与一个当前阻断状态；其他独立维度进展开详情。当前阻断原因优先于高分，不能省略影响动作的关键警示。无需另加来源数量装饰徽章。

**关闭证据**：第18节明确折叠/展开字段、阻断优先级，所有维度仍保留。

## What works

保留六角色双主题和实算配对；保留有依据的企业内容作为视觉主体；业务事实与AI推断、审核与许可分别呈现；保留服务端分页和不支持项的诚实状态；使用原生Web语义而非仿原生系统外壳。

## 第一轮回归

R1-01：secondary6.26/8.29、按钮标签7.29/10.76通过数值门。R1-02：rem、min-height、44px触控与320px/200%要求已入规范。R1-03：独立状态维度和后端门禁保留。R1-04：取消必需地图主视觉。R1-05：查询/滚动/焦点恢复契约已明确。R1-06：当前页IDs、真实排序、付费重试语义已明确。均为文档层关闭，运行时回归留待Phase 2。

## 最终结论

本轮四项均已写入最终规范，第16–18节及正文相关处同步修订。文档方案最终评价 Good，没有已知未关闭Critical/High。保留唯一标志性“证据摘要”；移除每行来源数量装饰徽章。尚无页面，不能评价实际截图品质、实机可读性、键盘运行、读屏器和性能。

本轮到此停止；等待用户指示Phase 2，不生成Dashboard、Discovery或组件。
