# Architecture Index

This file is a resolver, not an independent architecture specification.

1. Read the [baseline manifest](./baseline.md).
2. Resolve and SHA-256-check the single canonical Markdown artifact named by that manifest.
3. Verify the retained historical PDF against the manifest's separate `previous_sha256` provenance value.
4. Apply approved decisions in [`decisions/`](./decisions/) through the documented architecture process.

The manifest and this index contain discovery and migration metadata only. They do not summarize, replace, or silently reinterpret the canonical Markdown. The PDF is an immutable pre-migration snapshot, not an active second canonical source. The Markdown remains frozen under the same ACP/ADR approval rule.

Previous accepted revision: v1.1 conflict resolution under ADR-0003. The manifest separates current revision semantics from ADR-0002 historical representation-only migration. Review/CI acceptance status is recorded in the current task and evidence; historical PDF bytes remain immutable.

Current client clarification accepted at e7c80c7: Android Kotlin/Jetpack Compose Mobile plus Web/Desktop/shared TypeScript, v1.1 under ADR-0005; canonical bytes/hash unchanged by closure. Acceptance discovery below records scoped waiver and remaining administrative confirmation; S2 OPEN.

## Accepted clarification discovery (2026-10-01)

Fresh independent Review accepts clean e7c80c726d4799ba3ddab026266be638c9e6b252 under scoped Human GString waiver; original4b5 Review FAIL immutable. Exactpush36881391141 selected5SUCCESS/8correctinactive and PR36881397009 all13/every stepSUCCESS. Canonicalaa2398020beeda5f7f9456aac346da57bd8b75212192123c943c35dfdc80f84c/PDF546915 unchanged. ADR0005 effective at accepted prerequisite. Evidence: spec/progress/evidence/LOOP1-CLIENT-ARCH-CLARIFICATION-001/2026-10-01-coordinator-resume/acceptance.md. Earlier pending paragraphs are historical; later administrative closure needs NEW independent Review/exactHEADCI before S2activation. No product/contract change; S1PASS/S2OPEN.

## UI 修订候选（2026-10-03）

ADR-0006 记录 Human 明确的客户端 UI、设计与截图验收决定，以及仅适用于 S2 的插件执行禁令。通过 baseline.md 的当前哈希和 ui_revision_adr 字段解析。候选仍待独立 Review、精确 HEAD 托管 CI 和集成后 main 验证；已接受 main 仍是最后已知良好提交。decisions/client-ui/ 和 spec/acceptance/client-gui.md 的从属说明不建立第二份规范权威或公共契约权威。ADR-0005 仍是基础技术来源；保留 S4 经审查的沙箱 Render Bundle。

## UI 冻结验收发现（2026-10-03）

上述候选说明保留为历史过程。ADR-0006 / UI 规范内容已在候选 33cc754、PR12 实际 main 4f18d222 独立 Review 与精确 HEAD CI 接受，并已同步主仓库；当前规范哈希不变。完整证据：`spec/progress/evidence/LOOP1-CLIENT-UI-ARCH-001/accepted-freeze/acceptance.md`。收尾记录仍在 review，S1 PASS / S2 OPEN，不启动后续产品任务。

## 当前 MVP 任务规划补充

通过 baseline.md 的 planning_revision_adr/approval_source/previous_sha256 解析 ADR-0007 与本轮 Human 请求。当前 canonical hash 记录规划候选，v1.1 不变；ADR-0006 已接受 UI 内容保持权威。仅新增 LOOP1-CLIENT-GUI-001，原 WEB 和 S3～S6 承接 GUI acceptance。待新的独立 Review、精确 HEAD hosted CI 与 protected integration/实际 main 同步接受后生效；此前不得实施 SEND。

## MVP 规划接受发现

planning_revision_adr对应ADR-0007的canonical16e9c7b4已接受于candidate7466ce7/PR14/actualmain b60f116并同步主仓库。证据见mvp-planning/closure/acceptance.md。此前候选pending语句为历史；此接受发现不改变canonical字节，不建立S2PASS。收尾metadata仍保留review至独立闭环，本轮随后只执行SEND。

## Sync transport prerequisite candidate (2026-10-03)

Resolve sync_revision_adr/approval_source/previous_sha256 in baseline.md for Human-authorized ADR-0008 additive public HTTPS binding at canonical section11.5. New candidate independent Review/exact-head hosted CI/protected integration/actual-main synchronization pending. No Go/client runtime acceptance. Concrete Go plan requires Human consent after prerequisite acceptance; SYNC stays backlog pending real service input, S2 OPEN.

## Sync transport 接受发现 (2026-10-03)

ADR-0008 / 公开 HTTPS Sync 绑定 已在 candidate b8200783ea3eadc1ed4e4050238f051a7ab708b3 / PR18 actual main c2ff0502fdad80f463abe038a960ca1b798e6d7a 通过 fresh independent Review 与 精确 HEAD CI 接受，并同步 H:/IM-platform。 canonical ef90846ba380df14086795a3c58aef43f6503447fe0cb83ee2d0772d725d8e03 / v1.1 / 历史 PDF 不变。 证据：spec/progress/evidence/LOOP1-SYNC-TRANSPORT-001/acceptance/acceptance.md。 此前 pending 段落为历史过程。 Go 产品仍待 方案展示后 Human 同意；SYNC backlog/S2 OPEN。 本收尾记录另待独立 Review/CI/同步。

## 最小原生 GUI 前置候选发现（2026-10-04）

通过 baseline.md 的 native_revision_adr/native_approval_source/native_previous_sha256 解析 Human 批准的 ADR-0009、§6.1/§6.5 与窄原生 policy。APPROVED_PENDING_FREEZE：新独立 Review、exact-head hosted CI、protected integration/actual-main 验证及安全同步待完成。ADR-0005 基础 policy、v1.1/PDF/历史不变；GUI backlog/S1 PASS/S2 OPEN。证据：spec/progress/evidence/LOOP1-CLIENT-NATIVE-ARCH-001/approval.md。


## Native freeze accepted discovery (2026-10-08)

Native authority freeze independently accepted: candidate `89cacae924be7ae3e85c13779e99f9f463d2c6f8`, protected PR25 actual main `6a87751087de5b4063445d0fba9fe94534507a57` and safe main synchronization PASS. Exact candidate push37656041487/PR37656059375 and actual-main37657410444:5selected jobs SUCCESS,8classifier-false normally inactive, nofailedsteps. Fresh candidate Review and new same-role actual-main audit are independently bound to their exact SHA; canonical a6b1670/PDF546915/v1.1 unchanged. Task branch task/LOOP1-CLIENT-NATIVE-ARCH-001-close; receipt preserves781unknown files/status/index and recovery/s1-handoff-20261001 branch. Source approval choices unchanged; no product/contract/schema/ACK/security change, no GUI/Windows/S2 PASS. Earlier pending/blocked statements are preserved historical snapshots. Evidence: spec/progress/evidence/LOOP1-CLIENT-NATIVE-ARCH-001/acceptance-20261008/acceptance.md.

## S2 客户端补充规划候选

通过baseline的supplement_revision_adr/supplement_approval_source/supplement_previous_sha256解析ADR-0012。规范§6.6/§15/§19/§20/附录A追加WEB→STATE→UI-REF→I18N→S2 Gate；v1.1、原PDF与旧接受历史不改。本轮只交付三个backlog及规划独立闭环，S2 OPEN；新候选接受/集成同步待完成。

补充索引：[规范§6.6](frozen-architecture.md#section-6-6)、[ADR-0012](decisions/ADR-0012-client-supplement-planning.md)、[补充验收](../acceptance/client-supplement.md)、[STATE](../tasks/backlog/LOOP1-CLIENT-STATE-001.md)、[UI-REF](../tasks/backlog/LOOP1-CLIENT-UI-REF-001.md)、[I18N](../tasks/backlog/LOOP1-CLIENT-I18N-001.md)。Task链接反映本规划backlog交付，未来队列移动按精确ID解析。


## S2 客户端补充规划接受发现（2026-10-10）

前述supplement候选/pending文字保留为历史。ADR-0012在candidate 8b52a56403a5a761a12d94e4fabf4f2cf82f63d0 / protectedPR31 actualmain 9f99cfda1cecfc85c0acf3ae8db979f622c97a02经fresh independent Review与exact candidate/PR/actualmain hostedCI（各14selected成功）及H:/IM-platform安全同步接受，canonical efbe04c7/v1.1/PDF与旧谱系不变。证据：spec/progress/evidence/LOOP1-CLIENT-SUPPLEMENT-PLAN-001/acceptance/acceptance.md。此行政闭合候选另待新Review/CI/actualmain/safe sync。三产品backlog，S2 OPEN；本轮stop，不实施产品/Gate。


## S2 群聊规划候选（2026-10-15）

baseline的group_revision_adr/group_approval_source/group_previous_sha256解析Human批准的[ADR-0013](decisions/ADR-0013-group-planning.md)、canonical§4.3/§6.7/§15/§19/§20/附录A/B及本轮当前hash。I18N→LOOP1-GROUP-001→S2 Gate；[群领域](../domain/group.md)、[不变量](../invariants/group.md)、[验收](../acceptance/group.md)与[产品Task](../tasks/backlog/LOOP1-GROUP-001.md)从属canonical/contracts。语言激活仍I18N。独立两审/精确CI/受保护合入/实际main/安全同步PENDING；GROUP backlog、S2 OPEN。本轮只规划及接受同步后STOP，旧接受/PDF/FAIL/Recorder保持。

## Java technology candidate (2026-11-13)

Resolve baseline java_revision_adr and java_approval_source for [ADR-0014](decisions/ADR-0014-java-technology.md) and canonical §3.2. Human-approved minimal Java stack plus BCrypt-only compatibility primitive; independent freeze acceptance pending. No Java product activation; S1/S2 PASS retained, S3 OPEN.

## S4 架构启动候选

通过 [baseline manifest](./baseline.md) 的 s4_revision_adr 和 s4_approval_source 解析 [ADR-0015](decisions/ADR-0015-s4-plugin-platform.md)、设计输入哈希与人工决定。canonical §§8–9、20 记载分类语义与依赖。候选尚待独立接受；S3 PASS，S4 Gate OPEN。

## S4 架构接受（2026-11-30）

[ADR-0015](decisions/ADR-0015-s4-plugin-platform.md) 的上述候选已在 PR113 actual main `3c4a2b63bdb2d28744852f20443827b634784207` 接受并同步。查阅 [独立验收收据](../progress/evidence/LOOP1-S4-ARCH-001/acceptance/arch-audit.json) 以及 [S4 启动检查点](../progress/checkpoints/2026-11-30-s4-architecture.md)。REG 进入契约准备，S4 Gate OPEN。

## REG 分类登记冻结候选

REG 的四项架构决定依 [ADR-0016](decisions/ADR-0016-registry-contract-boundaries.md) 与 baseline.md 的 reg_approval_source 解析。当前正文哈希绑定 §8.1 冻结候选，S4 Gate OPEN。

## S4 业务插件 Wasmtime 宿主冻结候选

[ADR-0017](decisions/ADR-0017-wasmtime-worker.md) 与 [Human 决定](../progress/evidence/LOOP1-PLUGIN-WASM-001/freeze-approval.md) 对应本次语义修订。现行正文按 [manifest](baseline.md) 校验。验收状态随 [任务进度](../progress/current.md) 恢复。

## S4 业务 Wasm 来宾 ABI 与 Action 身份

[ADR-0018](decisions/ADR-0018-business-wasm-guest-abi.md) 记录获批决定、兼容与恢复方式。机器可验证的 ABI 描述和数据格式由 contracts/plugin-api/ 持有。正文与原始决定按 [manifest](baseline.md) 核验。

## 群会话呈现区域及三端宿主

[ADR-0019](decisions/ADR-0019-conversation-surface.md) 记录 Registry 2.1、实例权限和三端隔离的批准。规范正文和 Human 批准摘要见 [manifest](baseline.md)，验收状态见[任务进度](../progress/current.md)。

## 三端宿主加载及历史读取

[ADR-0020](decisions/ADR-0020-surface-delivery-and-history.md) 记录 [Human 批准](../progress/evidence/LOOP1-PLUGIN-UI-001/host-freeze/human-approval.md) 的边界。通过 [manifest](baseline.md) 验证现行正文、上次摘要及批准链，再从[当前任务](../progress/current.md)核对冻结及产品状态。

群插件管理见 [ADR-0021](decisions/ADR-0021-group-plugin-lifecycle.md) 和正文 §9.1–9.3。[批准原文](../progress/evidence/LOOP1-PLUGIN-LIFE-001/freeze/human-approval.md) 与迁移 0007 的接受状态按 LIFE 任务收据核实。

业务消息、投票和业务包呈现见 [ADR-0022](decisions/ADR-0022-plugin-messages-and-polls.md) 和[批准记录](../progress/evidence/LOOP1-PLUGIN-FIX-001/freeze/human-approval.md)。由 baseline.md 中 fix 字段解析，验收状态见任务进度。
