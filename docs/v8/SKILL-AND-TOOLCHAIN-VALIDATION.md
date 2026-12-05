# Phase 1 — Skill加载与独立包管理验证

日期：2026-12-05。此文件分别记录两个检查，避免把Skill可读与自动发现混为一谈。

## 检查一：Apple Design Skill自动发现与实际加载

结果：通过。

1. 本轮宿主技能目录更新明确列出 `apple-design:apple-design`，路径 `r0/apple-design/SKILL.md`；r0解析为C:/Users/axgea/.codex/skills。这是当前会话实际收到的自动发现条目，证据来自宿主上下文，不是推测后台配置。
2. 实际读取 C:/Users/axgea/.codex/skills/apple-design/SKILL.md 成功，完整正文含Review process和Design improvement mode。
3. 文件SHA256为099A6F2974B751625DD2F7393C1777C846A2123190E6D66E7F178139B4DE3235。安装版本为 f3379aca87f2c25ce934a121aefc7c1d2e8b0cdb。
4. 根据索引读取具体HIG章节；18个参考文件均存在且哈希已记录在skill-reference-manifest.json。长批读取出现过工具截断，随后对审查实际引用的标题/规则进行定向重读；不声称所有123篇已全文学习。
5. 两轮审查按Skill要求采用What/Why/Fix并引用文件与标题；最终规范采用产品语境、token、线框、标志性元素、精确修订和再次批评。

自动发现未失败，无需重新安装、改全局配置或重启。Phase 0遗留的“下一轮验证自动发现”已在本轮关闭。未来会话若没有宿主条目，可读取已安装路径及docs/v8/IMPLEMENTATION-RULES.md继续显式加载；不能只声称已安装就算自动发现成功。本轮没有测试slash命令、独立插件UI或未来会话的发现行为。

## 检查二：包管理环境恢复

结果：通过私有工具安装、CLI执行与离线锁文件验证。

| 检查 | 实际结果 |
| --- | --- |
| Node | v24.22.3，当前Codex运行时 |
| pnpm | 11.25.0，宿主fallback pnpm.cmd |
| 私有npm CLI | 11.6.2 |
| 私有npx CLI | 11.6.2 |
| 测试依赖 | TypeScript 5.9.3，固定版本安装 |
| pnpm exec tsc --version | Version 5.9.3 |
| 私有npx --no-install tsc --version | Version 5.9.3 |
| pnpm install --offline --frozen-lockfile --ignore-scripts | Already up to date，退出0 |

私有目录：C:/Users/axgea/.codex/worktrees/globallead-v8/globallead/.local/v8-toolchain-smoke。

独立依赖store：同一worktree的.local/v8-pnpm-store。目录内仅工具验证的package.json、锁文件和node_modules，没有前端应用。没有全局安装npm，没有修改系统PATH，没有更改apps/web依赖。pnpm可直接作为后续兼容包管理器；需要npm/npx时使用明确路径。

可复用PowerShell命令：

```powershell
$v8ToolRoot = 'C:/Users/axgea/.codex/worktrees/globallead-v8/globallead/.local/v8-toolchain-smoke'
node (Join-Path $v8ToolRoot 'node_modules/npm/bin/npm-cli.js') --version
node (Join-Path $v8ToolRoot 'node_modules/npm/bin/npx-cli.js') --version
pnpm --version
```

复现工具安装（不创建前端页面）：在空白私有目录写入以下工具清单，再运行固定版本pnpm安装。已有本机环境可使用其锁文件离线验证；换机器首次安装需要访问registry。

```json
{"name":"globallead-v8-toolchain-smoke","private":true,"packageManager":"pnpm@11.25.0","devDependencies":{"typescript":"5.9.3","npm":"11.6.2"}}
```

```powershell
pnpm --dir $v8ToolRoot install --ignore-scripts --store-dir 'C:/Users/axgea/.codex/worktrees/globallead-v8/globallead/.local/v8-pnpm-store'
pnpm --dir $v8ToolRoot exec tsc --version
```

排障记录：最初pnpm exec在仓库根失败，因该位置无package.json；之后迁入私有工具目录。一次 `npm exec --offline -- node --version` 被npm解析为需要未缓存的node包而失败（ENOTCACHED），未将此结果当成功；最终通过私有npm/npx路径执行及本地tsc验证。没有下载额外Node版本。

边界：这里只证明包管理工具和依赖解析可用，不代表V8应用依赖已选定/安装、Next.js已构建、服务已启动或浏览器验收通过。独立应用仍等待Phase 2指令。
