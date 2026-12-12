# 群会话呈现契约恢复点

起点为 PR126 主线 `2334d6aba4073fe5058b8267c8be1704aa254159`。[主线收据](../evidence/LOOP1-PLUGIN-UI-001/presentation/pr126-main-audit.json)记录 Registry 2.1 Go 与 Java 接入、独立双审、受保护合入、实际 main 验收与安全同步。

本轮任务分支 `task/LOOP1-PLUGIN-UI-001` 的 [OpenAPI 1.0.0](../../../contracts/http/presentation.openapi.json) 冻结两个操作和 [共用向量](../../../contracts/fixtures/group/presentation.json)。迁移 0006 持久保存修订、选择、实际用途及请求回执，任何一表仍有记录时拒绝回退。发布顺序是独立迁移工具先升级，支持新操作的 Core 随后上线。应用降级时保留两表与旧读取能力。Sync v1、Registry 2.1 与实例授权 v2 使用既有契约。

以 [current.md](../current.md) 的收据位置核查最终候选的独立常规审查、错误专项、实际 main CI 和同步结果后启用此恢复点。Go 与 Java 新入口、真实并发与客户端验收在后续进行。LOOP1-PLUGIN-UI-001 active，S4 OPEN。
