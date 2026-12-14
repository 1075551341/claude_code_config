# Claude 本端运行说明 · v20.0.0

本端个人入口是 `~/.claude/CLAUDE.md`，不维护第二份全局规则。按 [Claude Code 项目指令说明](https://code.claude.com/docs/en/memory#agents-md)，v2.1.277 起支持原生项目 `AGENTS.md`。默认模式下，当前目录或祖先已有项目 `CLAUDE.md`、`.claude/CLAUDE.md` 或 `CLAUDE.local.md` 时优先读 Claude 指令。更早版本或不支持原生加载的模式可在项目指令中显式导入。先查 `/memory` 和当前模式，避免重复加载。

## 跨工具独立与去互博边界

- `settings.json` 当前将 6 个插件设为禁用。配置文件存在不代表 Claude Code 可用。
- **独立边界**：本目录不引用、不同步、不记录其他工具的目录与配置状态；其他工具的配置与备份由其自身维护。
- **手动命令命名**：`commands/` 中的 10 个入口避开宿主内置命令名（`dev-plan`、`dev-review`、`office-plan`、`ratchet`、`git-ship-check` 等）；`git-ship-check` 只读整理交付材料，不执行提交或推送。

## 作用域与默认值

- `settings.json` 注册用户 hooks；项目设置、`settings.local.json` 及插件仍可能合并，实际结果需原生会话核对。`settings.local.json` 可叠加权限与 MCP 允许项，不在文档中复制其内容。
- `settings.json` 的 `env.CLAUDE_AUTOCOMPACT_PCT_OVERRIDE = "70"` 仅作用于 Claude 会话自动压缩触发比例：意图是在上下文占用达约 70% 时提前触发压缩，为当前原子任务收尾与交接留出余量；该设置按比例生效，不绑定固定上下文窗口大小（与禁止写入固定 `autoCompactWindow` 的契约区分）。
- 当前默认保留危险命令、编码和密钥检查（`PreToolUse` / `PostToolUse`），并已正式挂载 `hooks/idle-compactor/idle_compact_hook.py` 失效前 30 分钟非阻断自动压缩钩子（`Stop` / `UserPromptSubmit` / `PreCompact` / `SessionEnd`，支持 40k 高 token 单轮直通、子代理过滤与 7 天状态 GC，无模型硬编码）；无启动图谱刷新、Stop 审查门或自动格式化。Shell matcher 含 Bash / PowerShell / Shell。
- 格式化默认不运行；仅项目有明确配置并选择启用时使用项目工具，错误须可见。
- `.mcp.json` 是所在项目的配置，不是用户级 MCP。用户级与项目私有登记实际在用户原生配置中，不能只查本目录推断全局状态。
- 默认 `.mcp.json` 无服务器。以下为历史登记示例，当前未核实用户级 MCP 可用性。codegraph（`cmd /c codegraph serve --mcp`，PATH 上的命令名；默认只暴露 `codegraph_explore`；每仓一个共享 daemon 自动监听同步、单一写入方，daemon 的监听开关由首个拉起它的客户端决定，因此各工具配置须一致；遥测已用 `codegraph telemetry off` 关闭，codegraph 无 `--no-telemetry` 参数）；serena 用 `claude mcp add -s user` 登记为多项目模式 `serena start-mcp-server --context claude-code --open-web-dashboard false`（PATH 上的 serena.exe，可直接 spawn，无需 `cmd /c`；不带 `--project-from-cwd` 以保留 `activate_project` 并避免误绑主目录；env `PYTHONUTF8=1`、`NODE_OPTIONS=--max-old-space-size=1536`）；IDE 新会话的合并结果仍需单独取证。
- 五项开发增强定义保留在 `mcp-configs/development.json`（codegraph 为参考配置；code-review-graph 以 `--tools` 限定为 `detect_changes_tool`、`get_review_context_tool`、`get_impact_radius_tool`、`get_affected_flows_tool`、`get_minimal_context_tool` 五个只读工具；serena 使用多项目模式 `--context claude-code --open-web-dashboard false`，其全局配置已排除 `execute_shell_command`；历史方案中 serena 按用户级登记，CRG 按需加载，当前可用性须另验）；`debug.json` / `ops.json` / `fsaccess.json` 为其他可选 profile；`collab.json` 仅为 `reference_only`，没有可合并服务。私人服务定义不入库，不在文档中复制。
- 不默认运行 `code-review-graph install`；确需运行时必须加 `--no-instructions --no-hooks`（否则会向各工具规则文件注入说明并安装 git/宿主 hook）。serena 不采用共享 HTTP 常驻（2026-12-02 实测：同一 HTTP 服务的多个客户端共用一个当前项目，A 客户端会被 B 的 `activate_project` 静默切走），建议需要时各工具分别使用 stdio；文档中的 `uvx --from git+… serena-mcp-server --context ide-assistant` 在 1.7.0 已无 `ide-assistant` context，改用已安装的 `serena start-mcp-server`；CRG 与 serena 条目均设 `PYTHONUTF8=1`。codegraph 在 PATH 上只有 `.cmd`/shell 形式（无可直接 spawn 的 exe，实测直接调用失败），因此 MCP 条目保留 `cmd /c`。
- 复核时 `plugins/installed_plugins.json` 有 3 条登记，3 个安装路径均不存在。保留原登记，运行情况待可用的 Claude CLI 核验。
- 方法目录内的历史备份与其他工具状态已移至 `C:/Users/DELL/config-backups/`；`backups/` 下的 `.claude.json.backup.*` 由 Claude Code 运行时自动生成（不可移出），已被 `.gitignore` 的 `/backups/` 排除，不是方法资产，不手动迁移或删除。
- `settings.json` 的 `permissions.ask` 另对 `Bash(git commit/push/stash *)` 与 `PowerShell(git commit/push/stash *)` 启用确认兜底（与 `pre-bash-guard.py` 形成双层防线）；`permissions.deny` 禁止 `mcp__code-review-graph__apply_refactor_tool` 与 `mcp__code-review-graph__generate_wiki_tool`；大仓代码智能路由由路径作用域规则 `rules/code-intel.md` 按需加载；MCP 是否实际运行以当前会话工具列表和连接状态为准。
- **权限边界提醒（R-21）**：`settings.json` 中工具级 `Read` / `Edit` 的 `permissions.deny` 规则（`Edit(path)` 已覆盖全部文件编辑工具；`Write(path)` 不参与文件权限匹配，故不登记）（如 `~/.ssh/**`、`~/.aws/**`、`~/.config/gcloud/**`、`~/.claude/settings.local.json`、`~/.claude/.credentials.json`）仅约束对应文件读写工具，**不能阻止 Shell 工具（Bash/PowerShell/Shell）读取或写入敏感路径**；提示词约束与工具级 deny 不等同于 OS 级沙盒隔离。

## 按需使用

优先使用宿主已有能力。需要额外工具时，先按当前版本官方说明选择单个定义，并核实作用域、路径、依赖及认证。
不自动整包合并增强配置，不同时加载同职责插件和 MCP；不安装或升级没有实际任务需要的依赖。

需要结构分析而无图谱时，本地搜索、源码和显式影响清单可完成普通任务。
来源检索使用可用可靠能力；缺来源说明不确定性，不依赖特定搜索提供方。

## 核验

```text
python scripts/check-config.py
python hooks/tests/test_hooks.py
python hooks/idle-compactor/tests/test_idle_compactor.py
```

自检验证配置契约，hook 测试验证输入输出；原生列表和新会话的加载来源、工具列表及实际行为提供生效证据。
将验证结果与范围记录在任务制品，严格区分 `[已实测验证]`、`[代码推断]` 与 `[未验证]`；缺少加载证据保留待验，不因文件存在宣称正常使用。

## 手动图谱刷新

本端提供完整独立的 `tools/graph_freshness_cli.py`、本地桥接与 `tools/graph-refresh.json`。项目需要双图时，手动运行 `python <本端方法目录>/tools/graph_freshness_cli.py ensure --cwd <精确Git仓根> --require-both --no-subprojects`；收尾用 `refresh`，只读检查用 `status`。
它实际核对 SQLite 文件哈希和节点，补齐未跟踪文件；退出 0 且 JSON `fresh: true` 才表示当前适用范围已新鲜。不会注册自动 hook、启用 MCP 或安装依赖。codegraph 可执行文件从 PATH 发现（`graph-refresh.json` 只钉版本与 CRG 解释器）；codegraph 索引由 MCP 共享 daemon 自动监听维护（空闲约 5 分钟退出）；daemon 运行时不要用本工具 `ensure`/`refresh` 或 `codegraph sync` 手动刷新 codegraph，避免两个写入方。本工具未改逻辑、仍同时处理两种图谱，日常只更新 CRG 时改用原生 `code-review-graph update`；提交前风险提示用 `code-review-graph update --brief`（只提示、不拦截，不安装 git hook）。错误时报告边界，可按项目约定回退源码搜索；详细范围、锁和恢复说明见本端 `skills/development-workflow/references/graph-refresh.md`。
