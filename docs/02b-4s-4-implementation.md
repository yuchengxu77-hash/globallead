# 02B-4S-4 实施记录

隔离测试覆盖文件启动独立的 `fetch-gateway` 和 `fetch-authority`。Fetch Worker 通过只读挂载中的 Unix socket 提交现有签名任务。网关验证 Linux 对端 UID 和 HMAC，并为每次 robots 或网页读取调用授权进程。授权进程独占业务数据库与 Redis 凭证。它读取现有 FetchJob、授权、候选和 SaaS 权益，在授权及任务行锁内校验当前租约、批准路径、到期时间及任务签名。Redis 原子脚本在请求前消费已预留的任务预算，按任务和 URL 去重。网关或授权进程不可用时，采集器没有可用结果通道，既有租约处理保留未知结果。

本配置使用内置合成网页。Fetch Worker 和网关均使用 `network_mode: none`，服务间通信经两个不同挂载的 Unix socket。共享请求计数范围为同任务的请求限制和 URL 去重。全局与同源并发继续由既有离线调度租约控制。生产级跨任务请求间隔、Redis 持久去重、独立凭证轮换、正式网关路由和真实 socket 与实时审批之间的提交竞态仍待验收。

结果继续走签名通道、Trafilatura、CompanyEvidence 和 Mock 分析。数据库沿用 0011。
