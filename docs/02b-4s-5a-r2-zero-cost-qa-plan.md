# 02B-4S-5A-R2 零新增费用轻量 QA 虚拟机评估

**No-Go，暂不进入业务服务器的软件安装审批。** 现有 /data 的容量足以保留一个 6 GiB RAW 候选方案。非特权 QA 账户的 KVM 权限及业务峰值余量尚未验证。此次 APT 模拟还包含一项共享库升级，须在批准安装前明确评估。候选方案无需购买磁盘或增加服务器费用。

## 本轮只读证据

沿用 R1 已校验的 SSH 主机密钥及密钥认证。/data 单独挂载自 /dev/vdb1，文件系统 ext4，选项 rw,relatime，没有子挂载。可用 9,910,214,656 字节，约 9.23 GiB，空闲 inode 655,346。顶层有 lost+found 和 container-storage。后者存在两份历史文本记录，目录占用约 12 KiB，未读取其内容。两目录均须保留。Docker 与 containerd 的实际绑定源仍为 /dev/vdc1。新增文件只规划在 /data/globallead-qa-r2，并在每项写入前核对源设备、目录所有权和符号链接。

根盘可用约 8.58 GiB。APT 模拟最小 qemu-system-x86 与 qemu-utils 事务为 20 个新包、1 个升级、0 个移除。升级项为 libacl1，从 2.3.2-1build1 到 2.3.2-1build1.1。根据现有包索引，21 个包的归档合计 19,160,072 字节，包声明的安装大小合计 94,671 KiB，约 92.45 MiB。这是总量，未扣除旧 libacl1，也未计 dpkg 临时文件及日志。建议预留 512 MiB 根盘安装窗口，事务前复跑模拟，核对服务触发与重启提示。事务没有列出 Docker、containerd 或 libvirt 包。共享库升级仍须单列审批，实际维护脚本及服务影响待核查。

内存可用 5911 MiB，Swap 为 0。若 QEMU 进程硬上限分别为 2304 MiB 或 2816 MiB，瞬时剩余约 3607 MiB 或 3095 MiB。sysstat 日志目录为空，采集定时器仍为 inactive。未取得七天外部监控、业务高峰或磁盘 I/O 数据。R1 的 root KVM API 返回 12，本轮确认设备仍为 root:kvm 0660，kvm 组无列出的附加成员，本地账户表也未发现该组的主组成员或匹配 QA/GlobalLead 的账户。计划账号尚未指定或创建，不能确认它可用。管理员选定账号后，用该账号运行 id，再按 R1 报告执行 KVM_GET_API_VERSION 只读校验。

## 宿主与客体磁盘预算

| /data 预算 | 硬规划用量 |
| --- | ---: |
| 预分配 RAW，恰好 6,442,450,944 字节 | 6 GiB |
| 已验证的 Minimal 云镜像、校验文件与签名合计 | 0.50 GiB |
| NoCloud CIDATA 与配置 | 0.016 GiB |
| 离线工具及只读载荷 ISO 合计 | 0.25 GiB |
| 宿主日志及测试报告 | 0.125 GiB |
| 文件系统及操作临时余量 | 0.125 GiB |
| 合计 | 约 7.02 GiB |

按实测剩余计算，峰值结束后仍余约 2.21 GiB。避免在此盘生成第二份 RAW、整盘备份、快照或独立解包镜像。可在个人电脑生成只读种子 ISO、验证制品并准备测试载荷。若制品超过任一上限，重算峰值并暂缓创建。归档旧 QA 文件或校验新制品也需计入同时占用。

客体侧以精简已安装系统 3.0 GiB、扩分区后的引导和文件系统开销 0.35 GiB、已安装测试程序 0.45 GiB、软件包暂存 0.35 GiB、客体日志 0.20 GiB 作**待验证预算**。总计约 4.35 GiB，理论余 1.65 GiB。官方发布目录可用于选定固定版本的 AMD64 QCOW2，发布文件的传输尺寸不能代替客体根分区实际用量。导入前需在个人电脑或已有离线环境确认镜像为可启动 QCOW2、无外部 backing、虚拟容量不超过 6 GiB，并实测启动、growpart、工具安装及剩余空间。超出时缩减测试工具，不开启额外宿主机存储。 [Canonical Minimal 24.04 云镜像发布目录](https://cloud-images.ubuntu.com/minimal/releases/noble/release-20261105/)

## 拟执行步骤与分别审批

以下命令仅供审核，本轮均未执行。验收顺序为先取得业务峰值监控与非特权 KVM 证据，再分别审批安装、建盘及首次启动。

1. **软件安装审批。** 在批准窗口运行 apt-get -s --no-install-recommends install qemu-system-x86 qemu-utils，核对原包版本和事务。只有获得对明确包列表及 libacl1 升级的批准，才运行 sudo apt-get install --no-install-recommends qemu-system-x86 qemu-utils。安装前记录包清单和服务状态。若触发业务重启要求，暂停并交由用户决定。回滚仅针对本次新增包，预先确认旧库可恢复及依赖关系，避免自动清理共享依赖。
2. **磁盘与制品审批。** 由管理员创建 /data/globallead-qa-r2，权限 0700，归专用 QA 账号。核对 findmnt 和目录解析。批准后才将已验签镜像和只读 ISO 上传至该目录。以 QA 账号在确认目标不存在后执行：

```sh
set -eu
cd /data/globallead-qa-r2
test "$(findmnt -n -o SOURCE -T .)" = /dev/vdb1
test ! -e qa.raw && test ! -L qa.raw
test "$(df -PB1 . | awk 'NR==2 {print $4}')" -ge 8858370048
qemu-img info --output=json source.qcow2
# 人工核对固定镜像摘要、无 backing 及虚拟容量后再继续
(umask 077; set -C; : > qa.raw)
fallocate -l 6442450944 qa.raw
qemu-img convert -f qcow2 -O raw -n -S 0 source.qcow2 qa.raw
test "$(stat -c %s qa.raw)" -eq 6442450944
test "$(( $(stat -c %b qa.raw) * $(stat -c %B qa.raw) ))" -ge 6442450944
```

上传前按全部预算加 2 GiB 保护线核对至少 9.02 GiB 可用空间。制品上传并验证后，建盘前的 8.25 GiB 门槛覆盖 6 GiB RAW、0.125 GiB 日志、0.125 GiB 临时余量和 2 GiB 保护线。转换失败时保持停机，核对该文件为本轮新建后再由管理员清退。

3. **首次启动审批。** 确认镜像与 SeaBIOS 启动兼容。NoCloud ISO 使用 CIDATA，放置 user-data、meta-data 与禁用网络配置。禁用更新、包安装及 SSH 密码认证。准备仅供串口使用的一次性本地账号凭据，ISO 中不存生产密钥。以下命令以管理员创建受控 systemd 临时单元并以 QA 账号运行 QEMU，操作者需在可信终端使用串口。若镜像未附带工具，使用额外只读载荷 ISO 导入，不接通网络。

```sh
sudo systemd-run --unit=globallead-qa-r2 --pty --wait --collect \
  --uid=qa-account --property=CPUQuota=200% \
  --property=MemoryHigh=2G --property=MemoryMax=2304M \
  --property=MemorySwapMax=0 --property=IOWeight=25 \
  --property=IOReadBandwidthMax='/dev/vdb 20M' \
  --property=IOWriteBandwidthMax='/dev/vdb 10M' \
  /usr/bin/qemu-system-x86_64 -accel kvm -cpu host -smp 2 -m 1536 \
  -nic none -display none -monitor none -serial stdio \
  -drive file=/data/globallead-qa-r2/qa.raw,format=raw,if=virtio,cache=none \
  -drive file=/data/globallead-qa-r2/seed.iso,format=raw,media=cdrom,readonly=on
```

审批时用真实账号替换 qa-account，核对其 KVM 设备权限及 cgroup 限制生效。2 GiB 客体需另行核算 2816 MiB 进程上限。显式无网卡，不使用 libvirt、NAT、桥接、宿主端口或共享目录。首次进入后确认客体仅有回环接口、磁盘已扩展及可用空间。 [QEMU 启动参数](https://www.qemu.org/docs/master/system/qemu-manpage.html)

## 客体内部实验和停止条件

在客体内部建立 client、gateway、dns、origin、denied 命名空间，用 veth 点对点连接。只在客体中配置专用 DNS、内部路由及 ACL，client 仅通 gateway，gateway 仅通指定 DNS 和合成 HTTP/TLS 目标。用固定测试域和专用测试 CA 验证证书、SNI、Host、授权失效、路径拒绝和请求计量。客体工具预算含 iproute2、Python 标准库或等量轻量服务、TLS 工具及必要的离线依赖。仅测试合成目标，不部署完整 SaaS。

建议 /data 可用空间低于 2.2 GiB 告警、低于 2 GiB 停止，客体余量低于 1 GiB 停止增加工具。宿主 MemAvailable 低于 2 GiB、内存压力或 OOM 出现、业务容器发生新增异常重启、业务 I/O 延迟或响应时延越过七天基线负责人批准的阈值，立即中止 QA。先正常关闭客体，必要时由管理员停止 globallead-qa-r2 单元。复测八个容器和宿主指标，保留 QA 测试记录。清退时仅处理已核对归属的 RAW、ISO 和暂存文件，保留原 container-storage 和 lost+found。

| 路径 | 主要风险与适用性 |
| --- | --- |
| 服务器 /data | 可容纳精简候选，存储与 Docker 挂载源分开。CPU、内存和物理 I/O 仍可能共享。须通过业务峰值和 KVM 账号准入。 |
| 服务器 /data50 | 与 Docker 和 containerd 直接共享文件系统和可用空间。本方案排除。 |
| 个人电脑 Linux VM | 可零额外服务器费用验证镜像适配、工具包与合成网络，同时隔离业务风险。可用性取决于个人电脑资源，生产宿主准入仍需服务器本身的证据。 |

本轮仅只读检查与模拟安装，未安装软件、创建磁盘、下载镜像、启动虚拟机或改动业务。等待用户分别批准软件安装、磁盘创建和首次启动。
