# 02B-4S 变更与合并计划

原仓库为无提交的 `master`。以独立索引将已验收的代码保存为 `codex/03c-verified-baseline`，基线提交 `cf64fe1`。开发在 `codex/02b-4s-security` 的独立 Worktree。原工作区已有未跟踪源码均保留。03C 空库健康检查修正及最终验收记录落在基线。

| 路径 | 作用 |
| --- | --- |
| `services/fetch/contract.py` | 签名任务及结果验证 |
| `services/fetch/socket_transport.py` | 数值地址连接、TLS、限流式读取 |
| `services/fetch/fetch_worker.py` | 离线容器入口、签名 Fixture 执行 |
| `services/fetch/tests/socket_checks.py` | 回环 HTTP/TLS 与任务契约测试 |
| `services/worker/secure_fetch.py` | 精确 peer 比对、NAT64 默认拒绝和每任务耗时 |
| `services/api/tests/test_secure_fetch.py` | DNS 地址与对端绑定回归 |
| `infra/fetch.Dockerfile`、`infra/fetch.compose.yaml` | 独立采集镜像及无网络配置 |
| `docs/02b-4s-*.md`、`docs/progress.md` | 实施、验收、风险、试点与交接 |

历史迁移未更改。数据库保持 `0010`。暂未观察到分支上的合并冲突，原 `master` 没有提交，实际合并目标与基线关系仍需在合并前确认。优先核对采集策略、Compose 及后续迁移版本。回滚时停止独立采集项目并退回 03C 基线，保留 QA 数据卷及审计记录。本次未合并或推送。
