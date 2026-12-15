# v17 去互博与实操优点按需补回

- 状态：已接受（阶段 2 与阶段 3 已完成落地并经脚本核验，待独立终审与 GUI 新会话实测）
- 日期：2026-11-21（阶段 2 实施：2026-11-22；阶段 3 实施：2026-11-23）
- 决策者：用户
- 关联：`docs/ADR/2026-11-15-risk-based-independent-config.md`、`docs/ADR/2026-11-18-v15-1-entry-decoupling-and-merits-restoration.md`、`docs/research/config-merits-20261115.md`

## 背景

1. **跨端磁盘与发现机制互博**：阶段 1 盘点与调研证实，共享目录 `~/.agents/skills` 共存 36 个子目录（8 个滞后于 v16 的核心方法技能、1 个过期 `swarm`、26 个与 Cursor `skills-cursor` 同名技能及 `.kits`）。Cursor、Codex 与 DSH 在程序层面会默认或无条件扫描 `~/.agents/skills`，造成双载或过期技能混入；同时 Codex `[desktop]` 开启 `external-agent-import-sync-enabled = true`。
2. **v16 过薄细节与内部模糊**：对照历史基线及 17 个上游仓库复查发现，部分高价值实操细则被压缩过薄（设计比较、Spike 转正、按变更类型检测范围、DRY/SOLID 阈值、8 维边界探测、根因排查、反合理化验证禁例、规格欠定义弃权、子代理原始输出核验、`P0/P1/P2` 安全分级界限、hooks 有界 stdin 与 PowerShell 防护等），且存在少量内部模糊（C-01~C-05）与退役引用残留（`CORE.md`、`loading_tier`）。

## 备选方案

1. **仅靠各端配置屏蔽 `~/.agents/skills`**：Cursor 与 Codex 稳定版配置无法关闭整目录扫描，Codex 需维护数十条 `[[skills.config]]` 路径黑名单，DSH 依赖外部启动环境变量，维护脆弱。
2. **清理共享目录 + 保持各端现有独立开关 + 按需 `references/` 补强（采纳）**：治本消除共享目录双载源，同时不在已隔离的端上做多余破坏性改动；不膨胀 `CLAUDE.md`，将实操细则放进按需读取的 `references/`。

## 决策

1. **跨端去互博决策（阶段 3 已完成落地并经脚本核验，待独立终审与 GUI 新会话实测）**：
   - **清理 `~/.agents/skills`（含二次归档）**：P0 阶段已将 `~/.agents/skills` 全部 36 项/123 文件移入 `backups/refactor-20261121-v17/agents-skills-moved/`；`2026-11-23 06:41:11` 经 `codex/logs_2.sqlite` 证实 Codex `pid:2431` 触发 `externalAgentConfig/import` 复生 36 项/127 文件后，已二次移至独立归档 `backups/refactor-20261121-v17/agents-skills-moved-20261123/`。当前 `~/.agents/skills` 为空（0 项），`.agents/.skill-lock.json` 与 `.agents/archive/` 未触碰，且不建立跨端软链或共享真源。
   - **关闭 Codex 外部导入开关**：已将 `~/.codex/config.toml` 备份至 `backups/refactor-20261121-v17/codex/config.toml.bak` 并设置 `[desktop]` `external-agent-import-sync-enabled = false`，阻止 Codex Desktop 导入外部代理配置。**需提醒用户重启正在运行的 Codex Desktop 使内存配置生效，再观察 `~/.agents/skills` 保持为空（`[未验证]`）**。
   - **维持其余端现有有效开关，不做多余破坏性改动**：Claude Code 插件全禁用且无外部兼容扫描；Cursor 已通过 `thirdPartyExtensibilityEnabled = false`、`importClaudeCodeAgents = false` 与 `importPluginsFromClaudeOnBoot = false` 关闭对 `~/.claude`/`~/.codex` 兼容扫描且常规工作区无双载；OpenCode / OpenChamber 已通过 `"-opencode.config.compatibility"` 与 `OPENCODE_DISABLE_CLAUDE_CODE="1"` 关闭兼容扫描；Trae CN 已关闭 `enableAgentsDir`、`enablePeerProductSkills`、`importClaudeMd` 及外部插件加载，保持未覆写（`chat.useClaudeSkills` 维持默认未设置）；DSH 与 Antigravity 维持自身配置路径与隔离开关不变；Qoder CN 跨扫行为因缺乏本机程序包维持 `[未验证]`，以清理共享目录及新会话实测为准。
   - **各端独立同步、hooks 等价加固与核验（`[已实测验证]`）**：Claude 与其余 8 个落点（Codex 本地市场及 `1.2.0` 插件缓存 `223/223`、Cursor、Trae CN、Qoder CN、OpenCode、DSH、Antigravity `1.2.0` 插件）已完成独立同步与 `parity.py` 核验（`skills=12, agents=4, catalog_skills=3, templates=23, agents_md=7`，全端无 `graph-refresh.md`）；Codex（12/12）、Cursor（11/11）、Qoder（12/12）与 Antigravity（11/11）hooks 等价加固单测及 Antigravity `check-config.py` 全部通过；`collision.py` 通过全 8 端零方法重复与零 P0 残留哈希（Antigravity 第三方官方插件 `google-cloud-developer` 与 `google-developer-knowledge` 的 `retrieving-developer-knowledge` 记录为已知外部重叠，不在方法库范围内）。
2. **保持 8 技能 / 4 角色 / 8 命令不变，以按需 `references/` 补回优点**：
   - 保持 `CLAUDE.md` ≤ 65 行（实测不膨胀），保持 8 个核心技能、4 个按需角色与 8 个手动命令的数量与单责结构不变。
   - 新增 `skills/development-workflow/references/design-and-plan.md` 与 `skills/systematic-debugging/references/root-cause-playbook.md`，并补强 `engineering.md`、`security.md`、核心技能、角色、命令与模板中的实操细则，吸收上游 6 项轻量增量实践与 hooks `16 MiB` stdin 上限 / PowerShell 防护 / stderr 脱敏。
3. **维持删除项边界（绝不回退）**：
   - 坚决不恢复已被 v14–v16 废止的机制：包括 `R-03`（`#1773` 工具 API 绑定、固定 ≤5 问与 Red Flags 借口表）、`R-05`（`impact-manifest.log` 与 Stop 差集门）、`R-23`（gstack ML 注入映射与 AgentShield 表）、`R-28`（`stop-verification-gate.py`、`stop-review-reminder.py`、`session-start-graph-ensure.py`、`pre-read-before-edit.py`、`pre-rtk-rewrite.py`），以及“七维”双轨门、机械轮次计数、强制小改写设计/全局 TDD、模型 ID 或工具硬绑定。
   - 维持对上游 12 项重型运行时、本地改写代理、后台观察守护及硬门的拒绝结论。

## 后果与状态边界

- **正面**：在不增加常驻上下文负担的前提下补齐工程、调试、审查与安全抓手，并为跨端彻底去重建立清晰方案。
- **状态边界**：阶段 2（`.claude` 内配置与文档修订）与阶段 3（`~/.agents/skills` 二次归档清理、Codex 导入开关关闭、其余各端独立同步、hooks 加固与 `parity.py`/`collision.py`/各端自检单测）均已完成落地并经脚本核验 `[已实测验证]`；但各端 GUI 新会话实际加载行为、原生引擎 hook 触发，以及重启正在运行的 Codex Desktop 使内存配置生效并持久保持 `~/.agents/skills` 为空仍属 `[未验证]`，待独立终审与新会话实测确认。
- **回滚**：`.claude` 改动受 git 历史保护；阶段 3 移出的 `~/.agents/skills` 保留完整独立备份目录（`backups/refactor-20261121-v17/agents-skills-moved/` 与 `agents-skills-moved-20261123/`）及 `backups/refactor-20261121-v17/codex/config.toml.bak`，可按需恢复。
