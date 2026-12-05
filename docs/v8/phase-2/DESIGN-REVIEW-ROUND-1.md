# Phase 2 — 第一轮实际浏览器设计审查

平台：Next.js Web / Edge；B2B 外贸与采购用户。主张：先看值得核验的企业，再展开商业依据。审查实际 round-1 截图，使用独立测试租户与企业夹具，不代表真实业务数据。

评级：Needs work。实际截图可验证布局和文字，运行断言可验证基础交互；不代表读屏器或线上性能已通过。

## Overview

- **What [Medium]**：1440px 主核验区域被右栏高度拉长，底部出现无业务作用的空白。
- **Why**：`layout.md › Visual hierarchy`：“Group related items to clearly express related information or functions.” 内容边界应表达任务，而非等高装饰。
- **Fix**：主次栏 `align-items:start`，保留 24px 间距，内容自然高度。第二轮复查。

## Discovery

- **What [High]**：390px 收藏按钮与企业名争用一行，长英文名称可读列宽不足。
- **Why**：`lists-and-tables.md › Content`：“Consider ways to preserve readability of text that might otherwise get clipped or truncated.” 企业名称是主要识别信息，应获得完整可读宽度。
- **Fix**：紧凑企业头部改为复选框 + 名称两列，收藏置于名称之后的独立行；不截断名称。第二轮复查。

- **What [High]**：AI 分析初稿直接输出 JSON，人民币估算、实际扣费与缓存状态不便辨认。
- **Why**：`generative-ai.md › Transparency`：“Clearly identify when and where you use AI.” 数值和推断需要明确语义；直接展示实现结构不利于决策（后半为产品判断）。
- **Fix**：改为结构化分析结果，单列实际扣费未提供、人民币估算、缓存命中、模型与分析时间；禁止将估算当作实际扣费。功能夹具复查，不发起真实付费任务。

## 保留

两主题采用冻结语义 token；内容不透明；依据展开与列表选择分离；不装饰地图或制造指标。证据原文仅来自后端允许展示的证据接口，过期时不显示。

## 额外功能核对

第一轮26项浏览器测试通过。真实只读接口探测6项均502，后端连通未通过。后来确认 follow-up-tasks 与 usage/current 有现成只读契约，补接；全组织业务活动汇总仍缺接口，不以前端逐企业请求伪造全组织活动。
