# GlobalLead AI V4 部署交接

## 部署状态

V4 应用代码来自 codex/globallead-v4 的 07a1232。Git 归档 SHA-256 为 97bd2035fecfa1904e2fb73a1384cc3523ce4e18bc935155e8932f3c7223ae2d，已在独立 QA 主机校验并解压到 /opt/globallead-mvp-releases/07a1232。

部署目标为 47.114.117.145 的 /opt/globallead-mvp，Compose 项目为 globallead-mvp。Workbench CLI 1.0.6 使用替换后的凭据验证通过，并用于构建及切换。直接 SSH 控制连接尚未验证通过。服务器固定 ED25519 指纹为 SHA256:q2MA/vRXP4gCKmkJOr9FnUo0U8hWXzhTX1Q0RB6wBdI。

2026-11-25 切换完成。数据库版本从 0012 升至 0013。API 健康检查通过，Web、Worker 和 Dispatcher 正常运行。现有 PostgreSQL 和 Redis 容器及持久化卷继续使用，原 DeepSeek 凭据挂载和开放数据快照保留。

Docker Hub 拉取超时后，QA 构建复用现有 V3 基础镜像。API 和 Worker 沿用 QA 已有抽取依赖，补入校验后的 PyYAML 6.0.4 纯 Python 模块。Web 在 QA 主机重新构建。运行镜像使用标签 v4-07a1232-qa。原六个 Compose 配置层之后追加 infra/mvp-v4-07a1232-qa.compose.yaml。

## 备份与回滚

切换前备份为 /opt/globallead-mvp-backups/v4-precut-20261125T051647Z，包含数据库归档、配置、原镜像标识和校验清单。数据库归档目录可读取，SHA-256 校验通过。第一次备份保留在 /opt/globallead-mvp-backups/v4-20261125T044636Z。

服务健康检查失败时，使用原六个 Compose 配置层和原镜像重建 API、Web、Worker 和 Dispatcher。迁移 0013 为新增表，应用镜像回退可保留该表。若需要恢复数据库内容，先将归档恢复到独立数据库校验，再安排切换并处理切换后产生的业务写入。

## 体验站验收

- 从原 [HTTPS 体验站](https://47.114.117.145/login) 登录通过。容器内的 API 健康端点和 Web 登录页面均返回成功。SSH 隧道本轮未复验。
- 10 个模板目录、HTML 自动选择与解析、自定义草稿 v1、v2 的保存及复用均通过。 [模板中心截图](mvp-evidence/v4-live-templates.png)
- 德文词 Zylinderblock 命中汽车零部件知识库并返回六语术语与 HS 候选。 [知识库截图](mvp-evidence/v4-live-knowledge.png)
- DeepSeek 模板草稿接口返回 200，并返回通过约束校验的字段。自动路由的常规和深度请求分别返回 deepseek-flash 和 deepseek-v4-pro，供应商分别报告 4,685 和 5,684 Token。
- 开放数据发现返回 50 家候选，响应标记为 Wikidata 快照。选择 ZF Friedrichshafen AG 继续验证，GLEIF 返回 LEI，行业评分返回三条证据。人工确认后 CRM 操作返回 200。随后使用一条证据及 DeepSeek Flash 保存英文开发信草稿。 [行业评分截图](mvp-evidence/v4-live-industry-score.png)
- 体验站用量页 API 返回累计 12 次模型调用，人民币估算为高峰 ¥0.194121、低峰 ¥0.0970605，已报告缓存命中率为 0%。这些数字包含此前调用。

## 待完成

真实 DeepSeek 企业搜索及授权企业官网采集仍待确认许可与联调，企业知识库增量更新、跨批去重、分析复用、批量任务以及商业原型全面接入仍待交付。海关数据中心归 V5。没有从部署验收流程发送邮件。
