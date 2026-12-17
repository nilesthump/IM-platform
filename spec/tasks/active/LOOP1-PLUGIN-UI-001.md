---
task_id: LOOP1-PLUGIN-UI-001
title: 三端插件 UI 宿主与受限群会话呈现
status: active
owner: /root
stage: S4
gate: S4
---

# Goal

Web、Desktop 和 Android 宿主应能在授权区域呈现声明式 UI 和获准的自定义 Render Bundle。本切片按 PR127 已接受的最小群呈现契约和增量迁移 0006，在 Go 和 Java Core 接入成员读取和群主按预期修订更新两项 HTTPS 操作。


# Inputs

通过 `spec/architecture/README.md`、`spec/architecture/baseline.md` 校验单一规范正文及历史 PDF。适用 §2.1–2.3、§3、§6.1、§6.5、§8.1–8.2、§10 SRC-01 至 SRC-07、§11、§12 和 §20。已接受的 ADR-0005、0006、0009、0011、0012、0015 和 0016 界定客户端技术、界面、设备能力、偏好和插件制品责任。

业务依据为 `spec/domain/sync-plugin.md`、`spec/invariants/sync-plugin.md`、`spec/acceptance/s0-sync-plugin.md` 和 `spec/acceptance/client-gui.md`。执行 `spec/governance/minimality.md`、`spec/governance/execution-boundaries.md`、`spec/governance/independent-review.md`、`spec/governance/technology-selection.md` 与 `spec/governance/error-handling.md`。

当前接入须读取 `contracts/plugin-api/registry-v2.1.schema.json`、`contracts/plugin-api/registry-policy-v2.1.json`、`contracts/fixtures/registry/surface-v2.1.json`，以及 `contracts/database/migrations/0005_registry_2_1.up.sql` 和配套回退脚本。既有契约为 `contracts/plugin-api/v1.schema.json`、`contracts/plugin-api/policy-v1.json`、`contracts/plugin-api/registry-v2.schema.json`、`contracts/plugin-api/registry-policy-v2.json`、`contracts/http/registry.openapi.json`、`contracts/fixtures/registry/golden.json`、`contracts/fixtures/sync-plugin/golden.json` 和 `contracts/database/migrations/0003_plugin_registry.up.sql`。人工决定及设计书来源见[领取记录](../../progress/evidence/LOOP1-PLUGIN-UI-001/intake.md)。当前冻结依据为[Human 批准](../../progress/evidence/LOOP1-PLUGIN-UI-001/freeze/human-approval.md)和 [ADR-0019](../../architecture/decisions/ADR-0019-conversation-surface.md)。

当前输入还包括 [Human 决定与范围](../../progress/evidence/LOOP1-PLUGIN-UI-001/presentation/approval.md)、[草案](../../progress/evidence/LOOP1-PLUGIN-UI-001/registry21/presentation-contract-draft.md)、`contracts/http/group.openapi.json`、`contracts/errors/http-errors.schema.json`、`contracts/plugin-api/instance-grants-v2.schema.json`、`contracts/websocket/sync-v1.schema.json`、`contracts/database/README.md` 及当前有序迁移 0001 至 0006。产品权威为 `contracts/http/presentation.openapi.json`、`contracts/fixtures/group/presentation.json`、`contracts/database/migrations/0006_group_presentation.up.sql` 及配套回退脚本。群会话呈现遵循 §8.1、§8.2 及 ADR-0019。

# Technology Authorization

按 §3.2、§8.2、§11 和 ADR-0014、0019，沿用现有 Go HTTP、pgx、Java Spring MVC、Spring JDBC、Jackson 与 PostgreSQL。两种 Core 负责群授权、配置、回执、Sync 及 Outbox 事务。Java Gateway 负责代理已批准的路由。

# Dependencies

PR127 实际 main `8c07061f7a073aa7418f9a4f9705e1c63ac7593f` 已通过独立双审、托管 CI、受保护合入和安全同步。[主线收据](../../progress/evidence/LOOP1-PLUGIN-UI-001/presentation-core/pr127-main-audit.json)

# Allowed Paths

- spec/tasks/active/LOOP1-PLUGIN-UI-001.md
- spec/progress/current.md
- spec/progress/checkpoints/2026-12-12-ui-presentation-core.md
- spec/progress/evidence/LOOP1-PLUGIN-UI-001/presentation-core/**
- backend/go/core/http.go
- backend/go/core/presentation.go
- backend/go/core/registry.go
- backend/java/gateway/auth/Gateway.java
- backend/java/core/auth/CoreAuth.java
- backend/java/core/im/Presentation.java
- tests/e2e/go_tls_messaging.py
- tests/e2e/presentation_tls.py

上述 `allowed_paths` 按 SRC-01 至 SRC-07 限定为 Core 接入、Java Gateway 路由、双后端 HTTPS 实测及任务交接。

# Error Handling Review

声明式或自定义包的已知拒绝须记录实际原因。仅在旧版本仍获授权且与当前配置兼容时才恢复它；否则回到默认界面，历史消息保留 fallback TEXT。内部错误和原型测试失败须显式失败。每个保留的捕获或回退应说明故障、依据和实际恢复。最终候选先由未参与实现或修复的常规审查人检查，再由另一位全新审查人逐文件做错误处理专项；两份报告均绑定同一 SHA。

# Acceptance

1. PR124 准备切片给出新版群会话插槽和对应权限的最小契约建议及兼容向量。区分注册声明、审核、用户同意和逐次实际授权。旧包、旧签名和七个旧插槽保持原义，旧宿主能保持默认呈现。明确需要的增量存储变更、保留旧引用和回退条件。
2. 在真实浏览器、Windows 桌面宿主及 Android Studio 模拟器分别以原生测试手段验证同一场景：授权呈现，撤回后回到宿主默认界面或文本回退。各自记录来源身份、授权调用、拒绝非授权来源或空间、撤权以及隔离宿主敏感接口的实测证据。记下具体版本、命令、结果与未执行项。Web 的插件选择只驻内存。不可用某一端成功推定另一端结果。
3. 产品阶段需要来自 Registry 已准入的实际制品、端侧复验、同区域单个呈现、显式默认优先、同群修订与本机结果分别记录、撤权与历史回退，以及纯 UI 包无后端加载、执行、订阅、后台任务的证据。显著视觉变化按 client-gui 做真实设备或模拟器截图审批。S4 Gate、生命周期和正式样包验收另行进行。
4. PR125 冻结切片独立核验 §6.1 与 §8.1–8.2 的获批边界和 ADR-0019 来源，单独验证 Registry 2.1 的有效与拒绝样例、实例授权、既有两个 HTTPS 操作的分派、新旧签名及读写兼容。用 PostgreSQL 16 实际验证升级、旧行保留、有新格式引用时拒绝回退及无新行时恢复旧约束。
5. 最终交付需常规独立 Review 检查实际职责、依赖、最小性与兼容，另一全新错误专项通过后才提交托管 CI；核对适用作业、受保护合入、实际 main 验收和主目录安全同步。最终候选的两项独立审查与托管验收须绑定同一最终提交。
6. 在 Go 和 Java 的实际 HTTPS 入口检验三类 2.1 包、签名与回执、不可变版本冲突、成员资格和用途、原始内容读取、停写后的重放与 2.0 新登记，验证混合版本备份恢复。PR126 记录了两项操作的草案。
7. 新操作只接受群主选择已安装的确定版本或恢复默认。校验会话、群角色、当前成员与实际授权、最小投影、权限撤销、过时修订、同输入回执、异输入冲突、无变化重试和通知收件人。验证 0005 有数据时升级、清空选择后修订保留、旧行不变、回执不可变、存在配置或回执时拒绝有损回退。真实双后端并发、提交故障与通知验收属于冻结后的产品接入。
8. 在两端真实 HTTPS 入口验证版本和用途绑定、同修订撤权、资格隔离、角色与会话、并发更新及回执重放、事务故障与全部有效成员的 Sync 和 Outbox。

# Forbidden

不改已发布的 v1、Registry 2.0、历史迁移、签名、既有 ACK 和权限语义。不把原型当作产品或以试验格式签发真实授权。不扩大 Web 存储、不放开宿主凭据、顶层导航、原生接口、任意网络或跨空间访问。基础 IM、生命周期及 S4 Gate 不在当前切片内。

# Minimality

每群一份配置，按操作者、群和请求保留原始回执。配置中的用途来自实例实际授权。事件复用 Sync v1。现有七个插槽及 Web 仅内存选择遵守原边界。

# Verification

运行 `go -C backend/go test ./...`、`python -Xutf8 -B tests/e2e/parity.py`、`tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`、`python -Xutf8 -B tools/verify_frozen_architecture.py`、`python -Xutf8 -B ci/check_architecture.py --scope all --json`、`python -Xutf8 -B contracts/http/verify-group.py`、`pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1`、`python -Xutf8 -B -m unittest discover -s tests/contract/group -v`、`node contracts/plugin-api/verify-registry.mjs`、`python -Xutf8 -B contracts/plugin-api/verify-instance-grants.py` 和 PostgreSQL 16 上 DB_TEST_ENABLE=1 的 `python -Xutf8 -B -m unittest discover -s tests/database -v`。

# Evidence

[原型](../../progress/evidence/LOOP1-PLUGIN-UI-001/prototype/report.md) · [Registry 2.1 冻结](../../progress/evidence/LOOP1-PLUGIN-UI-001/freeze/verification.md) · [双后端接入](../../progress/evidence/LOOP1-PLUGIN-UI-001/registry21/acceptance.md) · [本轮批准](../../progress/evidence/LOOP1-PLUGIN-UI-001/presentation/approval.md)

# Handoff

已验收主线为 PR127 的 `8c07061f7a073aa7418f9a4f9705e1c63ac7593f`。分支 `task/LOOP1-PLUGIN-UI-001`，工作树 `H:/.codex/worktrees/u/IM-platform`。/root/apply_go_surface、/root/apply_java_surface 依次负责各自 Core，/root 负责双端验收和整合。任务 active，S4 OPEN。

[本轮双后端验收](../../progress/evidence/LOOP1-PLUGIN-UI-001/presentation-core/verification.md)记录了产品提交 `33ce5af7d7ee1c4b7ea3188dfb13148a03795695`、上述命令与结果。两端 HTTPS、并发竞争、撤权、提交故障和真实 Sync 续读本地通过。原始游标断言的失败与修复、Java 研究追踪中断及复验已保留。客户端仍须在每次使用前重验授权。

# Next Action

本切片保持 active，S4 OPEN。审查和托管结果按最终提交的完整 SHA 查收，避免在被审提交中预写通过结论。收据目录为 `C:/Users/21441/.codex/visualizations/2026/12/10/01a260e1-0433-72c3-a9c2-c94f5a730251/release/`。按顺序核对 `regular-<sha>.json`、`error-<sha>.json`、`integration-<sha>.json`，三者应绑定同一个任务分支和候选。最后一份记录实际 main SHA、受保护合入、适用 CI 作业、步骤和主目录同步结果。缺少任一项时先恢复该环节。

确认本次整合收据完整后，按已批准的宿主边界推进三端真实制品验收，先核对各端的制品复验、同群同修订撤权、回到默认界面及历史文本回退。Web 选择仅在内存中保存。
