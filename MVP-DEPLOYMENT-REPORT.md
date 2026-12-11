# MVP 部署与回滚报告

日期：2026-12-11（北京时间） · 任务：GL-V8-MVP-RELEASE-001

## 已部署版本

- 入口：https://47.114.117.145 ，保持现有 QA 网关与邀请账户访问方式。
- 实例：`i-bp15s1ulwuehxyr6x9q0`；部署工具：Workbench CLI。
- Compose 项目：`globallead-mvp`。
- 前端镜像：`globallead-mvp-web:gl-v8-mvp-release-001-rc1`。
- 镜像 ID：`sha256:d36a722ea498b41f90659f42ab80a280f7f392c0c6ea944fbaa2b70245d06cdf`。
- 后端保持 `globallead-mvp-api:v8-contacts-qa`，没有替换或重构后端。
- 发布目录：`/opt/globallead-mvp-releases/gl-v8-mvp-release-001/`。
- Compose override：上述目录的 `mvp-release.compose.yaml`，仅覆盖 web 镜像。

原有页面、入口、业务功能均保留。没有修改现有生产环境，没有数据库迁移和数据重新导入。候选源代码保存在独立分支，原 V8 工作区未被修改。

## 备份

目录：`/opt/globallead-mvp-backups/mvp-release-001-20261211T052618Z/`。

- `postgres.dump`：4,025,754 字节。
- SHA-256：`1402264a0143a8cea163999d0733d7c7a46895718737056f7473c44855c375d5`。
- `configuration.tar.gz`：原 `.env`、Compose、infra 和公网代理配置；仅在服务器私密备份目录保留。
- `web-inspect.json`、`manifest.json`：切换前运行身份与配置链。
- `pg_restore --list` 通过；未执行全量恢复演练，不能据此声明灾备恢复通过。

## 部署过程与运行验证

本地构建及服务器 Linux Docker 构建通过。第一次 Compose 解析因缺少 `FETCH_CHANNEL_KEY_PATH` 被拒绝，未发生切换；复用现有 `/opt/globallead-mvp/secrets/fetch-channel-v43.key` 后校验并成功仅重建 web。

发布后 web 运行，API、PostgreSQL、Redis 继续健康；原 worker 保持运行。磁盘约 40G 总量、14G 可用。真实浏览器和业务验证见专项报告。容器瞬时健康不等于持续监控和告警验证完成。

## 回滚

旧前端镜像保留：`globallead-mvp-web:v8-crm-qa`。

在 QA 服务器执行：

```sh
sh /opt/globallead-mvp-backups/mvp-release-001-20261211T052618Z/rollback-web.sh
```

该脚本使用原完整 Compose 链和既有 Fetch 密钥路径，仅切回 web，不回滚或覆盖数据库。切换后验证 HTTPS、登录、CRM 列表和 API 健康。数据库备份用于恢复预案，正常 web 回滚不应恢复数据库，以免覆盖发布后业务写入。

回滚脚本已生成并修正所需变量，但本轮未执行实际回切演练。部署元数据：[deployment.json](mvp-evidence/deployment.json)。

## QA 网关调整（2026-12-11）

已移除公网 Caddy Basic Auth，仅重启 globallead-mvp-public。平台登录与后端权限保持。无网关凭据的新 Edge 会话：首页 200、无 WWW-Authenticate，未登录 /auth/me 401。配置备份：/opt/globallead-mvp-backups/remove-qa-gateway-auth-20261211T053750Z/。证据：mvp-evidence/gateway-auth-removal.json。

