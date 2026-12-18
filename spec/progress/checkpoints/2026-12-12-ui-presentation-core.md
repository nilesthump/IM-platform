# 群会话呈现双后端恢复点

[PR127 整合收据](../evidence/LOOP1-PLUGIN-UI-001/presentation-core/pr127-main-audit.json)确认主线 `8c07061f7a073aa7418f9a4f9705e1c63ac7593f` 已冻结 [OpenAPI 1.0.0](../../../contracts/http/presentation.openapi.json) 和 0006。沿用 Registry 2.1、实例授权 v2、Sync v1 及[群呈现向量](../../../contracts/fixtures/group/presentation.json)。

任务分支 `task/LOOP1-PLUGIN-UI-001` 上的 [双后端验证](../evidence/LOOP1-PLUGIN-UI-001/presentation-core/verification.md) 记录产品提交、局部失败和复验。部署先应用 0006，再启用对应 Core 和 Gateway。应用降级保留已提交的配置修订和请求回执。清空呈现不会清空修订。已有配置或回执时禁止回退表结构。

## 2026-12-18 核实的双后端恢复点

[PR128 双审、托管验收与同步收据](../evidence/LOOP1-PLUGIN-UI-001/presentation-core/pr128-main-audit.json)绑定分支 `task/LOOP1-PLUGIN-UI-001`、候选 `71e7326429ee24b1e8268cc8e0dfe945fd959359` 及实际 main `19618ce15a5569dc65f36c3e4103f0625ee22d4e`。两者 Git 树相同。恢复使用 0006 及上述冻结契约。三端宿主未完成，任务 active，S4 OPEN。

后续[签名制品读取与撤权复验](../evidence/LOOP1-PLUGIN-UI-001/presentation-core/artifact-reads.md)独立记录。最新审查和整合步骤按 [current.md](../current.md) 恢复。
