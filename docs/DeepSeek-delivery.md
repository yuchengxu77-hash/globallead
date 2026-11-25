# DeepSeek 体验版交付

> 当前交付状态以末尾的联网获客续做和复验记录为准。

## 本次实现

- 管理员可查看 DeepSeek 状态和执行模型列表连接测试。凭据仅从后端文件读取。OpenAI 兼容客户端固定使用 `https://api.deepseek.com`，拒绝跳转。
- 管理员在启用后可以明确选择 Flash 或 V4 Pro 及思考模式，对已筛选的合成证据试算评分，或生成英文草稿。评分使用既有规则，模型只选择有证据支持的条目。草稿调用只发送显式输入的产品名称、说明及语气，联系人称呼与签名在本地补齐。
- DeepSeek 操作没有固定的应用 Token、并发或金额拒绝阈值。草稿和评分按任务动态请求合理输出，响应仍受接口及业务格式约束。分析预览返回供应商实际 Token 字段和按用户提供的两档人民币单价计算的估算。供应商数据缺失时费用为未知。既有非 DeepSeek 任务规则及 SaaS 权限保持适用。
- 当前路径使用 Chat Completions JSON。真实搜索、图片、流式输出、工具执行、自动路由、Celery 批量、暂停和继续、跨任务用量账本、后台可编辑单价及可选额度未完成。分析结果是显式预览，草稿会存储到原有工作流。官方的供应商能力不等同于当前项目已实现。 [模型与价格](https://api-docs.deepseek.com/quick_start/pricing/) · [Responses 能力](https://api-docs.deepseek.com/guides/responses_api/) · [独立搜索接口](https://api-docs.deepseek.com/guides/search/)

## 凭据与启用

独立 Ubuntu MVP 默认关闭真实 AI，原公网采集、真实邮件和支付均保持关闭。使用新的 DeepSeek Key，勿发送到聊天、Git 或浏览器。部署目录为 `/opt/globallead-mvp`。管理员可在该服务器的交互 Bash 中不回显录入：

```bash
cd /opt/globallead-mvp
umask 077
mkdir -p secrets
read -rsp 'New DeepSeek API key: ' ds_secret
printf '\n'
if [ -n "$ds_secret" ]; then
  printf '%s' "$ds_secret" > secrets/deepseek.key
  chown 10001:10001 secrets/deepseek.key
  chmod 0400 secrets/deepseek.key
fi
unset ds_secret
```

明确启用时才加载可选的 `infra/mvp-deepseek-live.compose.yaml`。该配置为 API 添加出站网络，数据库、Worker 和 Web 仍使用既有内部网络，API 无宿主发布端口。先检查密钥文件存在并设置 `MVP_DEEPSEEK_SECRET_FILE=/opt/globallead-mvp/secrets/deepseek.key`，再将启用文件添加到命令的最后一层：

```bash
MVP_DEEPSEEK_SECRET_FILE=/opt/globallead-mvp/secrets/deepseek.key \
docker compose -p globallead-mvp -f compose.yaml -f infra/mvp-qa.compose.yaml \
  -f infra/mvp-deepseek-images.compose.yaml -f infra/mvp-deepseek-live.compose.yaml \
  up --no-deps --no-build --pull never -d api
```

去掉最后一层启用文件并以同样命令重建 API，即可使真实 AI 恢复关闭。启用后在系统设置执行连接测试，再对合成任务发起模型调用。用量可能按账户实际规则收费。联网搜索还需单独验证账户能力与商业使用权。


## 部署与验证

已在独立 QA 上仅更新 API 和 Web。健康检查成功，两个容器均未发布端口。通过 SSH 隧道验证未登录返回 401、管理员可看到 DeepSeek 设置、无密钥时连接测试禁用。前端生产构建、TypeScript 检查及 23 项后端定向测试通过。未生成任何真实 DeepSeek 请求或费用，未验证账户模型权限或商业搜索权限。

[系统设置截图](mvp-evidence/deepseek-settings.png)

## 联网获客续做

独立官方 Search API 返回的候选进入原 AI 客户搜索页，按规范化域名与来源链接去重，并可展开标题、摘要和来源。页面将这些条目标为待核验候选。应用不直连来源网站，不自动建立正式 CRM 记录。搜索的两个服务器标记 `DEEPSEEK_SEARCH_ENABLED` 和 `DEEPSEEK_SEARCH_USE_APPROVED` 默认关闭。开放平台条款未赋予使用第三方网页内容所需的一切权利，当前尚无法确认本账户的接口权限或具体来源商业许可。 [搜索接口](https://api-docs.deepseek.com/api/search/) · [开放平台条款](https://cdn.deepseek.com/policies/en-US/deepseek-open-platform-terms-of-service.html)

生成开发信时可以明确确认允许向供应商发送所选证据摘录，后端复用已有组织、候选及证据用途检查。模型获得获准摘录和产品信息，联系人称呼及发信人签名仍在本地组合。未授权证据不会进入提示词。

已完成成功操作的组织级用量记录，复用 PostgreSQL 原有审计表，无新增迁移。管理员可读取 `GET /api/v1/deepseek/usage`，包括模型次数、Tokens、已报告的命中率、峰值与空闲两档估算、缓存节省及搜索计次。此账本覆盖业务成功完成的请求，无法代表供应商完整账单；上游成功后业务失败和退款未覆盖。未通过真实模型验证缓存率，也没有 98% 的实测结果。批量调度、暂停取消、动态路由与后台用量图表仍未完成。

聊天中出现过的凭据未用于运行或留存。撤销后按前文配置新 Key。启用并完成账户验收时，可从已配置的 API 容器运行：

```bash
docker exec -i globallead-mvp-api-1 python - <<'PY'
from app.deepseek import available_models, complete_json
print("available:", available_models())
for model in ("deepseek-flash", "deepseek-v4-pro"):
    answer = complete_json('Reply only with JSON {"ok":true}.', {"test": "synthetic"},
                           model=model, thinking=False, output_tokens=128)
    print(model, "responded", answer.usage)
PY
```

续做版本已更新独立 QA 的 API 和 Web。数据库及 CRM 数据保留，未启用原公网采集、真实邮件或支付。25 项后端定向测试和前端生产构建通过。SSH 隧道浏览器复验通过，包含管理员设置、搜索关闭态、服务端拒绝及空用量账本。没有产生真实模型或搜索请求。

[联网搜索入口截图](mvp-evidence/deepseek-search.png) · [设置截图](mvp-evidence/deepseek-settings.png)

## 网页密钥入口

独立 QA 可通过管理员专用入口配置。以 `mvp-admin@example.com` 登录，进入「系统设置 → DeepSeek 配置」，填入新 Key 后保存，再测试 API 连接。使用本机 SSH 隧道打开网站即可，录入和更换密钥不需要在服务器执行命令。

密钥仅保存在独立服务器的权限受限目录。界面和 GET API 均不显示明文，其他组织管理员不能写入该凭据。联网搜索仍需单独启用和核对商用许可。 [网页入口截图](mvp-evidence/deepseek-admin-key.png)

## 2026-11-24 部署复验

| 验收项 | 实际结果 |
| --- | --- |
| 独立 QA 部署 | 更新 API 和 Web。健康检查返回 HTTP 200，数据库状态正常。两个容器均无宿主发布端口。 |
| 网页录入 | 浏览器验证管理员可见密钥输入框，输入内容遮蔽。未登录访问配置状态返回 HTTP 401，格式无效的密钥返回 HTTP 422，响应未回显输入。 |
| 保存后状态 | 用户通过网页保存后，管理员状态接口返回 HTTP 200，确认服务端已配置密钥。 |
| DeepSeek 鉴权 | 网站连接测试返回 HTTP 200，模型列表包含 `deepseek-flash` 和 `deepseek-v4-pro`。 |
| 自动化检查 | 密钥相关后端测试 6 项通过，前端生产构建及 TypeScript 检查通过。 |
| 真实业务调用 | 本轮仅调用模型列表。Flash 和 Pro 的生成、评分、英文开发信效果，以及 Token、缓存和费用统计均待实测。 |
| 联网搜索 | 状态接口确认关闭。账户搜索权限及数据商业使用许可尚未验证。 |

当前可通过本机隧道打开[系统设置](http://127.0.0.1:15300/settings)，由管理员在「DeepSeek 配置」中更换密钥并复测连接。报告中的输入框截图拍摄于录入前。 [管理员设置截图](mvp-evidence/deepseek-admin-key.png)
