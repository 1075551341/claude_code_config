# {{PROJECT_NAME}} — Claude 入口

> **作用域说明**：本模板仅用于 Claude Code 项目入口，不作通用模板。

@AGENTS.md

<!-- Claude 本端只以 `CLAUDE.md` 为入口；项目若需共享 AGENTS.md，在项目 `CLAUDE.md` 中显式 `@AGENTS.md` 导入，不依赖隐式回退。若本业务项目内仅单端使用，可直接删除 `@AGENTS.md` 并把约定写在本文件。 -->
如本项目确需 Claude 原生 hooks 或 MCP，按当前版本文档配置，并验证实际作用域与加载结果。
本项目规则和运行配置不引用其他工具或用户全局目录。
