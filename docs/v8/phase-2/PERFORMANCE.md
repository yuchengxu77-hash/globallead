# Phase 2 — 性能验证

## 环境与样本

Windows，本机Node24.22.3，pnpm11.25.0，Next16.4.6生产构建，Playwright/Edge无头模式。无CPU或网络节流；受控25条企业测试夹具。真实API另行计时，不能把夹具响应当真实后端速度。所有数字仅为单次本地实验，不是生产p75或达标认证。

## 实测

| 指标 | 本地样本值 | 限制 |
| --- | --- | --- |
| LCP | 144 ms | 本地受控内容，无真实网络与字体延迟 |
| 首次内容绘制 FCP | 144 ms | Paint Timing |
| 查询点击至25条结果可见 | 104 ms | 包含Playwright操作与等待，不是React commit耗时 |
| 交互延迟 / INP候选 | 24 ms | Event Timing已观测交互最大值；不是完整会话最终INP |
| CLS | 0 | 当前实验会话 LayoutShift entries |
| 真实网关只读请求 | 474–1808 ms | 全部401，无登录后查询结果；包含首次连接开销 |

详细数据：performance-results.json、real-api-results.json。API performance.measure 与绘制/列表等待分别记录。尚无可报告的正式生产INP；不能用24ms候选值声称全量用户INP达标。

## 实现约束

目录仅获取后端固定25条分页；从不下载全量企业库。产品规则匹配最多当前页25个明确ID，单次真实批量接口；AI最多20个ID。无图表、地图、图谱或重型分析依赖加载。没有后台自动DeepSeek调用。请求响应只保存在当前页面，搜索条件仅按当前账户+组织存入sessionStorage；未保存供应商密钥或企业证据原文。

## 待验证

真实登录后的API耗时、生产LCP/INP/CLS分位数、弱网/低端设备、真实25条长多语言数据、长任务和React提交性能。规范预算为LCP≤2.5s、INP≤200ms、CLS≤0.1，当前实验不足以宣布线上达标。
