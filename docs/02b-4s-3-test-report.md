# 02B-4S-3 测试报告

日期 2026-11-23。原 Worktree 的 02B-4S-2 后端基线复跑 195 项通过。加固后的全量后端 196 项通过。新加的 DNS 返回后取消用例验证不尝试拨号。后续网关适配器异常处理通过独立采集专项复验。

隔离 Docker Compose 复用已验收的 API 和 Web 镜像，重建 Worker 与 Fetch Worker。实际启动全部 QA 服务，Alembic 0011 head 和 alembic check 通过。Playwright 6 项通过，覆盖批准测试证据与撤销、模拟邮件、SaaS、销售流程、搜索及登录和企业 CRUD。

Windows Docker Desktop Engine 29.9.3 环境中运行采集专项 15 项。回环 socket 覆盖证书链、不可信或过期证书、主机名、SNI、Host、流式大小、响应超时、TLS 握手及下载中取消。网关授权回调示例验证默认拒绝、服务异常拒绝及 robots 后撤销。DNS 超时和取消测试使用注入的系统解析阻塞，正式 DNS 重绑定未实测。

容器只暴露回环网卡，未发现 IPv4 和 IPv6 非回环路由，连接专用 QA API、Redis 与 PostgreSQL 均失败。此环境未设置受控公网出口，不能用于判断网关绕行能力。真实企业网站及收费接口访问为 0。

TypeScript 检查与 Next.js 生产构建复跑通过。离线批准测试故障复验中，Redis 停止时任务保持 queued，恢复后完成。采集器被强制停止后交接的任务在租约到期进入 outcome_unknown，重启后状态保持且未重投。此次注入测试覆盖采集进程不可用与未确认交付，正式出站期间的故障恢复待验收。
