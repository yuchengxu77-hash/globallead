# GlobalLead AI V8 — Phase 0

日期：2026-12-05。状态：隔离与规范研究完成；尚未开发页面，尚未运行 V8 构建或浏览器验收。

## 基线与隔离

- 来源分支 codex/v72-semi-ui，提交 c26cb26。已阅读 docs/Hybrid-Engine-V4-handoff.md。
- V8 分支 feature/globallead-v8-apple-redesign。
- 独立 worktree：C:/Users/axgea/.codex/worktrees/globallead-v8/globallead，已关联当前 chat。
- 共享目录存在大量未提交改动，不 stash、不复制、不覆盖。website-collector、清洗引擎、数据库和 ETL 均未修改。
- 后续新前端放 apps/web-v8；不继承 apps/web 的布局、CSS 或视觉组件。旧源码只用于接口、数据结构及认证兼容研究。

## Apple Design Skill

- 要求的 npx 命令已尝试，失败原因是当前 PATH 无 npx/npm，不是仓库访问失败。
- 手动 git clone 安装成功：C:/Users/axgea/.codex/skills/apple-design。
- 上游 https://github.com/dickwu/apple-design-skill ，版本 f3379aca87f2c25ce934a121aefc7c1d2e8b0cdb。
- 已完整读取根 SKILL.md，可在本轮按指令使用。新安装技能的自动发现需下一轮验证，不能把手动读取等同于自动注册测试。
- 已按两批阅读参考资料：cross-platform、design-principles、accessibility、layout、typography、color、branding、generative-ai；第二批补充 materials、motion、dark-mode、charting-data、lists-and-tables、liquid-glass。长文件输出部分截断，Phase 1 在引用具体段落前重新精读对应章节。
- 仅采用 Web 适用的原则与基础规范；不仿制原生菜单栏、窗口控制和系统专属组件。

## 环境与接口核对

- 前端基线：Next.js ^16.1.0、React ^19.2.0、TypeScript ^5.9.0、Tailwind ^4.1.0、Lucide、Playwright；共享目录实际 Next 为 16.4.6，不作为 V8 已验证环境。
- Node、Python、Git 可用；npm/npx 不在 PATH。Phase 1/2 前恢复独立包管理工具，按 V8 锁文件安装并核对版本。
- 后端 FastAPI，PostgreSQL 17，Redis 7。compose 配置已读，未启动容器或加载私密配置。
- 同源 /api/v1 代理保留 cookie、x-globallead-request、Set-Cookie、no-store、固定网关来源与服务端秘密文件策略；浏览器不得持有网关或 DeepSeek 密钥。
- 已检查源码路由：catalog/overview、catalog/companies、catalog/match、catalog/companies/{id}、候选审核与 website-evidence、search-jobs 分析、trade/records、trade/relationships、trade/trends。仅证明源码存在，未证明服务已联通。
- 企业目录当前服务端过滤 q/country/industry/domain/favorites/identity_status，固定 25 条分页，按名称与 ID 排序。前端不得伪造任意列排序；超出契约的筛选明确待接入。
- G:/globallead 独立模块目录可读，已确认模块目录存在；本轮未集成模块，不宣称完成模块版本/测试验证。

## Phase 1 的设计研究约束

产品主任务：帮助外贸人员从产品需求找到有证据的企业候选，并在审核后进入 CRM。

设计主张候选：以可追溯的商业判断为中心。搜索、企业内容和来源共同形成工作流；装饰不能占据主要工作区。

Improvement Mode 必须先交付 GLOBALLEAD-V8-DESIGN-SYSTEM.md：4–6 个语义颜色及双主题对比度、字体层级、间距、紧凑/宽屏线框、核心组件、唯一标志性元素、目的明确的微交互。先自评，再修订，再写页面。

每次审查使用 What / Why / Fix，Why 引用实际阅读的文件及标题。先无障碍，再交互惯例，再视觉工艺与细节。数据表和图表保持不透明内容层；玻璃只用于少量浮动功能层，并有不透明降级。

设计质量门：至少 4.5:1 常规文本对比度、键盘可见焦点、200% 文本缩放、触控目标、减少动态及透明度策略；具体 Web 尺寸在 Phase 1 确定，不机械把原生 pt 当作 CSS px。

## 后续顺序与验收

1. Phase 1：完整设计系统、Improvement Mode 自评与优化，不读取旧视觉作为模板。
2. Phase 2：只做 Overview 和 AI Lead Discovery；真实接口或明确待接入；桌面/移动、浅深主题；浏览器截图并完成两轮自主修订。
3. 核心页面通过质量门后再做其余八类页面，随后联调和全面验收。
4. 真实账户、租户、权限、CRM、CompanyEvidence 来源/定位/保留状态保持；官网候选人工审核；HS 候选保留条件与来源；汇总贸易与企业记录分开。
5. AI 显式按需调用，沿用 DeepSeek 凭据与人民币用量/缓存统计，不触发后台付费测试。
6. 不部署覆盖 V7.2。若后续授权 QA 部署，仅 globallead-mvp，先备份数据库和配置，隔离真实发信与支付。

## 尚未验证

V8 依赖安装、编译、真实 API 连通、认证与权限回归、性能、可访问性、双主题截图均未执行。Phase 0 文档不代表产品完成或视觉通过。
