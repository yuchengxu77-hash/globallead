# 02B-4S-2 变更与合并计划

沿用 `codex/02b-4s-security` 与独立 Worktree。03C 父提交为 `cf64fe1`。修改前的开发文件另有临时归档。02B-4S 的既有未提交变更与本次变更均保留。

后端新增 `fetch_models.py`、`fetch_state.py`、`fetch_routes.py` 和迁移 `0011_fetch_jobs.py`。Worker 新增 `fetch_dispatcher.py`、签名文件通道和内置测试 Worker，沿用 `secure_fetch.py` 及原有提取器。Docker 配置新增批准测试覆盖文件，生产默认不启用。Web 改动限于网页证据来源文字。新增事务、迁移、容器及浏览器验证。

合并前单独审阅历史阶段与本次差异，核对 migration head、自动化结果、禁用默认配置、通道权限与暂存清理。准备回滚时先停止批准测试调度与采集服务，备份数据库。移除新增服务配置并停用 API 开关。数据库降级会移除新表和持久任务，须在另行备份并审核后才可执行，必要时从隔离恢复验证。主分支仍未合并。
