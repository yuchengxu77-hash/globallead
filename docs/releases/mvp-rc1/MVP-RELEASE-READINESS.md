# GlobalLead AI V8 MVP 发布就绪状态

任务：GL-V8-MVP-RELEASE-001 · 2026-12-11（北京时间）

## 当前结论

**独立 QA 的 MVP 候选已上线；完整邀请制客户发布验收尚未签收。**

访问入口：https://47.114.117.145 。已移除 QA 网关账号密码弹窗，保留平台账户登录，秘密继续保存在既有秘密存储，不写入报告。

按最新指令，本轮保留所有现有内容、导航和功能；此前候选中的隐藏及默认入口调整均已撤回。没有重新设计页面、增加新功能或修改原工作区。发布只切换独立 Compose 项目 `globallead-mvp` 的 web 服务，不修改现有生产环境。

## 发布身份

- 前端：`globallead-mvp-web:gl-v8-mvp-release-001-rc1`
- 镜像 ID：`sha256:d36a722ea498b41f90659f42ab80a280f7f392c0c6ea944fbaa2b70245d06cdf`
- 后端保持：`globallead-mvp-api:v8-contacts-qa`
- 候选分支：`codex/gl-v8-mvp-release-001`
- 基线：`f572085`，叠加原 V8 工作区既有未提交 CRM、联系人与部署实现。不能仅凭基线提交号复现完整发布。
- 上传源码包 SHA-256：`9b777a3c36f96ee60a43a78ae3a7a86c2de2afa8c231cd2b53aa82c1f0927e4a`

## 门禁状态

| 项目 | 状态 | 本轮证据与范围 |
|---|---|---|
| 原有功能与入口保留 | PASS | Overview、Discovery、Database、Profile、Trade、Supply Chain、CRM 均保留 |
| 本地与 Linux Docker 生产构建 | PASS | Next.js 生产构建和 TypeScript 检查通过 |
| 部署后真实浏览器 | PASS | 登录、六个工作台路由、移动 CRM、零运行时错误 |
| 既有 CRM 企业回读与画像 | PASS | 真实已有企业经 API 和浏览器读取 |
| 联系人与英文开发信审核 | 有限 PASS | 真实 PostgreSQL 写入；联系人为明确标记的受控操作员验收记录，不能当作真实客户联系人授权证明 |
| 浏览器创建跟进任务 | PASS | 真实 UI 提交后持久化并刷新，已记录任务 ID |
| 第二租户隔离 | 有限 PASS | 指定企业、联系人、草稿、任务详情均 404，第二租户列表不含目标企业；不是全部接口安全审计 |
| HTTPS、Cookie 与写入标头 | PASS | 浏览器 Cookie Secure/HttpOnly/Lax；缺少写入标头返回 403 |
| AI 历史结果读取 | PASS | 指定真实 assessment 回读，零新增模型调用 |
| 新 Discovery → Profile → AI → CRM 连续链路 | NOT VERIFIED | 本轮没有完成新的获准付费 AI 请求和后续 CRM 首次入库连续验收 |
| 真实发信与支付 | 不开放 | 沿用现有隔离，`live_enabled=false`；没有外部发信或付费支付 |
| 部署前备份 | PASS | PostgreSQL 自定义格式 dump、配置备份、SHA-256 与 pg_restore --list 验证 |
| 隔离恢复演练、持续告警与额度拒绝 | NOT VERIFIED | 本轮未实际执行完整恢复、告警投递及预算耗尽负例 |
| 邀请接受、重复/过期/撤销和普通成员回归 | NOT VERIFIED | 既有接口保留，本轮未新增真实客户邀请或宣称验收通过 |

## 后续边界

本轮已完成候选部署和上述有限范围验收。未审核数据治理、正式 HTML 生命周期和其他产品调整按最新指令后置，现有授权开关未被绕过。未验证项目不得写成 PASS，也不得以本次上线直接宣称全部 P0 门禁通过。

交付索引：[E2E](MVP-E2E-QA-REPORT.md)、[安全](MVP-SECURITY-REPORT.md)、[部署与回滚](MVP-DEPLOYMENT-REPORT.md)。
