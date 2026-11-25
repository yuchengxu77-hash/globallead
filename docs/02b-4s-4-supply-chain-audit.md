# 02B-4S-4 供应链审计

本次新增文件使用现有 Python、Redis 客户端和镜像依赖。既有本地盘点见 [依赖清单](02b-4s-dependency-inventory.md)。本次未执行 CVE 扫描。仍需获准的离线扫描工具、带版本和日期的漏洞库，以及 API、Worker、Fetch Worker、Gateway、Web、基础镜像和应用依赖的本地扫描。漏洞编号、严重度、可利用性和修复版本均未确认。镜像及依赖资料未发送给外部扫描服务。

## 本地镜像标识

```text
sha256:7b228b803c72311ace684bc4cf1d747b7901461cf5514b4960ad89419b5c9b32 globallead02b4s2-api:final-qa
sha256:24f95538ec8fee7d25f0eedc25cdf891ae1070ef6494abc8d4be2f077ca09315 globallead02b4s4-worker:qa
sha256:5be08e1f5f4f625016c4a38de2777ec9943fcba81987d54cac4e68393896ced9 globallead02b4s4-fetch:qa
sha256:5341cc5f9cc88efe01ecc6b04fba765651d13072b444ee63dbcd6412feb8fef4 globallead02b4s2-web:final-qa
sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b python:3.12-slim
sha256:dc26ae92c9fb15cf6b1d63e20f0944b2efe0f115b20e00be48fb23fceb061c54 node:24-bookworm-slim
```
