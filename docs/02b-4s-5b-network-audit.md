# 02B-4S-5B 网络审计

> 本文按时间保留记录。当前结论以末尾 R3 复验更新为准。

部署前通过已固定 SSH 主机密钥复核独立 QA 主机，2026-11-23 20:46（北京时间）。Ubuntu 24.04.5 LTS，cgroup v2，Docker Compose v5.7.1。3627 MiB 内存，可用 2542 MiB，无 Swap，根盘约 24 GiB 可用。CPU PSI avg10 为 8.95%，内存和 I/O PSI avg10 均为 0%。容器和卷为空，Docker 原有网络为 bridge、host、none。

部署前后 SSH、Nginx、Xray（`xray-vless.service`）、WireGuard 均显示 active，且复核时 Docker 启动时间早于本轮。确认原有监听包括 SSH、Nginx、Xray 和 WireGuard。宿主原有网络包括 `172.17.0.0/16`、`172.26.160.0/20` 和 `10.77.0.0/24`。未探测业务端口或验证其外部可用性。

Ubuntu 实际创建了临时内部桥接网络 `globallead-5b-qa_backend`（`172.18.0.0/16`，IPv6 禁用）和 `globallead-5b-qa_targets`。未发布宿主端口。Docker 自动处理桥接网络规则，无手工防火墙操作。最终 Docker 网络恢复三项默认网络，QA 容器和卷清单为空。

带计数器的 `nft list ruleset` 部署前摘要为 `8fcdca5b7764126950f4f4546a55c1831c9a8af6118429b24af67d1c84375b16`，最终为 `be0268a68b548bf0f7e77ea287d13854646f769ed3cfa22754d11175adaccda8`。回收后的无状态摘要两次为 `ee5d6c6728a7a0c6d7302fa29cf37c3bfe18f23a6638b3c021eef5615efe2e90`。部署前没有保存同口径无状态快照或规则文本，因此无法证明规则结构完全复原。

依赖运行时 PostgreSQL 22.21 MiB／256 MiB，Redis 6.898 MiB／96 MiB，宿主可用 2466 MiB。合成场景 PostgreSQL 数据 46 MiB，两个新增缓存镜像 Docker 列示分别 420 MB 和 58.5 MB，运行时根盘约 23 GiB 可用。以上为瞬时采样。TLS 客户端失败，未完成该阶段的容器内存采样。

下一轮资源门槛建议在可用内存低于 1 GiB、根盘可用低于 8 GiB、出现 OOM 或现有服务异常时停止项目，资源上限按阶段累加并实测。应保存同口径防火墙前、中、后快照，并复验仅限测试项目的容器重建。

## 2026-11-24 新 QA 主机复验

在 47.114.117.145 上成功复核两个独立阶段，后端内网有效，TLS 内网无发布端口。PostgreSQL 22.33 MiB，Redis 3.352 MiB，TLS 目标 13.25 MiB。两个阶段回收后 `nft -s list ruleset` 与项目部署前的快照逐字一致。规则快照和 TLS 日志位于 `/var/tmp/globallead-5b-qa.BdKVq8`，专项日志位于 `/var/tmp/globallead-5b-qa.socket.ywCz1p/socket.log`。IPv6 禁用，未完成双栈隔离或重建复验。

## 最终联调的网络边界

Fetch Worker 无容器网络，Gateway 只接入 10.219.52.0/28 内桥，Authority 和 Dispatcher 只接入后端内桥。Gateway 的目标固定为 10.219.52.3:443，并只信任独立合成证书。站点日志的连接来源均为 Gateway 10.219.52.2。Docker 自动创建过过滤规则，回收后仍有空的 IPv4 raw PREROUTING 基础链，策略为 accept，无项目专属规则。保留该 Docker 生成的空链，未手工修改宿主机规则。SSH 与 Docker 服务复核正常。没有访问原八容器服务器或任何真实企业网站。

## R2 最终验收更新

在 QA 项目 `globallead-5b-qa-r2` 观测，Worker 只有回环接口，直连合成 IPv4 和 IPv6 地址均返回 ENETUNREACH。Gateway 仅有合成目标内桥直连路由，Authority 只接后端内部桥。三容器均无端口发布，分别配置 96、96、256 MiB 内存和 32 进程限制。目标桥未启用 IPv6。该证据不覆盖启用 IPv6 的等效拓扑。当前 Gateway 通过固定目标与数字地址连接，已运行真实代理环境和同源越界跳转验收，批准请求仍直达站点，越界跳转未发出后续请求。QA 的固定映射不查询外部 DNS，DNS 重绑定连接级验收未执行。保持生产默认私有地址拒绝策略。

## R3 定点修复与复验

R3 临时内部网络启用真实 IPv6。正控客户端经 IPv4 和 IPv6 分别收到 HTTP 200。与 Worker 同型的无网容器对两地址均不可达，目标总计只收到正控的 2 条请求。网络和容器回收后，同口径 nft 快照显示 Docker 将 IPv6 FORWARD 基础链策略从 accept 改至 drop 并保留。未手动改写宿主规则。该差异仍是回滚验收缺口。当前 QA Gateway 单站点固定地址，跨域名全局并发和连接级 DNS 重绑定未验收。

最终主机仅见三条 Docker 默认网络，无运行或退出的测试容器。R3 命名卷已删除。服务器上保留一个创建于 R3 之前的匿名卷，未做归属假定或清理。SSH、Docker、containerd 均处于活动状态。IPv6 规则前后差异和实际请求记录均保存于 `.local/qa47-r3-evidence`。
