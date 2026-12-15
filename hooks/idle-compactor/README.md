# Claude Code 缓存/会话失效前 30 分钟自动压缩

本目录为 Claude Code 本端独立的生命周期闲置压缩模块（全程离线校验，严禁在未授权情况下拉起真实 `claude` 进程）。

## 机制

1. 在 `settings.json` 注册非阻断的 `Stop`、`UserPromptSubmit`、`PreCompact`、`SessionEnd`（均设 `timeout: 5`）。
2. 默认按 `cache_ttl_minutes = 60` 与 `pre_expiry_lead_minutes = 30` 在空闲 `30` 分钟趁热触发（短 TTL 自动提前），支持 `>= 6` 轮且 `>= 25k` tokens 常规任务以及 `>= 40k` tokens 单轮重度任务直通，过滤 `isSidechain` 子代理，自动清理超过 7 天的旧队列记录。
3. 执行时通过环境变量 `CLAUDE_IDLE_COMPACT_ACTIVE=1` 与 `stop_hook_active` 双重防递归，且不硬编码固定模型（`small_model: ""`）。

## 纯离线单测（绝不启动 `claude`）

```powershell
python C:/Users/DELL/.claude/hooks/idle-compactor/tests/test_idle_compactor.py
```
