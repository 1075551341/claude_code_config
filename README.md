# 本端开发与高效办公配置 · v19.0.0（方法规则 v20）

以审慎目标澄清、最小/全局协同改法、简洁优先、反兜底、风险分级、棘轮式迭代优化、高效批量执行与三态实测验证支持高效编程开发与办公协作。方法不绑定任何模型或通用工具链；本目录只维护 Claude 本端运行配置，不充当其他工具的配置中心。

## 使用

个人入口是 `~/.claude/CLAUDE.md`。项目级 `AGENTS.md` 的加载取决于客户端版本、项目指令模式和同目录或上级的 Claude 指令，见 `docs/runtime.md`。按任务加载技能。
目标明确后按风险选择方案和验证方式，保留既有修改。先查能自行核实的事实，仅对影响方向或授权的未知项提问。受限 Git、浏览器验证、重大高危命令与删除重要资产等红线遵循 `CLAUDE.md`，已有明确授权不重复询问。

本端插件全禁用且无外部兼容扫描；本目录不引用其他工具目录，不使用跨工具链接或同步器，也不记录其他工具的配置状态。
可移植的是通用方法正文；角色权限、hook 事件、MCP 作用域必须按宿主能力配置，不能把文件复制成功当生效证据。

## 内容

- `CLAUDE.md`：Claude 本端唯一方法与运行入口（v20 协作准则；按需代码智能路由独立置于路径作用域规则 `rules/code-intel.md`）。
- `skills/`：9 个按需技能（原 8 项开发/调试/调研/验证/交接/Git/ADR/显式 TDD + 新增 `office-collaboration` 办公与多角色协作）；按需参考含工程、安全、设计规划、根因排查、图谱刷新以及新增的 `ratchet-optimization.md`（棘轮优化）与 `ai-team-blueprint.md`（多角色协作蓝图）。
- `agents/`：4 个按需角色；`commands/`：10 个手动薄入口（`adr`、`deep-research`、`dev-plan`、`dev-review`、`discuss`、`execute`、`git-ship-check`、`office-plan`、`ratchet`、`verify`；命名避开宿主内置命令，`git-ship-check` 只读整理交付材料，不提交、不推送）。
- `catalog/`：98 个领域技能、41 个专家角色、15 份领域规则，仅选择所需内容。
- `templates/`、`snippets/`：可选项目材料，不依赖用户全局目录。
- `config/toolchain.yaml`：项目工具链选择原则，不是全局版本地板。
- `hooks/`、`scripts/`：本端安全保护（16 MiB stdin 有界读取、PowerShell 远程执行与敏感覆写拦截及编码异常脱敏）、失效前 30 分钟自动压缩（`hooks/idle-compactor/`）与静态契约自检；运行说明见 `docs/runtime.md`。
- `docs/research/`：来源与能力去向；`docs/ADR/`：决策；`docs/archive/`：不执行的历史资料。

## 当前运行默认

默认保留危险命令防护、密钥脱敏提醒和编码检查；关闭启动图谱刷新、Stop 审查门与自动格式化。
用户级 MCP 当前状态未核实。以下为历史配置说明。codegraph（`cmd /c codegraph serve --mcp`，只暴露 `codegraph_explore`；每仓一个共享 daemon 自动监听同步、单一写入方，各工具配置须一致）；serena 以 `claude mcp add -s user` 登记为多项目模式（`--context claude-code --open-web-dashboard false`，stdio 独立进程，不带 `--project-from-cwd`）；code-review-graph（限 5 个只读审查工具）定义在 `mcp-configs/development.json`，默认不加载，日常提交前用 CLI；其余增强 MCP 亦默认不常驻，私人服务定义不入库。分工见 `rules/code-intel.md`。
不默认运行 `code-review-graph install`；确需运行时必须加 `--no-instructions --no-hooks`（否则会向各工具规则文件注入说明并安装 git/宿主 hook）。serena 不采用共享 HTTP 常驻（实测多客户端会互相切换当前项目），建议需要时各工具分别使用 stdio；CRG 与 serena 条目均设 `PYTHONUTF8=1`。codegraph 在 PATH 上只有 `.cmd`/shell 形式（无可直接 spawn 的 exe，实测直接调用失败），因此 MCP 条目保留 `cmd /c`。
插件安装清单的 3 个登记路径在复核时均不存在。保留原有禁用配置，不自动安装或升级。

## 验证

```text
python scripts/check-config.py
python hooks/tests/test_hooks.py
python hooks/idle-compactor/tests/test_idle_compactor.py
```

本地自检验证结构、引用、Hooks 契约与目录计数。复核时 PATH 未找到 Claude CLI，原生会话、MCP 及插件加载 [未验证]。

## 版本与恢复

本轮从当前磁盘状态备份后重构，不回退已有未提交改动。
方法变更与采用理由见 `docs/ADR/2026-11-15-risk-based-independent-config.md`、`docs/ADR/2026-11-18-v15-1-entry-decoupling-and-merits-restoration.md` 与 `docs/ADR/2026-11-21-v17-decollision-and-merits-restoration.md`，来源和能力去向见 `docs/research/config-merits-20261115.md`。
历史规则编号与旧适配设计仅供考古，已被本轮决策替代。恢复时仅还原本轮相应备份，不覆盖用户后续修改。

## 按需图谱

手动运行本端 `tools/graph_freshness_cli.py` 的 `status`、`ensure` 或 `refresh`，传 `--cwd <精确Git仓根>`；项目要求双图时加 `--require-both --no-subprojects`。工具以当前源码哈希、真实 SQLite 文件清单/节点核验新鲜度，增量补齐未跟踪文件，不注册自动 hook；codegraph 从 PATH 发现；codegraph 索引由共享 daemon 自动维护，daemon 运行时不要手动刷新 codegraph（本工具仍同时处理两种图谱，日常只更新 CRG 时用原生 `code-review-graph update`）。`tools/graph-refresh.json` 的 `crg_python` 与 `settings.json` 的 hook 命令是仅有的写死路径，原因见脚本目录说明 scripts/README.md。用法与边界见 `skills/development-workflow/references/graph-refresh.md`。
