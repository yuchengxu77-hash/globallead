# 02B-4S-4 合并计划

沿用 `codex/02b-4s-security` 与 `globallead-02b-4s` Worktree。本轮前将已有未提交和未跟踪文件归档到工作区排除目录。保留已有差异，迁移保持 0011。

增加 `gateway_service.py`、`gateway_rpc.py`、`fetch_authority.py` 以及可选的 `infra/fetch-gateway-test.override.yaml`，更新 Worker 镜像文件及批准测试采集器。仍使用既有用途区分的 HMAC 密钥，生产专用密钥未启用。回滚通过关闭测试配置及其服务完成，保留数据库和任务记录。未合并主分支。
