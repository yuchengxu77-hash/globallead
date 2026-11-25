# 02B-4S-5A-R1 只读复核与部署准入

**No-Go。当前暂不批准在现有业务服务器创建 2 vCPU、2 GiB 的 QA 虚拟机。** 主机具备进一步验证嵌套 KVM 的条件。准入缺口为预定非特权账户的 KVM 权限、最近七天的业务峰值及存储增长、共享盘的硬容量隔离。首轮估算保留在文末，以下为本轮远程实测。

## 实测证据

- 使用本机已有的 40874 端口 SSH 主机密钥记录进行严格校验，以既有密钥登录。服务器内 SSH 监听 22，外部入口使用 40874。本轮仅执行只读命令、APT 模拟和 KVM API 版本查询。
- Ubuntu 24.04.1 LTS，内核 6.8.0-48-generic，KVM 客体，8 vCPU，CPU 暴露 vmx。kvm_intel 的 nested 参数为 Y。设备为 root:kvm、0660。root 以读写方式打开设备后，KVM_GET_API_VERSION 返回 12，未调用创建 VM 的 ioctl。kvm 组无列出的附加成员。预定非特权账户尚未指定，它的主组、附加组、ACL 和实际运行环境仍需独立核对。L0 供应商限制及真正进入 L2 仍未验证。
- dpkg 未发现已安装的 QEMU 或 libvirt 包，相关二进制查询无结果。APT 模拟可解析 qemu-system-x86 和 qemu-utils，候选版本为 1:8.2.2+ds-0ubuntu1.18，模拟显示会新增 QEMU 组件、SeaBIOS 及运行库。此版本来自服务器现有索引，审批时以新的模拟事务为准。
- 内存总量 7939 MiB，可用 5942 MiB，Swap 为 0。扣除提议的 QEMU 进程硬上限 2816 MiB 后，采样时约剩 3126 MiB。四个 1 秒增量样本中 CPU 空闲约 97%–99%，I/O wait 和 steal 均为 0。八个运行中容器的瞬时 CPU 合计约 2.91%，内存合计约 1325 MiB，Block I/O 为累计快照。上述数据未覆盖业务高峰。
- sysstat 12.6.1-2 已安装，但采集定时器禁用，日志目录为空。现场未取得最近七天的 CPU、内存、I/O、容器峰值或磁盘增长序列。外部监控是否存在尚待管理员提供，不以瞬时采样代替。
- 根盘可用 8.59 GiB，/data 可用 9.23 GiB。/data50 挂载自 /dev/vdc1，ext4，目前可用 36.76 GiB，空闲 inode 3,063,579，已用约 7%。Docker 和 containerd 的运行数据分别绑定挂载到同盘的 /container-storage/docker 及 /container-storage/containerd。挂载选项为 rw,relatime，ext4 特性列表没有 quota 或 project。当前没有证据表明能对共享盘单独目录执行项目硬配额。
- 防火墙命令报告 iptables 1.8.10 的 nf_tables 后端，nftables 有 IPv4/IPv6 filter 和 NAT 表，UFW inactive。存在业务网桥、上联网卡及 Tailscale 接口。Docker 业务网段包括 192.168.0.0/20、192.168.16.0/20、192.168.32.0/20 与 10.223.11.0/24 至 10.223.14.0/24。已只读核对监听表和 IPv4/IPv6 路由。拟采用无网卡与本地串口，无需分配宿主子网或监听 TCP/UDP 端口。

## 容量决策与后续审批

共享盘预算按「审批时可用空间 − 业务保留 − 计划期间业务增长 − 其他预留」计算。用本次实测 36.76 GiB 和建议的 20 GiB 业务保护线计算，**扣除历史增长和额外预留前，理论上限为 16.76 GiB**。若 QA 总占用上限为 16 GiB，只给业务增长和其他预留留下 0.76 GiB。12 GiB 客体虚拟容量还要加镜像、日志、快照和容器制品，因此本轮共享盘批准预算为零。优先使用独立测试盘。正式审批时另行确认空间告警、I/O 和可用内存停止条件，按初次评估清单逐项签核。

1. 由管理员提供最近七天外部监控导出及预定非特权账户名称。取得授权后用该账户首先核对 id 和设备 ACL，再执行下面的 API 版本检查。
2. 单独批准最小 QEMU 安装事务、测试盘或专用存储、离线镜像获取和验证，以及试启动窗口。启动前保留八个容器指标与监听、路由、网桥基线。
3. 首轮仅批准 2 vCPU、2 GiB、12 GiB 虚拟盘候选配置。宿主 QEMU 进程硬限制按 2816 MiB 预算，使用 KVM 显式加速、无虚拟网卡及本地串口。16 GiB 虚拟盘及完整 SaaS 编排需单独评估。
4. 发生资源越线或业务异常时停止 QA 单元并复测八个业务容器，保留测试日志。新增包、存储和镜像按首轮回滚清单分别清退。

```sh
# 管理员把 qa-account 替换为已存在且已批准的运行账户
sudo -u qa-account -- id
sudo -u qa-account -- python3 -c 'import os,fcntl; fd=os.open("/dev/kvm",os.O_RDWR); print(fcntl.ioctl(fd,0xAE00)); os.close(fd)'
```

未安装软件、创建虚拟机、改动网络与存储或重启业务。本次复核结束，等待审批。

---

## 02B-4S-5A 首轮可行性评估

## 首轮评估记录

**No-Go，当前不建议在本机创建测试虚拟机。** 已知资源来自用户，服务器尚未完成 SSH 只读核查，缺少目标运行账户的 KVM 访问证据、业务高峰资源记录，以及容器盘容量和 I/O 预算。若这些条件在复核后成立，可重新申请创建审批。

| 项目 | 用户提供的现状与评估 |
| --- | --- |
| 主机与 KVM | Ubuntu 24.04.1 LTS，运行于 KVM，8 vCPU，暴露 Intel VT-x 和 /dev/kvm。QEMU、libvirt、内核、设备访问权限及 L0 限制均未实测。即使 root 可读取设备，也应验证最终非特权运行账号。 |
| CPU 与内存 | 2 vCPU 占名义核数四分之一。按最近提供的 5.4 GiB 可用估算，扣除 2 GiB 客体内存及 0.75 GiB QEMU 和相关开销预算后，约剩 2.65 GiB，且无 Swap。仅凭静态值无法排除峰值争用、宿主 steal 或 OOM。 |
| 磁盘 | 根分区约 8.6 GiB，/data 约 9.3 GiB，均不适合存放测试磁盘。用户报告 /dev/vdc1 上的容器盘剩余 37 GiB，Docker 与 containerd 通过绑定挂载共用该盘。实际挂载映射、配额支持、inode 和增长速度待核实。 |
| 网络 | 当前端口、网桥、子网和防火墙后端未实测。读取本机监听表与 Docker 网络配置即可核对冲突。 |

## 只读核查清单

在确认正确的 SSH 入口和主机指纹后执行。仅返回必要的资源信息，容器可使用本地编号脱敏。

```sh
cat /etc/os-release
uname -r
systemd-detect-virt
lscpu
stat -c '%A %U %G %n' /dev/kvm
id
cat /sys/module/kvm_intel/parameters/nested 2>/dev/null
lsmod | awk '$1 ~ /^kvm/'
dpkg-query -W -f='${Package} ${Version} ${db:Status-Status}\n' 'qemu*' 'libvirt*' 'virtinst' 2>/dev/null
command -v qemu-system-x86_64 qemu-img virsh virt-host-validate
free -h
swapon --show
uptime
vmstat 1 10
cat /proc/pressure/{cpu,memory,io}
df -hT / /data /data50
df -i / /data /data50
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS
docker info --format '{{.DockerRootDir}}'
for p in /var/lib/docker /var/lib/containerd /data50; do findmnt -T "$p" -o TARGET,SOURCE,FSTYPE,OPTIONS; done
docker ps --format '{{.Names}}'
docker stats --no-stream --format '{{.Name}} {{.CPUPerc}} {{.MemUsage}} {{.BlockIO}}'
docker ps -q | xargs -r docker inspect --format '{{.Name}} memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}} cpuset={{.HostConfig.CpusetCpus}}'
ip -br address
ip route show table all
ip -6 route show table all
ss -lntu
docker network ls -q | xargs -r docker network inspect --format '{{.Name}} {{.Driver}} {{json .IPAM.Config}}'
iptables --version
nft list tables
ufw status
```

已有程序可直接执行版本查询。优先从既有监控或 sysstat 保留数据读取最近 7 天含业务高峰的 CPU、steal、内存低点、I/O 延迟和容器盘增长量，短时 vmstat 只能描述采样窗口。核对 containerd 的运行参数和已存在的配置中 root 字段，避免导出完整配置或密钥。设备检查可由目标账户用 Python 以 O_RDWR 打开 /dev/kvm，并调用 KVM_GET_API_VERSION（0xAE00，应返回 12）。它不创建 VM。L1 的 vmx 标志、nested 参数及设备 ioctl 只是先决证据，L0 运营方策略及实际 L2 启动仍需独立确认。 [Linux KVM 嵌套虚拟化文档](https://cdn.kernel.org/doc/html/latest/virt/kvm/x86/running-nested-guests.html)

## 后续部署操作及审批

建议单独挂载测试盘，如 /srv/globallead-qa，使用独立非特权账户和受限 KVM 设备访问。首轮仅运行 Ubuntu 24.04 的专项服务，目标 2 vCPU、2 GiB 客体内存、12 GiB 虚拟盘。16 GiB 和完整 SaaS 镜像编排分别重新评估。建议对 QEMU 使用 CPUQuota=200%、MemoryHigh=2304M、MemoryMax=2816M、MemorySwapMax=0，并按设备配置低 I/O 权重。审批前确认生效的 cgroup 控制器和历史峰值余量。监控内存、CPU steal、I/O 和八个容器的延迟及重启计数。建议剩余可用内存低于 2 GiB 或观察到新增内存压力、I/O 超标或容器异常时停止 QA，由业务负责人确认阈值。

若必须共享容器盘，候选目录为 /data50/globallead-qa/kvm，经 findmnt 核对后限定独立项目配额。以所有 QA 可写数据合计 16 GiB 为硬上限进行首轮规划，包括 qcow2、快照、日志与镜像暂存，单镜像虚拟容量不等于分区配额。以报告的 37 GiB 估算，最坏写满配额后约剩 21 GiB，尚未扣除业务同期增长。建议剩余空间 24 GiB 告警、20 GiB 停止 QA，inode 紧张亦停止。无可验证的硬配额或历史增长余量时，选独立盘或独立 Linux QA 服务器。

| 操作 | 具体变更与八个容器的影响 | 回滚与审批 |
| --- | --- | --- |
| 安装 QEMU | apt 写包数据库与根盘，解包占 I/O，维护脚本可能启动服务。先审查模拟安装、下载量、依赖和服务触发。优先最小 QEMU 包集合，省去 libvirt 网络服务。 | 单独审批安装。记录新增包和配置。回滚只撤销本次新增且无别人依赖的项，单独审查卸载，避免 autoremove。 |
| 分配测试存储、创建磁盘 | 新增挂载或目录、配额与磁盘文件，可能争用共享盘。任何新盘、挂载或配额配置均先核对设备身份和业务路径。 | 单独审批存储与建盘。停止客体后归档或删除明确属于 QA 的文件，撤销新增配额或卸载专用盘。 |
| 取得系统镜像和依赖 | 在获准的下载环境获取 Ubuntu 24.04 镜像及离线制品，验证官方哈希及签名后导入专用存储。占用暂存空间与 I/O。 | 单独审批下载来源、导入和暂存位置。回滚移除本轮导入的制品。 |
| 启动及停止 VM | QEMU 创建进程、cgroup 和本地串口，使用 KVM、共享 CPU、内存与 I/O。先空载检查，再逐项启动实验服务。 | 单独审批启动与测试时段。优先客体正常关机，超时再终止 QA 单元，保留日志并验证八个容器运行与业务指标。 |
| 虚拟网络 | libvirt NAT 可创建 virbr、dnsmasq、转发与防火墙规则。桥接或 TAP 路径可能改变宿主链路及地址配置。QEMU user 网络也提供客体到外部的路径。 | 本方案采用无虚拟网卡启动，无需这些宿主网络改动。变更拓扑须另行审批。 |

## 断网启动与客体实验

拟用显式 `-accel kvm -cpu host -smp 2 -m 2048 -nic none -display none -monitor none`，配置本地串口和明确的测试块设备。使用经验证的只读安装介质或离线种子盘，关闭客体网卡和共享目录接入，避免配置 VNC、SPICE、端口转发、TAP 或默认 NAT。启动后从串口检查客体仅有回环接口，核对宿主的监听端口、网桥、路由和防火墙差异。 [QEMU 启动参数文档](https://www.qemu.org/docs/master/system/qemu-manpage.html)

在虚拟机内部以 network namespace、内部 veth 与客体防火墙构建网关、采集器、受控 DNS、合成 HTTP/TLS 源站和禁止访问的服务。使用专用测试域和私有测试 CA。验证证书、SNI、Host、超时、授权撤销、请求计数、禁止地址与越界重定向的拒绝，并用客体侧日志复核。实验流量仅在客体内部，后续攻击性测试须另行审批。保持 GlobalLead AI 的真实采集关闭。

## 首轮 SSH 探测记录

对用户提供的两个候选端口仅执行 SSH 主机密钥探测。22 返回 ED25519 指纹 `SHA256:DSSeiNBfZvrNtQPV2pfD4SncrcXr4BYHcphwgLecFl8`，40874 未返回 SSH 主机密钥。本机未找到可用于核对该主机的既有可信指纹。探测所得指纹由远端自行提供，须通过服务商控制台或既有可信记录核对。未发送 root 凭据或执行远程命令。下一轮只读审查可使用已核验的 SSH 入口，或由服务器管理员返回上面的脱敏输出。
