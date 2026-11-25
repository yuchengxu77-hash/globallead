# 02B-4S-4 网络部署与验收

本地隔离 QA 使用 `compose.yaml`、`infra/fetch-test.override.yaml`、`infra/fetch-gateway-test.override.yaml`。以独立项目和独立数据卷运行，设置本机测试端口、PostgreSQL 随机口令及 `FETCH_CHANNEL_KEY_PATH` 指向包含 64 字节随机数的受控文件。三份配置都需传给 Compose。附加配置开启批准测试模式，网关和采集器网络设置均为 none。授权服务与业务网络相邻，网关通过专用 Unix socket 取得最小决策。

独立 Linux QA 环境需由部署方提供已授权主机和隔离的 DNS、HTTP、HTTPS 模拟站点及禁止服务。记录内核、Docker、防火墙后端和路由，对网关接入网络后的 IPv4、IPv6、跨网桥、宿主机、元数据和备用 DNS 路径实测。可先用 `sh infra/check-fetch-isolation.sh <容器ID>` 收集无网络基线。重启 Docker、重建容器后复验策略和许可。正式防火墙和受控 DNS 测试床仍待构建。

紧急停机可停止网关、授权和采集服务。保留 Postgres 数据卷与任务审计。回滚时从运行配置去掉网关覆盖文件并重建采集器，恢复既有无网络配置。

容器启动后可运行 `sh infra/check-fetch-gateway.sh <采集器ID> <网关ID>`。脚本检查既有无网络基线及运行中 socket 对无签名请求的拒绝。正式受控出口启用后的路由和防火墙另需在授权 Linux 测试床复验。
