# MVP 真实端到端 QA 报告

日期：2026-12-11（北京时间） · 发布：`gl-v8-mvp-release-001-rc1`

## 方法

使用本机 Microsoft Edge/Playwright，通过真实 HTTPS 网关、已部署 V8 BFF、现有 API 与真实 PostgreSQL 执行；没有拦截或 Mock 业务 API。测试凭据从既有秘密存储读取，不写入日志。

## 发布后结果

- 真实浏览器检查 13 项通过：HTTPS 页面、未登录 401、管理员登录、Discovery/Database/Trade/Supply Chain/CRM 页面、真实业务接口、原导航保留、390px CRM 零横向溢出、零页面运行时异常。
- 业务专项 7 项通过：既有企业回读与画像、受控操作员联系人持久化、英文规则开发信提交审核及批准、真实浏览器创建跟进任务、第二租户指定资源拒绝、真实历史 AI 结果读取、模型与发信无增长。
- 联系人是内部受控操作员验收记录，未冒充真实客户授权联系人。开发信使用真实已有企业，但内容明确用于验收，未发送。
- 新建联系人及开发信已归档并保留审计。跟进验收任务保留在 QA，任务 ID `f852422f-c2b0-4503-9d75-058a9758a0e3`。
- 第二租户访问目标企业、联系人、草稿、任务详情均返回 404；仅证明这些资源和路径。
- 历史 AI assessment：`3d21477f-5952-493b-9dfe-2763534c388b`。本轮为历史读取，不等同新的 AI 到 CRM 全链路通过。
- 模型计数 `20 → 20`，搜索调用计数 `147 → 147`；真实发信 `live_enabled=false`。

## 验收限制

未执行新的获准 AI 请求、CRM 首次审核入库和 Discovery 连续业务链；未完成邀请生命周期、所有成员权限负例、完整证据生命周期或并发压力验收。这些项目保持未验证，不因本轮各专项通过而自动关闭。

首轮测试脚本曾使用错误按钮名称、未区分重复按钮和等待不足；修正测试定位后在部署版本复验通过，未为适配测试修改产品代码。

## 可复核证据

- [浏览器结果](mvp-evidence/browser-results.json)
- [真实业务结果](mvp-evidence/business-results.json)
- [安全结果](mvp-evidence/security-results.json)
- [真实 CRM 手机截图](mvp-evidence/crm-mobile.png)
- [企业画像](mvp-evidence/real-company-profile.png)
- [真实跟进任务](mvp-evidence/real-followup-task.png)

复验脚本：`mvp-browser-qa.cjs`、`mvp-business-qa.cjs`、`mvp-security-qa.cjs`。业务脚本会写入受控 QA 记录，不应对生产运行。
