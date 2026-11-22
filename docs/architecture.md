# 技术架构

```text
浏览器 → Next.js → FastAPI → PostgreSQL

Celery Worker ↔ Redis
```

Next.js App Router 提供简体中文界面，TypeScript、Tailwind CSS 与源码式 shadcn/ui 组件构成前端基线。页面文案集中在导航、页面与演示模块，根布局声明 `zh-CN`，后续可将文案迁移到语言资源并加入 locale 路由。

浏览器请求同源 `/api/v1/*`。Next.js 转发至服务端 `API_INTERNAL_URL`，传递认证 Cookie 和安全校验标头。所有持久化和组织授权由 FastAPI 管理。Compose 先等待数据库就绪，再运行一次 Alembic 迁移，等 API 健康后启动 Web。Worker 使用 Redis 的 `globallead` 队列，接受 JSON 序列化。

## API

| 方法与路径（前缀 `/api/v1`） | 用途 |
| --- | --- |
| GET /health | 查询数据库连通性，失败时返回 503 |
| GET /docs | Swagger UI |
| POST /auth/login | 验证口令并设置会话 Cookie |
| GET /auth/me | 返回当前账号、组织和角色 |
| POST /auth/logout | 撤销当前会话 |
| GET /companies | 关键词 `q`、页码 `page`、页大小 `page_size` |
| POST /companies | 创建企业 |
| GET /companies/{id} | 读取企业 |
| PUT /companies/{id} | 更新企业字段 |
| DELETE /companies/{id} | 删除企业 |

企业关键字对名称、域名、国家或地区、行业进行不区分大小写的子串匹配。页码起始值为 1。响应包含 `items`、`total`、`page` 和 `page_size`。域名重复为 409，参数校验失败为 422。缺少有效会话为 401，组织外企业 ID 返回 404。

## 安全边界

管理员命令在数据库事务内创建组织和账号，密码经 Argon2id 哈希。浏览器持有随机 256 位会话令牌，数据库只存令牌的 SHA-256 摘要和过期时间。会话固定 12 小时，登录轮换请求携带的已有会话，退出在数据库撤销当前会话。Cookie 使用 HttpOnly、SameSite=Lax，HTTPS 环境启用 Secure 和 `__Host-` 前缀。写操作需要自定义请求标头，API 未开放跨域凭证访问。

企业归属由登录用户推导，查询和写入均在其组织范围内。当前角色字段为后续扩展预留，基础企业操作是组织成员权限。Compose 默认仅监听本机地址。对外部署前需要在 HTTPS 入口配置登录速率限制和请求大小限制，并设置会话清理策略和日志审计。部署凭证与将来第三方 API 密钥通过服务端配置或密钥管理系统提供。

## 后续任务接口约定

拟在 `/api/v1/search-jobs` 提交任务并读取组织内的任务列表与详情。API 将返回内部 UUID 和任务状态，状态枚举为 `queued`、`running`、`completed`、`failed`。持久化任务与投递队列的可靠性、任务幂等和结果归属应在接入真实任务时实现。
