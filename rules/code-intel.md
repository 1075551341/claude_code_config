---
paths:
  - "**/*.{ts,tsx,js,jsx,mjs,cjs,vue,svelte,py,go,rs,java,kt,cs,cpp,c,h,rb,php,dart,swift,sql}"
---

# 代码智能工具协作路由（按路径按需加载）

跨文件依赖复杂或需要语义定位时，按索引时效和工具可用性选择以下方法：

1. **架构探索与调用链（CodeGraph）**：
   - 若仓根存在 `.codegraph/`，先确认 `<仓根>/.codegraph/daemon.pid` 是否存活：存活时由共享 daemon 自动同步，**勿手动运行 `codegraph sync` 或 `graph_freshness_cli.py ensure/refresh`**（防双写锁冲突）；未存活时按需执行本端 `tools/graph_freshness_cli.py ensure --cwd <精确Git仓根> --require-both --no-subprojects`（返回 `stale` 再执行 `refresh`，以退出 0 且 `fresh: true` 为准）。
   - 架构全貌、入口定位、跨文件调用链优先调用 `codegraph_explore`（显式传 `projectPath`）；已返回的源码不重复扫描。
2. **语义符号检索与重构（Serena）**：
   - 需要追踪跨文件引用、泛型关系或语义重构时，若选择 Serena，先确认当前项目与 LSP 状态。未激活时用 `activate_project` 指向仓根，已激活且正确则复用。已知位置的局部替换可直接用原生工具，不经 Serena 执行 Shell。
   - 若目标语言/模板确无 LSP 覆盖或激活报错，说明原因后用常规文本工具补充核验。
3. **精准读取与批处理**：
   - 没有可用索引时的文本检索，以及已知文件路径与行范围的精准读取/批改，直接使用原生工具，无需强走图谱仪式。
4. **收尾影响面提示（Code Review Graph）**：
   - 改动收尾按需运行 `code-review-graph update --brief` 与 `code-review-graph detect-changes --brief` 做影响面核验（仅提示不拦截，不装 git hook；`install` 必带 `--no-instructions --no-hooks`）。
