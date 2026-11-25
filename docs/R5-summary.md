# GlobalLead AI R5 最终技术收尾

## 准入判断

- **默认关闭代码可进入合并审查**。本次产品代码无出站策略变更，新增全局租约竞争回归及 QA 项目名支持。进入审查不代表同意合并或发布。
- **独立 QA 部分通过**。两个合成 DNS 名称与各自 HTTPS 服务通过实际连接验证，数据库全局租约接受竞争测试。Gateway 跨域并发、持续丢失 Redis 状态期间的连接级竞争，以及 DNS 重绑定实测尚未验收。
- **正式生产采集 No-Go**。现有 Gateway 和 Authority 仍按原固定合成站点授权。保留生产默认 SSRF 防护，禁止提升正控结果为 Gateway 验收证据。

## 实际证据及边界

`r5-alpha.invalid` 与 `r5-beta.invalid` 位于项目内部 DNS，分别解析为 `10.219.59.3` 与 `10.219.59.4`。正控直接客户端校验证书、主机名和对端 IP。每个站点各 1 条 HTTP 200，时间戳显示两条连接重叠，峰值 2。无宿主端口发布，1111–1114 未使用。该正控证明两站真实可达，无法证明 Gateway 的跨域限额。R5 没有执行 DNS 重绑定漏洞复现实验。

新增 PostgreSQL 回归由三个竞争线程对不同合成 origin 申请租约，断言只有两个获得租约。全局调度上限由数据库事务锁控制，测试无 Redis 或 socket 参与。R4 关于 Redis 重启后站点请求数 4 到 4 的证据继续有效，无跨域连接级外推。

## 交付镜像与风险审批

使用复用的 `infra/qa-zlib.Dockerfile` 配方和已校验 Debian 包，生成 amd64 API、Worker 与 Fetch/Gateway 的 R5 交付候选镜像。三个镜像实查 zlib1g 均为 `1:1.3.dfsg+really1.3.1-1+deb13u1`。Trivy 0.76.2 使用缓存的官方数据库离线重扫，三者都未报告 CVE-2026-85091，各 53 条 High。普通 Dockerfile 和生产部署未切换到这些镜像。 [Debian 安全包与校验值](https://packages.debian.org/en/trixie/amd64/zlib1g/download)

| 待审批风险 | 适用性及补偿条件 | 建议 |
| --- | --- | --- |
| PostgreSQL gosu CVE-2025-68121 | 现有二进制编译器版本落在公告范围。R3 实际入口和符号检查未见受影响 TLS 会话恢复路径。 | 若有需要，提交仅限隔离 QA、绑定镜像摘要、最长 30 天的例外。生产另需更新或独立可达性审查。 |
| OpenSSL 两项 QUIC、SQLite 三项 FTS/session | R4 已记录 OpenSSL TCP TLS 运行路径和 SQLite 包存在。SQLite 的业务可达性仍待核对。 | QA 例外需保持无 QUIC、无公网入口，SQLite 待确认调用路径再决定。 |
| util-linux 四项、ACL、ncurses | 依赖版本、厂商修复状态和条件沿用 R4 逐项证据。 | 仅临时隔离 QA，非特权、移除 capabilities、只读、有限资源。厂商提供修订包后用固定摘要重建并扫描。 |
| systemd-homed、Perl Archive::Tar；Web MiniZip | R4 工件检查中前两项组件缺失，Web 的 Debian 发行版未构建受影响组件。 | 将不适用判断锁定到已核验镜像及组件清单。换基础镜像后失效。 |

未批准任何例外。例外审批人应记录工件摘要、运行限制、责任人、到期时间及提前撤销条件。详细版本与厂商资料延续 `R4-summary.md`，新镜像漏洞条目保存在本轮 JSON。 [Go 官方公告](https://pkg.go.dev/vuln/GO-2026-4337)

## IPv6 遗留差异

只读实查 R3 遗留的 `ip6 filter FORWARD` 策略仍为 drop，存在 DOCKER-USER 与 DOCKER-FORWARD 跳转，`net.ipv6.conf.all.forwarding=1`。R5 内桥测试前后规则快照一致，沿用 R4 私有命名空间作为 IPv6 测试方式。

现阶段保留现状。若管理员明确要求恢复历史配置，应先在批准的维护窗口保存完整规则、sysctl 与 IPv6 转发依赖，核对 R3 前快照，仅评审该基础链原有策略差异，保留 Docker 链与跳转。不得根据单次当前状态推断旧 sysctl 值。变更后核对 Docker 隔离、SSH 及确认存在的转发依赖，异常时用窗口前快照恢复。无需为本轮测试重启 Docker 或改变宿主防火墙。

## 日志

工作区 `.local/qa47-r5-evidence` 包含站点与主机证据、镜像摘要及原始扫描报告。独立 QA 项目回收后 SSH、Docker 和 containerd 处于活动状态。未访问真实网站、业务主机或生产服务，未合并分支。

## 补充复验

- 正常 DNS 变更正控中，r5-beta.invalid 从 10.219.59.4 更新为 10.219.59.5。两次重新解析及 HTTPS 均返回 200，旧、新接收端各记录 1 次请求。该正控仍由测试客户端直连。证据为 rollover.log、old-target.log、new-target.log。
- 新增 `infra/qa-r5-images.override.yaml`，将扫描后的三个镜像应用到受影响的 QA 服务。通过 Compose config 验证仓库覆盖文件与浏览器回归使用的镜像清单一致。应用层实际回归的迁移版本查询为 0012。
- 全局租约重点回归已通过。初版测试在第三次重复调用搜索夹具时缺少可用候选，改为由一个已批准的测试样本构建三个独立调度记录，避免将搜索试验的数据配额混入全局租约验证。

本地浏览器回归实际用到的 PostgreSQL 17 Alpine 镜像也已复扫，镜像 ID 为 `sha256:526f86d93c6ea08fd3f1fe5605650cacc781b2c6013169a0ad8f42c7d3d84f32`。其 gosu 1.20 同样为 Go 1.24.6 构建，CVE-2025-68121 仍在原始报告 postgres17.json 中。该结果与独立 QA 的 PostgreSQL 16 报告分别记录，均未获得生产例外。

最终一次全量 pytest 199/199 通过，222.65 秒，2 条已知依赖警告。使用三种补丁镜像的 Playwright 6/6 通过，Fetch/Gateway 镜像内采集专项 15/15 通过。详细结果见 pytest-final.log、playwright.log、specialized.log 和 images.log。
