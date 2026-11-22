# 03B 邮件服务交接

Gmail 后续发送使用 MIME 和 base64url 编码，按发送用途评估 `gmail.send`。仅在获批同步场景增加读取范围。使用 watch 和 Pub/Sub 触发 history.list，保管 historyId 并准备游标过期后的全量恢复。 [发送](https://developers.google.com/workspace/gmail/api/guides/sending) [权限](https://developers.google.com/workspace/gmail/api/auth/scopes) [通知](https://developers.google.com/workspace/gmail/api/guides/push) [同步](https://developers.google.com/workspace/gmail/api/guides/sync)

Microsoft Graph 后续通过 `sendMail` 和批准的 `Mail.Send` 权限接入。HTTP 202 表示接受请求处理。增量同步按文件夹维护 deltaLink、订阅和续期，校验通知来源并处理移动及游标失效。 [发送接口](https://learn.microsoft.com/en-us/graph/api/user-sendmail?view=graph-rest-1.0) [消息增量](https://learn.microsoft.com/en-us/graph/delta-query-messages)

未来对账应同时验证组织、账户、供应商消息标识及 RFC Message-ID / In-Reply-To / References。保存各供应商不同的状态查询能力，出现超时先对账，无法确认时保持人工复核。生产化前须验证可信通知、退款或预算、OAuth 权限、额度、退订和数据保留。
