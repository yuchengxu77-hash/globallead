# GlobalLead Web V8

仅包含 Phase 2 的 Overview 与 AI Lead Discovery。冻结规范：../../GLOBALLEAD-V8-DESIGN-SYSTEM.md。

```powershell
pnpm install --frozen-lockfile --ignore-scripts
pnpm build
pnpm start
pnpm test
```

端口3008，与旧前端独立。测试需本机 Edge；Playwright 使用独立临时浏览器上下文。页面数据全部来自同源 /api/v1。测试夹具只在 tests 中拦截请求，生产应用没有演示开关或假数据回退。

服务端环境变量沿用 API_INTERNAL_URL、API_GATEWAY_ORIGIN、API_GATEWAY_USERNAME、API_GATEWAY_PASSWORD_FILE。网关秘密文件仅服务端读取，固定 HTTPS origin 必须一致；保留 TLS 校验。请通过既有秘密存储或 Node --env-file 加载，不把秘密复制入源码，不使用 NEXT_PUBLIC_ 前缀。

登录在账户对话框，沿用 auth/login 的 HttpOnly Cookie。需要实测目标环境的 Secure Cookie 与同源策略；不得为了联调关闭后端权限或 Cookie 安全属性。实际凭据由用户输入；不会写入 localStorage/sessionStorage。

范围和验证限制见 ../../PHASE-2-HANDOFF.md。
