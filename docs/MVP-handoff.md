# GlobalLead AI MVP 体验交付

## 打开系统

MVP 持续运行在独立 Ubuntu QA 主机 `47.114.117.145` 的专用 Compose 项目 `globallead-mvp`。Web、API、数据库和 Redis 均未发布宿主端口。只有经 SSH 隧道连接的本机浏览器可访问。

本机已开启仅绑定回环地址的 SSH 隧道，PID 25788，已在另一执行会话复核健康检查。可直接打开下面的登录地址。若隧道已关闭，在本工作区打开 PowerShell，运行并保持窗口打开。

```powershell
.\infra\open-mvp-tunnel.ps1
```

脚本使用工作区已固定的 SSH 主机密钥，先读取 Web 容器地址，再建立端口转发。若使用密码认证，两次 SSH 连接都可能提示输入现有服务器密码。打开 [GlobalLead AI 本机体验入口](http://127.0.0.1:15300/login)，登录邮箱为 `mvp-admin@example.com`。专用应用密码保存在工作区忽略文件 `.local/mvp/account-password.txt`。应用密码与服务器密码不同。关闭隧道按 Ctrl+C，MVP 仍持续运行。

当前 Web 私网地址为 `172.18.0.7`。如需在 PowerShell 手动建立隧道，可在工作区运行以下命令。容器重建后以脚本自动查询的 IP 为准。

```powershell
ssh -N -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile=.local/qa-47-known-host -o KexAlgorithms=curve25519-sha256 -L 127.0.0.1:15300:172.18.0.7:3000 root@47.114.117.145
```

## 亲自体验

1. **邀请注册。** 管理员进入系统设置的组织与订阅，创建成员邀请。成员在 [接受组织邀请](http://127.0.0.1:15300/invite) 输入受邀邮箱、一次性令牌和自选密码。浏览器已验证接受邀请后成功登录。若需要另一套完全独立的演示组织，可在服务器上交互运行：

   ```bash
   cd /opt/globallead-mvp
   docker compose -p globallead-mvp -f compose.yaml -f infra/mvp-qa.compose.yaml exec api python -m app.bootstrap --organization '我的演示团队' --email another-demo@example.com
   ```

2. **搜索与分析。** 在 AI 客户搜索填写 `Automotive Parts`、`德国`、`经销商`，点击运行模拟搜索。打开结果中的网页资料与证据和模拟分析报告，查看企业信息及匹配评分。已验证实际结果外部调用为 0。
3. **进入 CRM。** 模拟入库预览可以查看，正式候选一键入库仍拒绝 Fixture。演示时在企业客户库手动新增一个带“【演示】”前缀的企业，并在人工备注注明来自合成候选。已实测这条 CRM 操作路径。保留这一产品限制。
4. **英文开发信。** 在联系人管理新增合成联系人，在 AI 开发信中创建英文模板，选择公司与联系人，生成草稿。已实测规则生成、审批通过和草稿保存。个人化条件不足时模板使用通用称呼。邮件发送队列暂停。
5. **跟进管理。** 在任务中心创建跟进任务，关联联系人和草稿。访问企业活动时间线，添加人工沟通记录，刷新后可再次看到。已实测持久化。演示管理员账号中保留了已完成该流程的记录。

## 现场证据与边界

- [模拟搜索截图](mvp-evidence/01-search.png) · [模拟评分截图](mvp-evidence/02-analysis.png) · [证据及入库预览](mvp-evidence/02-evidence-and-score.png)
- [英文开发信截图](mvp-evidence/03-english-draft.png) · [CRM 跟进时间线截图](mvp-evidence/04-crm-timeline.png)

后端健康检查通过，数据库版本为 0012。独立主机 2 vCPU、总内存 3627 MiB，部署前可用 2998 MiB，操作完成后可用 2489 MiB。六个持续运行服务合计约 462 MiB，均设 CPU、内存和进程上限。数据库和 Redis 使用专用持久卷。

可用功能包括邀请注册、登录、模拟搜索、资料查看、模拟评分、规则开发信、CRM 和跟进。订阅界面为模拟订阅，统计页仍为演示。未接入真实企业搜索、自动网站采集、真实邮件、付费 AI 或支付。R5 代码及风险清单保留，安全收尾暂停。

