# Phase 2 — 第二轮实际浏览器设计审查

平台与主张同第一轮。证据：screenshots/round-2 中两页五尺寸双主题20张主矩阵截图，另有特殊偏好、文本放大与真实网关未登录截图。审查关注实际打开的桌面深色、390px浅色与320px深色样本；其余组合生成截图并运行溢出断言，未冒称逐像素人工验收。

## 第一轮问题关闭

- **What [High，已修复]**：长企业名受到行尾收藏按钮挤压。
- **Why**：`lists-and-tables.md › Content`：“Consider ways to preserve readability of text that might otherwise get clipped or truncated.”
- **Fix**：紧凑头部采用选择+名称两列，收藏下一行。390px与320px实图保留完整原名，未截断。

- **What [Medium，已修复]**：Overview主栏无业务意义的等高空白。
- **Why**：`layout.md › Visual hierarchy`：“Group related items to clearly express related information or functions.”
- **Fix**：主次栏自然高度，align-items:start。实际深色1440px可见主栏在内容后结束；右侧独立延伸。

- **What [High，已修复]**：AI结果初稿为JSON，费用语义混杂。
- **Why**：`generative-ai.md › Transparency`：“Set clear expectations about what your AI-powered feature can and can’t do.” 费用与推断应明确分开（费用具体方案为产品判断）。
- **Fix**：结构化显示分析摘要、费用估算、实际扣费未提供、缓存与分析时间；夹具验证¥0.003 CNY估算不被显示成扣费。真实供应商调用未执行。

## 第二轮发现与修订

- **What [Medium，已修复]**：320px分页中“第1页/3页”被挤成多行。
- **Why**：`layout.md › Visual hierarchy`：“Align elements to make them easier to scan.”
- **Fix**：≤400px页码置于分页按钮上一行；按钮保留44px最小触控高度。最终截图复查。

- **What [Critical，已关闭，最终49项测试通过]**：账户对话框新增退出按钮后，原生dialog连续Tab的边界出现一次焦点落到body。
- **Why**：`accessibility.md › Speech`：“Let people use the keyboard alone to navigate and interact with your app.”；这里的具体焦点循环方案为Web工程判断。临时视图不能让键盘用户丢失操作上下文。
- **Fix**：原生dialog保留modal/Esc行为，补充Tab/Shift+Tab首尾循环，只收集可见且未禁用控件；关闭恢复触发点。最终自动测试验证8次Tab后仍在dialog，Esc恢复触发按钮。

## 保留与范围

证据摘要是唯一视觉签名；没有地图、装饰图表、玻璃内容或大数字营销。正文、来源和独立审核维度保持可读。浅深由系统偏好控制，不新增主题规范。没有改变被冻结token。

受控设计评级为Good，已发现的Critical/High均关闭，最终49项测试通过。真实业务数据密度、人工读屏与登录后完整流程仍为验证限制，不可用受控设计审查替代。
