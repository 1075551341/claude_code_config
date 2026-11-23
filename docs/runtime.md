# Claude 本端运行说明

本文件只解释 Claude 本端配置，不管理其他工具。Claude 本端只以 `CLAUDE.md` 为入口（不保留全局 `AGENTS.md` 或 `@AGENTS.md` 导入）；项目若需共享 `AGENTS.md`，在项目 `CLAUDE.md` 中显式 `@AGENTS.md` 导入；不依赖隐式回退。

## 跨工具独立与去互博边界

- **本端现状（已实测）**：Claude 本端仅使用原生 `.claude` 目录与配置，`settings.json` `enabledPlugins` 中 6 项记录全设为 `false`（disabled），不自动扫描外部工具配置目录，无外部兼容扫描冲突。
- **阶段 3 跨端去互博与独立同步（已完成落地，脚本/哈希核验 `[已实测验证]`；运行态持久性 `[未验证]`）**：其余各端已各自独立维护自身 `AGENTS.md` 与原生配置；共享目录 `~/.agents/skills` P0 36 项/123 文件及 `2026-11-23` 复生 36 项/127 文件已分别移入独立归档（当前 `~/.agents/skills` 为空，0 项），`~/.codex/config.toml` 已备份至 `backups/refactor-20261121-v17/codex/config.toml.bak` 并关闭 `external-agent-import-sync-enabled = false`，Codex 与 Antigravity 插件已升至 `1.2.0`，各端 hooks 等价加固单测与全端一致性/零冲突核验均已通过 `[已实测验证]`。**注意：需重启正在运行的 Codex Desktop 使内存配置生效；重启后 `~/.agents/skills` 持久保持为空及各端 GUI 新会话实际加载仍属 `[未验证]`**。

## 作用域与默认值

- `settings.json` 注册用户 hooks；项目设置、`settings.local.json` 及插件仍可能合并，实际结果需原生会话核对。`settings.local.json` 可叠加权限与 MCP 允许项，不在文档中复制其内容。
- `settings.json` 的 `env.CLAUDE_AUTOCOMPACT_PCT_OVERRIDE = "70"` 仅作用于 Claude 会话自动压缩触发比例：意图是在上下文占用达约 70% 时提前触发压缩，为当前原子任务收尾与交接留出余量；该设置按比例生效，不绑定固定上下文窗口大小（与禁止写入固定 `autoCompactWindow` 的契约区分）。
- 当前默认仅保留危险命令、编码和密钥检查；无启动图谱刷新或 Stop 审查门。Shell matcher 含 Bash / PowerShell / Shell。
- 格式化默认不运行；仅项目有明确配置并选择启用时使用项目工具，错误须可见。
- `.mcp.json` 是所在项目的配置，不是用户级 MCP。用户级与项目私有登记实际在用户原生配置中，不能只查本目录推断全局状态。
- 本轮已将用户级 17 项旧增强定义转为私有可选资料；默认 `.mcp.json` 无服务器。本次 CLI 观察 `claude mcp list` 为无服务器；IDE 新会话的合并结果仍需单独取证。
- 五项开发增强定义保留在 `mcp-configs/development.json`；`debug.json` / `ops.json` / `fsaccess.json` 为其他可选 profile；`collab.json` 仅为 `reference_only`，没有可合并服务。私人服务定义不入库，不在文档中复制。
- `plugins/installed_plugins.json` 经 v16.0.0 清理 15 项失效 `installPath` 登记后，保留磁盘实际存在的 3 项（`claude-md-management`、`ralph-loop`、`superpowers`），均在 `settings.json` `enabledPlugins` 中显式设为 false（`settings.json` 另有 3 项禁用键保留防御）。登记不保证启用，实际状态以原生 `claude plugin list` 为准，不以“已安装”描述未经加载核实的插件。
- `settings.json` 的 `permissions.deny` 另禁止 `mcp__code-review-graph__apply_refactor_tool` 与 `mcp__code-review-graph__generate_wiki_tool`；增强 MCP 默认仍不常驻。
- **权限边界提醒（R-21）**：`settings.json` 中工具级 `Read` / `Edit` / `Write` 的 `permissions.deny` 规则（如 `~/.ssh/**`、`~/.aws/**`、`~/.config/gcloud/**`、`~/.claude/settings.local.json`、`~/.claude/.credentials.json`）仅约束对应文件读写工具，**不能阻止 Shell 工具（Bash/PowerShell/Shell）读取或写入敏感路径**；提示词约束与工具级 deny 不等同于 OS 级沙盒隔离。

## 按需使用

优先使用宿主已有能力。需要额外工具时，先按当前版本官方说明选择单个定义，并核实作用域、路径、依赖及认证。
不自动整包合并增强配置，不同时加载同职责插件和 MCP；不安装或升级没有实际任务需要的依赖。

需要结构分析而无图谱时，本地搜索、源码和显式影响清单可完成普通任务。
来源检索使用可用可靠能力；缺来源说明不确定性，不依赖特定搜索提供方。

## 核验

```text
python scripts/check-config.py
python hooks/tests/test_hooks.py
claude mcp list
```

自检验证配置契约，hook 测试验证输入输出；原生列表和新会话的加载来源、工具列表及实际行为提供生效证据。
将验证结果与范围记录在任务制品，严格区分 `[已实测验证]`、`[代码推断]` 与 `[未验证]`；缺少加载证据保留待验，不因文件存在宣称正常使用。

## 手动图谱刷新

本端提供完整独立的 `tools/graph_freshness_cli.py`、本地桥接与 `tools/graph-refresh.json`。项目需要双图时，手动运行 `python <本端方法目录>/tools/graph_freshness_cli.py ensure --cwd <精确Git仓根> --require-both --no-subprojects`；收尾用 `refresh`，只读检查用 `status`。
它实际核对 SQLite 文件哈希和节点，补齐未跟踪文件；退出 0 且 JSON `fresh: true` 才表示当前适用范围已新鲜。不会注册自动 hook、启用 MCP 或安装依赖。错误时报告边界，可按项目约定回退源码搜索；详细范围、锁和恢复说明见本端 `skills/development-workflow/references/graph-refresh.md`。
