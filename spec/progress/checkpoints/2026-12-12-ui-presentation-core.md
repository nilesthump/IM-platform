# 群会话呈现双后端恢复点

[PR127 整合收据](../evidence/LOOP1-PLUGIN-UI-001/presentation-core/pr127-main-audit.json)确认主线 `8c07061f7a073aa7418f9a4f9705e1c63ac7593f` 已冻结 [OpenAPI 1.0.0](../../../contracts/http/presentation.openapi.json) 和 0006。沿用 Registry 2.1、实例授权 v2、Sync v1 及[群呈现向量](../../../contracts/fixtures/group/presentation.json)。

任务分支 `task/LOOP1-PLUGIN-UI-001` 上的 [双后端验证](../evidence/LOOP1-PLUGIN-UI-001/presentation-core/verification.md) 记录产品提交、局部失败和复验。部署先应用 0006，再启用对应 Core 和 Gateway。应用降级保留已提交的配置修订和请求回执。清空呈现不会清空修订。已有配置或回执时禁止回退表结构。

本切片保持 active，S4 OPEN。审查和托管结果按最终提交的完整 SHA 查收，避免在被审提交中预写通过结论。收据目录为 `C:/Users/21441/.codex/visualizations/2026/12/10/01a260e1-0433-72c3-a9c2-c94f5a730251/release/`。按顺序核对 `regular-<sha>.json`、`error-<sha>.json`、`integration-<sha>.json`，三者应绑定同一个任务分支和候选。最后一份记录实际 main SHA、受保护合入、适用 CI 作业、步骤和主目录同步结果。缺少任一项时先恢复该环节。

确认本次整合收据完整后，按已批准的宿主边界推进三端真实制品验收，先核对各端的制品复验、同群同修订撤权、回到默认界面及历史文本回退。Web 选择仅在内存中保存。
