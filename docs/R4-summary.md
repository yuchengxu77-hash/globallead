# GlobalLead AI 02B-4S-5B-R4

## 结论

保持生产采集默认关闭。R3 核心联调与持久额度通过结论继续有效。R4 修复了 QA 同域请求的短时限频对 Redis 单点状态的依赖。当前暂缓合并安全分支，也不具备申请真实网站试点的技术条件。

## 代码与 QA

- Authority 对同域预留加 PostgreSQL 事务级锁，并用数据库时间检查已有预留。Redis 仍作短时拦截，空缓存不足以绕过数据库准入间隔。无新迁移，基线 0012。
- 新增空 Redis 确定性回归。使用实际 PostgreSQL 预留和受控时钟，40 毫秒拒绝，100 毫秒可申请新时隙。真实 HTTPS 重启试验单独记录持久额度。
- 新增 `infra/qa-r4-ipv6.sh`。私有 mount 和网络命名空间中的 veth IPv6 正控返回 HTTP 200，隔离命名空间无可用源地址。前后宿主 nft 快照一致。该方案避免再触发 Docker IPv6 桥接初始化。R3 已留下的宿主全局策略未改写。
- 新增 `infra/qa-r4.sh`。通过既有 QA Compose bundle 运行 deploy、check、scan 和 cleanup。设置 `COMPOSE_FILE`、`QA_PROJECT` 和 `QA_EVIDENCE_DIR`，deploy 指定服务名，check 可接指定的验证服务和命令。scan 另需本地 `TRIVY_BIN` 与 `TRIVY_CACHE_DIR`，固定扫描本地镜像归档，进程断网。cleanup 会清理同一专用项目及其卷。
- DNS 重绑定连接级验收未执行。现有 QA Gateway 固定为单一合成主机和对端，不能据此宣称真实解析变更或跨域名全局并发已通过。

## 供应链处置

- CVE-2026-85091 已在 R4 Ubuntu QA Authority/Worker 镜像升级 zlib1g 至 `1:1.3.dfsg+really1.3.1-1+deb13u1`，包摘要已核验。离线 Trivy 0.76.2 报告 High 从 54 降至 53，该 CVE 消失。新增 amd64 QA overlay Dockerfile。API 和 Fetch/Gateway 的交付镜像尚未应用这层补丁。 [Debian 安全包及 SHA-256](https://packages.debian.org/en/trixie/amd64/zlib1g/download)
- CVE-2026-107494、CVE-2026-124709 关联 OpenSSL QUIC。QA Gateway 使用 TCP 上的 TLS，当前路径不启用 QUIC。Debian trixie 尚未标记修复，生产镜像不得沿用未经验证的可达性判断。 [Debian OpenSSL 状态](https://security-tracker.debian.org/tracker/source-package/openssl)
- CVE-2026-119373、CVE-2026-119374、CVE-2026-119379 关联 SQLite FTS 或 session 功能。当前镜像装有 libsqlite3-0，trixie 无固定版。需要确认运行入口是否执行受影响功能后再提交例外。 [Debian SQLite 状态](https://security-tracker.debian.org/tracker/source-package/sqlite3)
- CVE-2026-76642、CVE-2026-78408、CVE-2026-78409、CVE-2026-78410 对应 util-linux 的 mount 或 nsenter 相关路径。trixie 尚未修复。QA 服务使用非特权账号并移除 capabilities，可作为 QA 临时补偿。 [Debian util-linux 状态](https://security-tracker.debian.org/tracker/source-package/util-linux)
- CVE-2025-69720 的 infocmp 命令存在，未发现业务调用证据，仍按残余风险记录。CVE-2026-54369 要求有特权的 ACL 操作路径，QA 限制已生效，生产路径未复核。 [Debian ncurses](https://security-tracker.debian.org/tracker/CVE-2025-69720) · [Debian ACL](https://security-tracker.debian.org/tracker/CVE-2026-54369)
- CVE-2026-16742 涉及 systemd-homed，R4 Worker 镜像未找到该程序。CVE-2026-9538 涉及 Perl Archive::Tar，镜像无法加载该模块。结论限定于该已核验镜像，不能扩展到其他构建。 [Debian systemd](https://security-tracker.debian.org/tracker/CVE-2026-16742) · [Debian Perl](https://security-tracker.debian.org/tracker/CVE-2026-9538)
- PostgreSQL Critical CVE-2025-68121。现有 gosu 仍由受影响版本 Go 编译。R3 检查确认其在入口脚本用于切换身份，二进制抽查未见关键 TLS 会话恢复标识。建议只接受绑定镜像摘要的 QA 例外，有效期最长 30 天，由发布安全负责人签批。生产需重新验证可达性，或改用发布方的修复构建并重扫。当前没有获批例外。 [Go 官方公告](https://pkg.go.dev/vuln/GO-2026-4337)

其余未修复项同样只建议签批短期、限隔离 QA、绑定镜像摘要的例外，补偿条件为无公网端口、无特权、只读挂载及资源上限。升级基础层、启用新协议或改变入口后重新判定，例外不作为生产准入证据。

## 证据

- 工作区 `.local/qa47-r4-evidence` 保存本轮日志和扫描结果。
- 上一轮各包版本和 14 个 CVE 原始清单位于 `.local/qa47-r3-evidence/common-high.csv`。
- 本轮未访问真实企业网站，未修改原八容器业务主机，未重启 Docker daemon，未合并或开启生产采集。

最终回归完成。全量 pytest 198/198，Playwright 6/6，Linux 采集专项 15/15。Ubuntu 双 Worker 下实际 HTTPS 接收数在 Redis 失去状态前后均为 4，PostgreSQL 台账也是 4，重启后超额任务 blocked。此连接计数证明持久额度，100 毫秒边界由独立数据库时钟测试证明。新脚本在 QA 上完成镜像离线重扫，Compose 助手另实测启动缓存依赖、Redis PONG 及资源清理。最终 SSH、Docker 和 containerd 正常，专用容器、网络和卷均已回收。

原始证据见 `.local/qa47-r4-evidence/counts.log`、`fixture.log`、`trivy.json`、`ipv6.log`、`rules.diff`、`pytest.log`、`playwright.log` 和 `r4-specialized.log`。
