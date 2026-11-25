# 02B-4S-5B 供应链审计

> 本文按时间保留记录。当前结论以末尾 R3 复验更新为准。

本轮从 Docker Hub Official Images 拉取 PostgreSQL 和 Redis，以返回并经本地镜像检查的摘要启动容器。TLS 试验使用 QA 已缓存的 Python 镜像。

| 镜像 | 镜像仓库摘要 |
| --- | --- |
| postgres:16-alpine | `sha256:f2f98726820d0342055351c6e9d36e705f5bfffb3dd53ff556325114b08afb6d` |
| redis:7-alpine | `sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe` |
| python:3.12-slim | `sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b` |

开发环境未发现 Trivy 或 Grype 可执行文件，未验证可用的受信离线漏洞库。本轮未执行 CVE 扫描，无法判断是否存在未处理的高危漏洞。没有向外部扫描平台上传代码、镜像或依赖清单。镜像摘要只能提供内容身份。

Level 3 仍需用受信工具和带日期的漏洞库扫描 API、Worker、Fetch Worker、Gateway、Web、基础镜像及实际发布工件中的 Python 和 Node.js 依赖，并记录 CVE、适用性、修复验证和例外审批。

## 2026-11-24 新 QA 主机复验

新 QA 的 Docker Hub 直连超时，通过 AWS Public ECR 的 `docker/library` 镜像路径获取并匹配了上述三个不可变摘要。该主机仍未完成 CVE 扫描。

## R2 漏洞扫描结果

已使用校验发布摘要的 Trivy 0.76.2。官方 Aqua 漏洞库 schema 2 更新时间为 2026-11-24 07:08:30 UTC。Ubuntu 使用断网命名空间扫描本地镜像归档，Windows 使用本地 Docker 镜像及离线扫描模式。未提交私有工件到第三方扫描平台。

| 已扫描镜像 | Critical | High |
| --- | ---: | ---: |
| Ubuntu QA Worker 与 Authority 运行镜像 | 0 | 54 |
| Ubuntu QA Python 基础镜像 | 0 | 54 |
| Ubuntu QA Redis | 0 | 0 |
| Ubuntu QA PostgreSQL | 1 | 26 |
| 本地回归 API | 0 | 54 |
| 本地回归 Worker 与 Authority | 0 | 54 |
| 本地回归 Fetch Worker 与 Gateway 共用镜像 | 0 | 54 |
| 本地回归 Web | 1 | 43 |

PostgreSQL 镜像的 `gosu` 含 Go 标准库 v1.24.6，Trivy 标记 CVE-2025-68121，列出的修复分支包括 1.24.13 和 1.25.7。Web 镜像中的 Debian `zlib1g` 1:1.2.13.dfsg-1 被报告为 CVE-2023-45853，本次数据库未列该镜像发行版的修复版本。计数为报告条目，按镜像分别统计。适用性、可达性和修复版替换仍待验证。供应链审查未通过。

Ubuntu 原始报告保存在 `.local/qa47-r2-evidence/image-*.json`，本地 Docker 报告在 `.local/qa47-trivy/r2-*.json`。以上取代先前的“未扫描”结论。[Trivy 数据库来源](https://trivy.dev/docs/latest/configuration/db/)

## R3 定点修复与复验

R3 核验 PostgreSQL 镜像的 gosu 1.20 编译于 Go 1.24.6，处于 CVE-2025-68121 报告工具链范围。入口实际仅在启动时调用 gosu 切换身份并 exec PostgreSQL。上游源码和镜像符号抽查未发现受影响的 TLS 会话恢复路径。此系可达性判断，镜像构建版本未修复，例外未签批。[Go 漏洞公告](https://pkg.go.dev/vuln/GO-2026-4337) · [gosu 1.20 入口源码](https://raw.githubusercontent.com/tianon/gosu/1.20/main.go)

Web 镜像安装 Debian bookworm zlib1g 1:1.2.13.dfsg-1，包清单及常用运行目录未发现 MiniZip。Debian 说明该发行版的 zlib 二进制包未构建受影响的 contrib/minizip。按检查的工件判定该条扫描发现不适用，镜像未修改。[Debian 漏洞跟踪](https://security-tracker.debian.org/tracker/CVE-2023-45853)

API、Worker、Gateway 的重复 High 来自共同 Debian 基础层。原报告 54 条对应 14 个不同 CVE，逐条包版本和厂商修复状态整理为 common-high.csv。util-linux 家族占多数，同时包含 SQLite、OpenSSL 等运行库。可用修复和利用条件需要分别核对，不能以 QA 隔离替代生产处置。

Trivy 0.76.2 使用已核验的 2026-11-24 Aqua 数据库离线重扫 R3 Authority、API、Worker，以及未改动的 Fetch/Gateway 和 Web 镜像。共同 High 仍是 54 条。Debian zlib1g 的 CVE-2026-85091 已查到 1:1.3.dfsg+really1.3.1-1+deb13u1 修复版本，候选镜像构建下载 Debian 索引超时，未升级实际交付镜像，也没有候选重扫结果。没有批准任何例外，供应链仍未完成准入。
