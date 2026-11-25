# 02B-4S-5A 本地镜像验证与业务监控准备

生产服务器部署审批暂停。本轮在 Windows 开发机核查制品和工具，没有使用业务服务器运行采样或部署。

## 本地镜像证据

固定版本为 Ubuntu Minimal 24.04 AMD64 20261105，官方将该制品标为 QCOW2 UEFI/GPT。gpgv 验证 SHA256SUMS 的分离签名通过，签名完整指纹为 D2EB44626FDDC30B513D5BB71A5D6C4C7DB87C81，与 Canonical 文档一致。该签名清单记录的镜像 SHA-256 为 406630c08b5e545fcc7209854b129d47e3af822db128c9f19336593b5a2d3fe0。清单、公钥、分离签名和下载文件位于工作区 .local/02b-4s-5a-local-image。 [固定发布目录](https://cloud-images.ubuntu.com/minimal/releases/noble/release-20261105/) · [Canonical 验签说明](https://ubuntu.com/docs/public-images/public-images-how-to/verify-image-checksum/)

开发机未找到 QEMU、qemu-img 或 OVMF，WSL 仅列出 Docker Desktop 发行版，已有镜像中没有 Ubuntu Noble。没有启动客体。6 GiB RAW 是否可启动、根分区扩容、测试工具占用、客体剩余空间和启动日志均未验证。

离线复验材料及顺序：

1. 仅使用完整 SHA-256 与已验签清单一致的镜像。保存 qemu-img info --output=json --backing-chain 输出，核对外部 backing 和数据文件。
2. 在获准的开发环境生成单一 6 GiB RAW，记录文件逻辑大小及分配大小。用配对的 OVMF CODE 只读文件、专用 VARS 副本、串口和 -nic none 启动。NoCloud CIDATA 只读 ISO 包含带唯一 instance-id 的 meta-data、user-data 和禁用联网的 network-config。关闭 package_update、package_upgrade、SSH 密码认证。使用批准的本地串口身份。
3. 保存启动日志及 lsblk -b、findmnt /、df -B1 / 输出，确认 growpart 和根文件系统扩容。用只读载荷 ISO 导入版本与架构匹配的离线工具。优先复用已有 iproute2、Python 3 和 OpenSSL，仅补充缺少的 DNS 查询组件。用内部命名空间和合成 HTTP、TLS、DNS 服务验证，记录安装前后余量和写入峰值。客体关机后保存 RAW SHA-256 和证据。

## 业务服务器 SSH 采样提案

脚本为 infra/capture-qa-host-metrics.sh，Shell 语法检查通过，未执行采样。拟通过已知主机密钥及已批准的只读身份，使用一条 SSH 会话从 stdin 提交脚本，stdout 只写开发机 .local/qa-monitoring。每 60 秒读取 CPU 原始计数、内存、资源压力、设备 I/O 计数和磁盘空间，每五个周期额外做一次现有 Docker 容器状态、重启次数和资源快照。10080 个周期加命令耗时约七天，使用 UTC 时间戳计算速率，保留缺样。容器 ID 以哈希前缀替代，不收集名称、地址、镜像标签、环境变量、命令或日志。

预估每天 1–3 MiB 输出，开发机预留 32 MiB。大部分采样是短时 /proc 及 df 读取，Docker 快照为主要查询开销，命令均设超时，实际 CPU 和延迟影响尚待获批后观察。建议批准时先确认头 15 分钟观察窗口，查询超时、业务指标异常或任一生产容器异常时停止。Ctrl+C 或关闭指定 SSH 会话，服务器端在下一次写入已关闭的管道时退出，不设置自动重连、定时器或常驻进程。

获批后，开发机可用以下命令。替换接口信息为已核验的入口及获准的只读身份，保留严格主机密钥校验。

```powershell
New-Item -ItemType Directory -Force .local/qa-monitoring | Out-Null
$log = Join-Path .local/qa-monitoring ("sample-" + (Get-Date -Format yyyyMMdd-HHmmss) + ".log")
(Get-Content -Raw infra/capture-qa-host-metrics.sh).Replace("`r","") | ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o UpdateHostKeys=no -o ServerAliveInterval=15 -o ServerAliveCountMax=3 -p PORT ACCOUNT@HOST 'sh -s' | Out-File -Encoding utf8 $log
```

## QEMU + OVMF 事务审查

R3 只读证据为新增 21 个包、升级 libacl1、移除 0 个包，固定旧 libacl1 后 acl 依赖无法求解。APT 模拟没有运行维护脚本及触发器。共享库的文件替换、进程重新加载、服务重启动作和回退仍需在同版本同依赖基线的非生产 Ubuntu 环境实测。现有开发环境缺少此类基线，本轮未复演该安装事务。生产安装审批继续暂停。 [Ubuntu acl 依赖](https://packages.ubuntu.com/noble/acl) · [Noble 更新源 acl](https://packages.ubuntu.com/source/noble-updates/acl)

后续分别审批开发机隔离客体及同版本安装复演环境、指定账号和窗口下的连续 SSH 采样。当前未取得业务峰值。

## 补充实测与校验工具

两个 Canonical 端点的整文件下载都在完成前超时。两份残片的 QCOW2 v3 头一致，报告虚拟容量 3,758,096,384 字节（3.5 GiB）、backing 偏移与长度为零，外置数据特性位未设置。这是未完成文件的头部读数，不能当作整镜像容量及 backing 验收。

infra/qa-image-evidence.py 固定要求 259,981,312 字节，并核对已验签的 SHA-256 后才读取 QCOW2 头。已验证它会拒绝 4096 字节的分段样本。此检查可作为 qemu-img 检查之前的制品验收，不能生成启动、文件系统扩容或工具安装证据。

官方端点确认支持 Range 请求，固定对象长度为 259,981,312 字节。分段重试亦遇超时，至少一段收到 7,749,632 / 8,388,608 字节后停止。最终未交付通过完整摘要验证的镜像或启动盘。下载残片保留在本地忽略目录，可供后续续传。
