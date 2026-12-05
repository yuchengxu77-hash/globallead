# Phase 2 — 无障碍检查

范围为 Web / Edge 受控浏览器测试，不宣称 WCAG 合规认证。

## 已实际验证

两页各5种分辨率、浅深主题共20个截图组合无页面横向溢出。两页、浅深主题的320px 200%根字号测试全部无页面横向溢出。Tab / Shift+Tab、Enter、Space、Esc、对话框焦点约束与恢复、2px外环+2px隔离带有自动化断言。搜索组合输入期间Enter不提交；使用合成 composition 事件验证逻辑。401/403/429/500有持久错误且保留搜索输入。不存在后台自动付费调用。

减少动态、更多对比、forced-colors 有浏览器模拟与截图；减少透明度通过CDP发送信号并验证原生对话框键盘流程。内容始终不透明，没有 backdrop-filter，故不依赖玻璃合成色。深色按系统偏好自动匹配，无独立主题开关。

## 代码与数值检查

使用原生button/input/select/dialog、label、h1、main/nav、aria-current、aria-expanded、aria-live与选中状态。图标按钮有可访问名称；列表复选框含企业名。无 outline:none。冻结的浅深语义色与对比度计算沿用 Phase1 contrast-results.json；正文ink/surface14.65/14.41，辅助文字6.26/8.29，accent7.29/9.87。焦点环2px、offset2px、surface隔离带2px；forced-colors改系统Highlight。

## 尚未验证

真实 Windows 中文输入法候选窗、NVDA+Edge 的朗读顺序/业务含义、VoiceOver、辅助硬件与真实OS偏好切换未执行；HTML语义与键盘断言不能替代人工读屏验收。浏览器200%页面缩放与仅根字号200%不同；本轮自动测试使用后者，不混称二者全部通过。减少透明度模拟不等同真实操作系统偏好兼容性认证。
