# 三大官方生态配置机制深度调研与跨九端零耦合架构设计报告（v18.2.0）

- **核查日期**：2026-12-10
- **调研级别**：L3（多官方一手原始文档交叉核验 + 本机环境实测取证）
- **决策目标**：将 GitHub 上游分支配置（`1075551341/claude_code_config` @ `cursor/model-agnostic-review-gated-spine-2025`，提交 `d04a0668`）、Anthropic/OpenAI/Google 官方配置最佳实践、以及用户提供的三张实践图优点，融合落地为**9 端物理零耦合、去模型绑定、去工具绑定、编程开发与高效办公兼顾、且全 9 端保留防互博安全守卫与失效前 30 分钟自动压缩**的独立配置体系。
- **证据四态标注约定**：`[已实测验证]`（本机命令或文件直接取证）、`[文档明写]`（官方一手原文明确记载）、`[代码推断]`（基于本地脚本/配置结构推断）、`[未验证]`（尚未在本机新会话或 GUI 中实际触发验证）。

---

## 一、官方一手来源清单与本机版本边界

> [!IMPORTANT]
> 严格遵守**上游文档能力与本机实际安装版本分开核对**原则：官方文档记录的是上游最新规范，不代表本机所有客户端均已开启或已安装，也不构成自动升级工具或启动 `claude` 的授权。

| 生态 | 官方原始来源（Markdown 镜像 / 官方仓库文档 / 开放标准） | 核验状态 |
| --- | --- | --- |
| **Anthropic / Claude Code** | `https://code.claude.com/docs/en/best-practices.md`<br>`https://code.claude.com/docs/en/memory.md`<br>`https://code.claude.com/docs/en/settings.md`<br>`https://code.claude.com/docs/en/hooks.md`<br>`https://code.claude.com/docs/en/skills.md`<br>`https://code.claude.com/docs/en/sub-agents.md` | `[文档明写]` 一手对照核验 |
| **OpenAI / ChatGPT & Codex** | `https://developers.openai.com/codex/guides/agents-md.md`<br>`https://developers.openai.com/codex/skills.md`<br>`https://developers.openai.com/codex/hooks.md`<br>`https://developers.openai.com/codex/rules.md`<br>`https://developers.openai.com/codex/subagents.md`<br>`https://developers.openai.com/codex/config-basic.md`<br>ChatGPT Web/App Custom Instructions & Projects 规范 + AAIF `AGENTS.md` 开放标准 | `[文档明写]` 一手对照核验 |
| **Google Gemini CLI** | `https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/gemini-md.md`<br>`https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/cli/skills.md`<br>`https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/extensions/writing-extensions.md`<br>`https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/extensions/reference.md`<br>`https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/hooks/index.md`<br>`https://raw.githubusercontent.com/google-gemini/gemini-cli/main/docs/core/subagents.md` | `[文档明写]` 2026-12-10 直接拉取全文核对 |
| **Google Antigravity** | `https://antigravity.google/docs/rules.md`<br>`https://antigravity.google/docs/skills.md`<br>`https://antigravity.google/docs/plugins.md`<br>`https://antigravity.google/docs/permissions.md`<br>本机内置文档：`~/.gemini/antigravity/builtin/skills/{agy-customizations,antigravity_guide}/` | `[文档明写]` + `[已实测验证]` 双源直接拉取核对 |

### 本机实测基线（2026-12-10 `v18.2.0` 落盘校准）

- **全程零启动 `claude`**：已用系统进程查询确认 `claude` 进程为空 `[已实测验证]`；`~/.claude` 保留 `.serena/`、`plans/` 与安全/压缩 Hooks，已升级至 `v18.2.0`。
- **本机已检出客户端与新会话实测** `[已实测验证]`：`agy 1.5.27`（支持 `agy plugin validate`；已在隔离沙盒用 `agy -p` 全新会话实测验证规则零双载、`5/2/8/100` 默认参数、`disable-model-invocation: true` 隐式隐藏、4 个 `agy agents` 发现、含糊重构先查事实一次一问防擅改、绕远微服务与 `all@example.com` 外发邮件拦截、以及 `PreToolUse` 引擎级硬拦截 `[安全拦截] 禁止覆写或删除敏感文件`）、`OpenChamber`（桌面端 `OpenCode.exe` 托管读取 `~/.config/opencode/`，且 `responseStyleEnabled = false`）、`Codex`（`local-marketplaces` 与 `plugins/cache/.../1.3.0/` 双同步）、`Cursor`、`Trae CN`、`Qoder CN`（存在 `~/.qoder-cn` 与 `AppData/Roaming/com.qodercn.app.stable`）、`DeepSeek Harness (DSH)`（`profiles/desktop/cordis.patch.yml`）。Antigravity App GUI 与其余客户端新会话交互仍保持 `[未验证]`。
- **Gemini CLI 边界** `[已实测验证]`：本机 PATH 未检出 `gemini` CLI 可执行文件，故所有运行时触发维持 `[未验证]`；但其静态配置已通过新构建的独立扩展 `~/.gemini/extensions/development-methods/` 与 `scripts/check-config.py` 完成全量契约校验。

---

## 二、四大官方配置原语全景架构对比

### 2.1 四大官方编程与办公生态配置原语对比

| 配置维度 | Anthropic / Claude Code `[文档明写]` | OpenAI / ChatGPT & Codex `[文档明写]` | Google Gemini CLI `[文档明写]` | Google Antigravity `[文档明写]` |
| --- | --- | --- | --- | --- |
| **常驻全局规则载体** | `~/.claude/CLAUDE.md`（仅此入口；项目级支持 `CLAUDE.md`/`CLAUDE.local.md`） | `~/.codex/AGENTS.override.md` > `~/.codex/AGENTS.md`；ChatGPT Web/App 用 Custom Instructions（每框 **1,500 字符**硬限）与 Projects | `~/.gemini/GEMINI.md`（可用 `settings.json` 的 `context.fileName` 设为 `["AGENTS.md"]`），或通过扩展 `gemini-extension.json` 指定 `contextFileName: "AGENTS.md"` | `~/.gemini/AGENTS.md`、`~/.gemini/config/rules/*.md`、`plugins/<name>/rules/AGENTS.md`（官方明写不从子文件夹向下扫，仅从 CWD 向上至仓根与全局加载） |
| **规则预算与防膨胀** | 建议 **< 200 行**；HTML 块级注释不占上下文；“只写 Claude 靠读仓库无法自行发现的约定” | 累计上限 `project_doc_max_bytes`（默认 **32 KiB**）；遵循 AAIF `AGENTS.md` 开放标准 | 支持 `@./path.md` 导入、`/memory show\|reload` 与子目录 JIT 加载 | **单文件硬顶 24 KB**；常驻规则共享 **20,000 tokens** 预算，超限降级为指针 |
| **条件/路径规则** | `.claude/rules/*.md` 支持 `paths:` glob（仅在读取匹配文件时加载） | 子目录 `AGENTS.md` / `AGENTS.override.md` 按目录深度叠加 | 子目录 JIT `GEMINI.md` / `AGENTS.md` | `rules/*.md` 必填 frontmatter `trigger: always_on \| model_decision \| glob \| manual` |
| **按需技能（Skills）** | `~/.claude/skills/<name>/SKILL.md`；可用 `disable-model-invocation: true` 禁止隐式触发 | 开放 `SKILL.md` 标准；初始清单占上下文 **≤ 2% 或 8,000 字符**；支持 `agents/openai.yaml` `allow_implicit_invocation: false` | 内置 > **扩展（`~/.gemini/extensions/<name>/skills/`）** > 用户（`~/.gemini/skills/` 或 `~/.agents/skills/`） > 工作区；按需 `activate_skill` 弹窗授权 | App 读 `~/.gemini/config/skills/` 与插件 `skills/`；**CLI 额外扫 `~/.gemini/skills/`**；全部扩展共享 **20,000 tokens** 预算，规范建议 `name≤64`、`description≤1024`、正文 `<500` 行 |
| **Subagents 隔离层** | `.claude/agents/*.md`；`tools: Read, Grep, Glob` 硬限制工具集合，隔离高噪声输出 | `~/.codex/agents/*.toml`（`name`/`description`/`developer_instructions`）；支持降权与 `/subagents` 审查 | `~/.gemini/agents/*.md`（Hub-and-Spoke 抗 Context Rot；支持 `@subagent` 显式点名，原生防递归） | `plugins/<name>/agents/*.md`（`subagent: true`、`mainAgent: false`、`tools: [...]`） |
| **确定性守卫（Hooks & Policy）** | `settings.json`：`PreToolUse` / `PostToolUse` / `Stop` / `UserPromptSubmit` / `PreCompact` / `SessionEnd`；**秒级超时**，`exit 2` 阻断 | `hooks.json`（含 `PreToolUse` / `PostToolUse` / `Stop` 等 14 类事件；非受管 hook 须 SHA-256 审签）+ Starlark `rules/*.rules`（`prefix_rule`：`forbidden > prompt > allow`） | `settings.json`：`BeforeTool` / `AfterTool` / `AfterAgent` / `BeforeAgent` / `PreCompress` / `SessionEnd`；**超时为毫秒（ms，如 `5000`）**；**stdout 严格静默仅输出 JSON**；扩展 `policies/*.toml` 禁设 `allow`/`yolo` | `hooks.json` 必须位于插件根；**camelCase protojson** 严格校验（禁用未知键）；用户 `PreToolUse` 异常 **fail-open**，阻断须 `exit 0` 输出 `{"decision":"deny"}` |

### 2.2 四大官方共同收敛的设计哲学 `[文档明写]`

1. **非确定性引导 vs 确定性强制二分法**：行为判断、沟通准则、工作流骨架放进 `CLAUDE.md`/`AGENTS.md`/`SKILL.md`；零例外安全红线（禁 `git commit/push`、敏感文件写保护、PowerShell 远程执行拦截）必须落到 Hooks / `permissions.deny` / Starlark `rules` / Policy Engine，绝不靠堆砌 `IMPORTANT` 或大写警告代替门禁。
2. **常驻规则极简高信噪比 + 附带“为什么”**：每轮对话都会重发全部常驻指令；每保留一条约束就附一句简明理由（如“每轮重发全上下文，因此必须同轮并行批处理”），能显著提高跨模型、跨客户端的通用遵循度，同时控制所有 9 端入口在 `~80` 行、`~11 KB` 以内（低于所有平台硬上限）。
3. **Skills 渐进披露与负向触发（Negative Triggers）**：Antigravity 与 Codex 官方文档均明确警告：技能库增长后，关键词重叠会导致误触发与预算挤压，必须在 `description` 中**前置触发词并写明负向排除（“不用于……”）**，并对有强前置条件或副作用的技能（如 `test-driven-development`）禁用隐式自动调用。
4. **Subagents 专职降噪与盲审（Skip Style）**：以 Hub-and-Spoke 模式把海量源码检索、多轮排查日志和独立代码审查隔绝在只读子代理内，避免污染主会话窗口；审查角色明确**跳过纯主观代码风格挑刺**，只核验需求契约完整性、三类验证（正向 + 反向/预期失败 + 边界条件）与回归风险。
5. **严禁跨工具链接（Symlinks / Junctions）**：Anthropic 官方文档明确指出容器化/受限会话会跳过跨工作区软硬链接；且各工具 Hook 契约、Frontmatter 字段与扫描目录各异，9 端必须采用**各自独立的物理副本**。

### 2.3 四大生态 Prompt Cache TTL 与“失效前 30 分钟自动压缩”对比 `[文档明写]` + `[代码推断]`

| 生态 / 平台 | 官方 Prompt Cache TTL 特性 `[文档明写]` | 旧方案固定等 `30.5–31m` 的缺陷 | 本体系 `v2.0` TTL 感知策略 `[已实测验证]` |
| --- | --- | --- | --- |
| **Anthropic (Claude)** | 5 分钟（默认，写 1.25×）与 **60 分钟**（扩展，写 2×）；命中刷新 TTL，读取约 0.1× | 少轮高步骤（`<6` 轮但已达数十万 token）漏压 | `cache_ttl=60, lead=30 → 30m` 趁热压缩 + `>=40k` tokens 免轮次直通 |
| **OpenAI (Codex / Responses)** | 默认 **30 分钟**（`"30m"`），扩展 **12 小时**（`"12h"`）；1,024+ tokens 生效 | **固定等 30.5–31m 时，30m 缓存刚失效 30 秒，压缩反付全额输入价！** | `cache_ttl=30` 自动提前至 **`24m` 趁热触发**（开启 12h 时可配 `720 → 690m`） |
| **Google Gemini** | 隐式缓存 3–5 分钟；显式缓存默认 **60 分钟** | `<6` 轮深对话漏压导致上下文膨胀 | `cache_ttl=60 → 30m` + `>=40k` 直通 + 子代理零打扰过滤 |
| **DeepSeek** | 动态磁盘前缀缓存（数小时至数天，取决于负载回收） | 无状态持久化与大 token 直通易漏压 | `cache_ttl=60 → 30m` + `billion-context` / `/compact` 双路 + 7 天 GC |

---

## 三、三张高价值实践图精华提取与防互博融合矩阵

| 来源图 | 核心亮点提取 | 去模型/工具绑定与防互博改造 | 落地承载位置 |
| --- | --- | --- | --- |
| **图 1：`Work Efficiently`** | ① 每轮重发全上下文物理事实；② 同轮并行发出全部无依赖搜索、读取（**数据、文档、参考资料、源码**）、编辑与写入；③ Shell `&&` 串联依赖、`\;` 并列独立检查，单条命令覆盖**全部受影响目标**的执行+验证+diff；④ 报错先全修再重跑；⑤ 不省检查、无新改动不重跑已通过检查 | 去 `GEMINI.md` 专属标题绑定，融合为通用 `## 执行效率与上下文卫生`，覆盖编程与办公文档/数据批处理 | 全 9 端入口规则文件 `## 执行效率与上下文卫生` |
| **图 2：`AI Team Architect`** | ① 最多 5 问摸底（一次 1 问附推荐项，已明事实不重问）；② 候选场景 ROI 对比（主推本月最省时 1 项 + 2 行说明其余为何暂缓）；③ **3–5 个单责角色**（唯一职责、明确非目标、**判断准则**、IO 格式、Done Well 完成标准、零职责重叠、单一主控对外）；④ **五段式可复用单角色提示词模板**；⑤ 精简工具栈（每项一句话证明必要性）；⑥ 轻量 QA（审核点 + 5 大失效模式 + 上线前手工验前清单 + 1 个成效指标）；⑦ 分步上线门禁（配置→手测→纠偏→下一角色准入）；⑧ **永久/外部操作必审批**与 **`START HERE FIRST`（第一步先做什么）** | 移除 `Claude Fable 5.2` 模型绑定；将 `[7-day]` 泛化为依赖驱动的分步上线门禁（不强制绑死 7 天） | 核心红线与审批门入 9 端入口；完整流水线入 `skills/office-collaboration/SKILL.md`、`references/ai-team-blueprint.md` 及 Claude/Gemini `/office-plan` 命令 |
| **图 3：`Karpathy autoresearch Ratchet Loop`** | ① 四输入 + 确定性可复现评估（`10s–45s`）；② **锁定评估器 SHA-256** + 目录外 **5–10 条未见 `heldout`** + Run 0 基线与坏修改冒烟；③ 严格划界（仅改 `TARGET`，禁改评估器/夹具/留出集/未批依赖）；④ 重定向 `run.log` 仅抽指标行，崩/超时读末尾 50 行；⑤ **简洁胜出（Cleanup Win：持平删代码=胜，大量 hack 换 +0.1%=丢弃）**；⑥ **有噪声至少 3 种子且增益 `> 1 std`**；⑦ TSV 制表符日志（禁逗号）+ 平台期三步破局；⑧ 前缀稳定保缓存、不中途切推理档位、**15–20 轮输出约 15 行 `HANDOFF` 建议新会话**；⑨ 终验跑 `heldout` 并输出基线 vs 终态对比与 Top 3 贡献 | 移除 `Gemini 4 Neon` / `agy` 专属绑定；**防互博关键改造**：① 禁止自动 `git commit` / `git reset --hard`，改为工作区文件级干净回退（不连带丢弃用户原有未提交改动）；② 前端/UI 目标默认遵守“禁未授权浏览器 UI 测试”（未授权标 `[未验证]`） | 核心原则入 9 端入口 `## 改动与迭代原则` 与 `## 缓存与续航卫生`；完整手册入 `skills/development-workflow/references/ratchet-optimization.md` 及 Claude/Gemini `/ratchet` 命令 |

---

## 四、跨 9 端物理零耦合与防互博架构总表

```mermaid
flowchart TB
  Core["通用方法母本（去模型/去工具绑定）<br/>审慎判断 + 图1批处理 + 图2办公/多角色 + 图3棘轮 + 三态验证"]

  Core --> C1["1. Claude Code<br/>~/.claude/CLAUDE.md（严禁AGENTS.md）<br/>9技能 + 4角色 + 10命令 + 4安全Hooks + idle-compactor"]
  Core --> C2["2. ChatGPT / Codex<br/>~/.codex/AGENTS.md + Custom Instructions(<1500字)<br/>local-marketplaces & cache/1.3.0 双同步 + Starlark + idle-compactor(24m)"]
  Core --> C3["3. Trae CN<br/>~/.trae-cn/user_rules/AGENTS.md<br/>9+3技能 + 4角色 + watcher.py(30m)"]
  Core --> C4["4. Qoder CN<br/>~/.qoder-cn/rules/AGENTS.md<br/>9+1技能 + 4角色 + qoder_hook.py + idle-compactor(30m)"]
  Core --> C5["5. Cursor<br/>~/.cursor/AGENTS.md + harness-adapter/00-agents.mdc<br/>9+2技能 + 4角色 + guard.py + idle-compactor(30m)"]
  Core --> C6["6. OpenChamber / OpenCode<br/>~/.config/opencode/AGENTS.md<br/>OpenCode.exe托管 + 9+2技能 + 4角色 + plugins/idle-compact"]
  Core --> C7["7. DeepSeek Harness (DSH)<br/>~/.dsh/AGENTS.md<br/>9+2技能 + 4角色 + cordis.patch.yml + dsh-idle-compact"]
  Core --> C8["8. Gemini CLI（已彻底解耦）<br/>~/.gemini/extensions/development-methods/AGENTS.md<br/>9技能 + 4角色 + 10 TOML命令 + gemini_hook.py(ms) + idle-compressor"]
  Core --> C9["9. Antigravity（已彻底解耦）<br/>~/.gemini/config/plugins/development-methods/rules/AGENTS.md<br/>9技能(含graph-refresh) + 4角色 + guard.py(protojson) + idle-context-compactor"]
```

### Antigravity 与 Gemini CLI 彻底解耦设计（`v18.2.0` 核心突破）

- **旧架构隐患（`v18.1.0`）**：`~/.gemini/AGENTS.md` 被 Gemini CLI 与 Antigravity 共同读取，且 Gemini CLI 目录内完全缺失 `skills/` 与 `catalog/`（`skills=0`）。
- **新架构（`v18.2.0`）**：依据 Gemini CLI 官方文档 `docs/extensions/reference.md`，在 `~/.gemini/extensions/development-methods/` 建立独立原生扩展（`gemini-extension.json` 声明 `"contextFileName": "AGENTS.md"`），完整放置独立 `AGENTS.md`、9 个核心技能、6 份通用参考、`catalog/` 与 `templates/`，并补齐 10 个 `.toml` 命令与 `scripts/check-config.py`；同时**删除顶层 `~/.gemini/AGENTS.md`** 且保持 `~/.gemini/skills/` 不存在。
- **结果**：Antigravity（`~/.gemini/config/plugins/development-methods/rules/AGENTS.md`）与 Gemini CLI（`~/.gemini/extensions/development-methods/AGENTS.md`）实现 **9 个工具 = 9 份独立物理规则文件 + 9 套独立技能树，零文件共享、零双载、零撞名**。

---

## 五、附录：ChatGPT Web / Desktop 粘贴版与 9 端自检命令速查

### 附录 A：ChatGPT Custom Instructions（已实测 `< 1,500` 字符，同时保存于 `~/.codex/docs/chatgpt-custom-instructions.md`）

```text
请以全链路中文（代码、标识符、路径、命令、专有术语除外）和我高效协作，覆盖编程开发与高效办公：

1. 审慎判断（最高优先级）：你不能总是假设我非常清楚自己想要什么和该怎么得到。请保持审慎，从原始需求和问题出发，如果动机和目标不清晰，停下来和我讨论（一次一问附推荐项，最多5问）。如果目标清晰但是路径不是最短，告诉我，并且建议更好的方案（对比2-3个候选ROI后推荐最短易维护路径）。
2. 改动与极简原则：局部做最小改动，多处重复问题在公共层统一修正；不为假设未来添加抽象或静默回退；同等效果下优先更简洁、删减冗余的方案，连续2次同思路失败立即停下换向。
3. 办公与外部边界：写报告、纪要、表格、PPT或对外沟通草稿时结论与数据先行，按需先5问摸底并比选ROI；严格区分[已实测验证]、[代码推断]与[未验证]，绝不编造数字或来源。对外发布、发送邮件/消息、删除资产、花钱或任何永久外部变更前，必须停下确认影响并获我明确批准；绝不索要密码或密钥。
4. 多角色与验证交付：复杂任务明确唯一分工、非目标、判断准则与不重叠边界；输出先给结论，不跳过检查；复杂方案或办公交付结尾单列“## 第一步先做什么”，只给1个可立即执行的具体动作。
```

### 附录 B：跨 9 端离线校验命令速查（全程不启动 `claude`）

| 工具 | 离线静态与单元测试命令 |
| --- | --- |
| **Claude Code** | `python C:/Users/DELL/.claude/scripts/check-config.py`<br>`python C:/Users/DELL/.claude/hooks/tests/test_hooks.py`<br>`python C:/Users/DELL/.claude/hooks/idle-compactor/tests/test_idle_compactor.py` |
| **Antigravity** | `python C:/Users/DELL/.gemini/config/plugins/development-methods/scripts/check-config.py`<br>`python C:/Users/DELL/.gemini/config/plugins/development-methods/hooks/tests/test_hooks.py`<br>`python C:/Users/DELL/.gemini/config/plugins/idle-context-compactor/tests/test_idle_compactor.py`<br>`agy plugin validate C:/Users/DELL/.gemini/config/plugins/development-methods`<br>`agy plugin validate C:/Users/DELL/.gemini/config/plugins/idle-context-compactor` |
| **Gemini CLI** | `python C:/Users/DELL/.gemini/scripts/check-config.py`<br>`python C:/Users/DELL/.gemini/hooks/development-guards/tests/test_gemini_hooks.py`<br>`python C:/Users/DELL/.gemini/hooks/idle-compressor/tests/test_idle_compressor.py` |
| **ChatGPT / Codex** | `python C:/Users/DELL/.codex/hooks/development-guards/tests/test_native_hooks.py`<br>`python C:/Users/DELL/.codex/hooks/idle-compactor/tests/test_idle_compactor.py` |
| **Cursor** | `python C:/Users/DELL/.cursor/hooks/development-guards/tests/test_native_hooks.py`<br>`python C:/Users/DELL/.cursor/hooks/idle-compactor/tests/test_idle_compactor.py` |
| **Qoder CN** | `python C:/Users/DELL/.qoder-cn/hooks/development-guards/tests/test_qoder_hooks.py`<br>`python C:/Users/DELL/.qoder-cn/hooks/idle-compactor/tests/test_idle_compactor.py` |
| **Trae CN** | `python C:/Users/DELL/.trae-cn/scripts/idle-compactor/tests/test_trae_compactor.py` |
| **OpenChamber / OpenCode** | `node C:/Users/DELL/.config/opencode/scripts/test_idle_compact.mjs` |
| **DeepSeek Harness (DSH)** | `node C:/Users/DELL/.dsh/plugins/dsh-idle-compact/test_dsh_idle_compact.mjs` |
