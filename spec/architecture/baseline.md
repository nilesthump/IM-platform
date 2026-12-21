# Frozen Architecture Baseline Manifest

- baseline_title: 面向十万级在线连接的可扩展分布式即时通信平台
- version: `v1.1`
- status: ADR-0022 已获 Human 批准，待独立冻结验收；S4 Gate OPEN
- canonical_format: `markdown`
- repository_path: `spec/architecture/frozen-architecture.md`
- sha256: `ab409ef0dfea181a6dc6600cae0245ae661ba829049eeb400640ba1418165eb9`
- previous_canonical_format: `pdf`
- previous_repository_path: `scalable-distributed-im-architecture.pdf`
- previous_sha256: `546915f639f30cd294f11390da3ade2ce6a85b620bf55727c2a90ca6017d7510`
- historical_migration_type: `representation_only`
- historical_semantic_change: `false`
- historical_migration_task_id: `LOOP1-ARCHDOC-001`
- historical_markdown_sha256: `ff498f37ade3328fac97a905d6cb8dd7148fed935af5173e69b6b48a14277e91`
- revision_type: `human_approved_client_clarification`
- semantic_change: `true`
- revision_task_id: `LOOP1-CLIENT-ARCH-CLARIFICATION-001`
- revision_adr: `spec/architecture/decisions/ADR-0005-client-technology-clarification.md`
- approval_source: `spec/progress/evidence/LOOP1-CLIENT-ARCH-CLARIFICATION-001/approval-and-recovery.md`
- baseline_date: 2026-10-01

## Historical ADR-0003 acceptance discovery

At that prior revision, the Markdown was the single canonical source under the explicitly approved revision. Stage-one bounded acceptance: fresh Review of a09f4fbb1dc497c46c8dc0b8901b0417c534fb2d and hosted run 36714913796 on exact head 3e6e89fa2b378f1fcb4c944466fef2e3bc905379, all ten jobs successful; evidence spec/progress/evidence/LOOP1-ARCH-REMEDIATION-001/hosted-acceptance.md. This does not accept pending stages two through four, source compliance or remediation/S1 Gate. This revision tightens executable source ownership and governance semantics; it is NOT the historical representation-only migration. ADR-0002 and its original v1.0 migration facts are immutable history. The PDF remains the byte-for-byte immutable historical snapshot and is not a second current authority. No public wire, database, ACK/Sync, compatibility or security boundary is changed.

## Current completion discovery (2026-10-01)

The preceding stage-one paragraph is its bounded historical acceptance point. Subsequent task/product acceptance is now recorded in evidence004/final-hosted-acceptance.md (d0ae52f / hosted36744072690). Administrative finalization requires a new independent Review and exact-head hosted run. Version, hashes, approval and historical source metadata remain unchanged; S1 product Gate OPEN.

## Current Human-approved clarification (2026-10-01)

- previous_revision_sha256: `83d124bba4b9c605ae29b637e1ea6f8aa55ec4fb7cc6f631f7c069c6f1f77c2e`
- previous_revision_type: `conflict_resolution`
- previous_revision_task_id: `LOOP1-ARCH-REMEDIATION-001`
- previous_revision_adr: `spec/architecture/decisions/ADR-0003-architecture-conflict-resolution.md`
- previous_revision_approval_source: `spec/progress/evidence/LOOP1-ARCH-REMEDIATION-001/approval-and-recovery.md`

All preceding acceptance paragraphs are historical bounded discovery, not acceptance of these changed bytes. Version remains v1.1; canonical bytes/hash changed under ADR-0005. Original PDF, representation-only migration and ADR-0003 facts remain historical unchanged. S1 now PASS through accepted E2E/pre-PR7 tree restored by PR8; S2 OPEN. This clarification candidate requires NEW independent Review and exact-head hosted CI before effectiveness/product implementation. No public contract or product source change.

Supplemental Human Desktop decision freezes Tauri + SQLx(SQLite) atomic native transaction adapter; separate tauri-plugin-sql execute calls cannot emulate transaction. Mobile is Android Kotlin + Jetpack Compose, validated on Android Studio emulator; Mobile TS/TBD is superseded before candidate acceptance. Approval supplement: spec/progress/evidence/LOOP1-CLIENT-ARCH-CLARIFICATION-001/human-desktop-sqlx-mobile-emulator-decision.txt.

- superseded_preacceptance_candidate_sha256: `ac0421074c41589d1d409cc91729953984839aea3c05e805608fcf7677da4f68`
- mobile_approval_source: `spec/progress/evidence/LOOP1-CLIENT-ARCH-CLARIFICATION-001/human-mobile-kotlin-compose-decision.txt`

Candidate188d24a5a53abaa136aa939fded5968dd5fe728f was never accepted. New Human Mobile decision supersedes its TS/TBD clause before Review/CI. Previous accepted revision remains83d124b, not the superseded candidate hash. Android Kotlin/Compose same-contract behavior leaves Web/Desktop/shared TypeScript and Desktop SQLx boundaries unchanged.

## Accepted clarification discovery (2026-10-01)

Fresh independent Review accepts clean e7c80c726d4799ba3ddab026266be638c9e6b252 under scoped Human GString waiver; original4b5 Review FAIL immutable. Exactpush36881391141 selected5SUCCESS/8correctinactive and PR36881397009 all13/every stepSUCCESS. Canonicalaa2398020beeda5f7f9456aac346da57bd8b75212192123c943c35dfdc80f84c/PDF546915 unchanged. ADR0005 effective at accepted prerequisite. Evidence: spec/progress/evidence/LOOP1-CLIENT-ARCH-CLARIFICATION-001/2026-10-01-coordinator-resume/acceptance.md. Earlier pending paragraphs are historical; later administrative closure needs NEW independent Review/exactHEADCI before S2activation. No product/contract change; S1PASS/S2OPEN.

## 当前 UI 修订候选（2026-10-03）

- ui_revision_type: `human_approved_client_ui_architecture`
- ui_semantic_change: `true`
- ui_revision_task_id: `LOOP1-CLIENT-UI-ARCH-001`
- ui_revision_adr: `spec/architecture/decisions/ADR-0006-client-ui-architecture.md`
- ui_approval_source: `spec/progress/evidence/LOOP1-CLIENT-UI-ARCH-001/human-request.txt`
- ui_supplement_source: `spec/progress/evidence/LOOP1-CLIENT-UI-ARCH-001/human-supplement.txt`
- ui_previous_sha256: `aa2398020beeda5f7f9456aac346da57bd8b75212192123c943c35dfdc80f84c`

以上基础修订字段保留 ADR-0005 的技术来源。最新 UI 修订为 ADR-0006；当前规范哈希为 a234bc06e33fd0ae08efd944331930320b8cf1d58800fa4e66886452d8084237。v1.1 保持不变；历史 PDF 和此前已接受谱系保持不可变。这是 Human 批准的候选，尚未生效：仍待新的独立 Review、精确 HEAD 托管 CI、集成/实际 main 验证与受保护同步。S1 PASS/S2 OPEN；不激活 GUI 或产品任务。

## UI 冻结验收发现（2026-10-03）

上述候选说明保留为历史过程。ADR-0006 / UI 规范内容已在候选 33cc754、PR12 实际 main 4f18d222 独立 Review 与精确 HEAD CI 接受，并已同步主仓库；当前规范哈希不变。完整证据：`spec/progress/evidence/LOOP1-CLIENT-UI-ARCH-001/accepted-freeze/acceptance.md`。收尾记录仍在 review，S1 PASS / S2 OPEN，不启动后续产品任务。

## 当前 MVP 规划修订（2026-10-03）

- planning_revision_type: `human_approved_client_mvp_task_planning`
- planning_semantic_change: `true`
- planning_revision_task_id: `LOOP1-CLIENT-UI-ARCH-001`
- planning_revision_adr: `spec/architecture/decisions/ADR-0007-client-mvp-task-planning.md`
- planning_approval_source: `spec/progress/evidence/LOOP1-CLIENT-UI-ARCH-001/mvp-planning/human-request.txt`
- planning_previous_sha256: `a234bc06e33fd0ae08efd944331930320b8cf1d58800fa4e66886452d8084237`

当前 sha256 指向本轮规范字节；保留 v1.1，历史 ADR-0005/0006 与既有 revision 字段仅为谱系，不是本轮验收。仅新增 CLIENT-GUI 产品 ID、复用既有任务 acceptance。新的独立 Review、exact-head hosted CI、protected integration/actual main 与受保护同步前不生效，不实施 SEND。历史 PDF 原字节、PR7/PR8/FAIL/Recorder evidence 不变。

## MVP 规划接受发现（2026-10-03）

上述planning候选段落保留为历史。ADR-0007当前规范16e9c7b4已在candidate7466ce7、PR14实际main b60f116a14f9265031bff255db500f3414f2a357通过fresh independent Review、精确候选与actualmain hosted CI，并受保护同步H:/IM-platform。完整证据：spec/progress/evidence/LOOP1-CLIENT-UI-ARCH-001/mvp-planning/closure/acceptance.md。v1.1/hash/PDF不变；本收尾候选另待新Review/CI/集成。本轮后续仅SEND；S1PASS/S2OPEN。

## Human-approved Sync transport candidate

- sync_revision_type: `human_approved_sync_https_binding`
- sync_semantic_change: `true`
- sync_revision_task_id: `LOOP1-SYNC-TRANSPORT-001`
- sync_revision_adr: `spec/architecture/decisions/ADR-0008-sync-https-transport.md`
- sync_approval_source: `spec/progress/evidence/LOOP1-SYNC-TRANSPORT-001/human-authorization.txt`
- sync_previous_sha256: `16e9c7b488e00dd39c7c2b5da7286c22be6ac67c163f0e89733bbe00297d0a3c`

Candidate only: fresh independent Review, exact-head hosted CI, protected integration/actual-main verification and main synchronization pending. Go product implementation additionally awaits Human consent to concrete plan after prerequisite acceptance. Existing wire shapes/PDF/prior accepted history unchanged; S2 OPEN.

分页修正候选：Human 保持 min(limit,100) 单页 cap，要求持续分页直到 terminal；批准见 paging-revision/human-authorization.txt。此前457c405b79ca068af2b398b9fbe49859810c455359b01dbfdb2d4c6d72a9d966为已审未 hosted 接受候选，保留谱系；新 SHA 须独立接受。

## Sync transport 接受发现 (2026-10-03)

ADR-0008 / 公开 HTTPS Sync 绑定 已在 candidate b8200783ea3eadc1ed4e4050238f051a7ab708b3 / PR18 actual main c2ff0502fdad80f463abe038a960ca1b798e6d7a 通过 fresh independent Review 与 精确 HEAD CI 接受，并同步 H:/IM-platform。 canonical ef90846ba380df14086795a3c58aef43f6503447fe0cb83ee2d0772d725d8e03 / v1.1 / 历史 PDF 不变。 证据：spec/progress/evidence/LOOP1-SYNC-TRANSPORT-001/acceptance/acceptance.md。 此前 pending 段落为历史过程。 Go 产品仍待 方案展示后 Human 同意；SYNC backlog/S2 OPEN。 本收尾记录另待独立 Review/CI/同步。

## Human 批准的最小原生 GUI 前置候选（2026-10-04）

- native_revision_type: `human_approved_minimal_client_native_capabilities`
- native_semantic_change: `true`
- native_revision_task_id: `LOOP1-CLIENT-NATIVE-ARCH-001`
- native_revision_adr: `spec/architecture/decisions/ADR-0009-client-native-capabilities.md`
- native_approval_source: `spec/progress/evidence/LOOP1-CLIENT-NATIVE-ARCH-001/approval.md`
- native_previous_sha256: `ef90846ba380df14086795a3c58aef43f6503447fe0cb83ee2d0772d725d8e03`

APPROVED_PENDING_FREEZE：当前 canonical 为窄原生能力候选；原 revision_adr/policy ADR-0005、UI/planning/Sync 谱系、v1.1/历史 PDF 保持。须经新独立 Review、适用 exact-head hosted CI、protected integration/actual-main 验证及安全主仓库同步。GUI backlog/S1 PASS/S2 OPEN，无产品/契约/schema 迁移。


## Native freeze accepted discovery (2026-10-08)

Native authority freeze independently accepted: candidate `89cacae924be7ae3e85c13779e99f9f463d2c6f8`, protected PR25 actual main `6a87751087de5b4063445d0fba9fe94534507a57` and safe main synchronization PASS. Exact candidate push37656041487/PR37656059375 and actual-main37657410444:5selected jobs SUCCESS,8classifier-false normally inactive, nofailedsteps. Fresh candidate Review and new same-role actual-main audit are independently bound to their exact SHA; canonical a6b1670/PDF546915/v1.1 unchanged. Task branch task/LOOP1-CLIENT-NATIVE-ARCH-001-close; receipt preserves781unknown files/status/index and recovery/s1-handoff-20261001 branch. Source approval choices unchanged; no product/contract/schema/ACK/security change, no GUI/Windows/S2 PASS. Earlier pending/blocked statements are preserved historical snapshots. Evidence: spec/progress/evidence/LOOP1-CLIENT-NATIVE-ARCH-001/acceptance-20261008/acceptance.md.

## Human-approved Web 外观前置候选（2026-10-09）

- web_revision_type: `human_approved_web_appearance_storage`
- web_semantic_change: `true`
- web_revision_task_id: `LOOP1-WEB-001`
- web_revision_adr: `spec/architecture/decisions/ADR-0011-web-appearance-storage.md`
- web_approval_source: `spec/progress/evidence/LOOP1-WEB-001/freeze-20261009/human-approval.txt`
- web_previous_sha256: `a6b1670aae1707fd325a00f75e19f243c9bf8f5cb24cd5089c5f160314e67b72`

APPROVED_PENDING_FREEZE：本次仅冻结已明确批准的浏览器原生 localStorage 三外观标量；§6.5 与对应 machine policy 为窄候选。保留 v1.1、所有已接受 ADR/字段谱系及原 PDF546915。新独立 Review、适用 exact-head hosted CI、protected integration/actual-main 验证与安全同步仍待完成；候选不提供产品实施权威，Web 唯一 backlog/S1 PASS/S2 OPEN。最新 Human endpoint 在 Web 完整接受同步后、S2 Gate 前停止，不执行 S2 Stage Gate。

## Human-approved S2 客户端补充规划（2026-10-10）

- supplement_revision_type: `human_approved_s2_client_supplement_planning`
- supplement_semantic_change: `true`
- supplement_revision_task_id: `LOOP1-CLIENT-SUPPLEMENT-PLAN-001`
- supplement_revision_adr: `spec/architecture/decisions/ADR-0012-client-supplement-planning.md`
- supplement_approval_source: `spec/progress/evidence/LOOP1-CLIENT-SUPPLEMENT-PLAN-001/human-request.txt`
- supplement_previous_sha256: `2ba864fc2805900117f62c3c88795c52364ecc7450da17975e26d35ebf2cc432`

APPROVED_PENDING_FREEZE。沿用v1.1，最新canonical hash只绑定本候选字节；旧ADR5～11及各字段/批准/接受/PDF546915谱系不改。ADR12追加WEB后的STATE→UI-REF→I18N和S2 obligations，取代旧直接WEB→Gate边；原产品接受不撤销。语言窄授权仅后续I18N正式phase实施，不使现三字段产品不合规。本规划fresh independent Review/exact-head hostedCI/protected integration/actual-main/safe sync前不生效。S1 PASS/S2 OPEN，三个产品backlog。

- supplement_approval_sha256: `21be409c7172ed6e946455386f40c52871578a88511cc2b21e1e605c0ce52e3a`


## S2 客户端补充规划接受发现（2026-10-10）

前述supplement候选/pending文字保留为历史。ADR-0012在candidate 8b52a56403a5a761a12d94e4fabf4f2cf82f63d0 / protectedPR31 actualmain 9f99cfda1cecfc85c0acf3ae8db979f622c97a02经fresh independent Review与exact candidate/PR/actualmain hostedCI（各14selected成功）及H:/IM-platform安全同步接受，canonical efbe04c7/v1.1/PDF与旧谱系不变。证据：spec/progress/evidence/LOOP1-CLIENT-SUPPLEMENT-PLAN-001/acceptance/acceptance.md。此行政闭合候选另待新Review/CI/actualmain/safe sync。三产品backlog，S2 OPEN；本轮stop，不实施产品/Gate。


## Human-approved S2 群聊规划候选（2026-10-15）

- group_revision_type: `human_approved_s2_group_planning`
- group_semantic_change: `true`
- group_revision_task_id: `LOOP1-GROUP-PLAN-001`
- group_revision_adr: `spec/architecture/decisions/ADR-0013-group-planning.md`
- group_approval_source: `spec/progress/evidence/LOOP1-GROUP-PLAN-001/human-request.txt`
- group_approval_sha256: `ab0699e01d34dbca86b5d879715bbeb4d9073705e40d5a6684cc794a852a0bdd`
- group_previous_sha256: `efbe04c7eb308904d1759b8e145a32363620ed8c14daef58f09c644bdc897bdc`

当前canonical hash仅绑定本轮候选字节；v1.1、PDF与旧supplement/其他ADR谱系不变。Human明确授权最小群聊规划，fresh常规Review、different fresh错误专项、exact-head hostedCI、protected integration、actual-main和安全主目录同步PENDING。产品GROUP backlog/S2 OPEN；本轮终点为规划接受及同步后STOP，不实施群聊。

## Human-approved Java technology candidate

- java_revision_adr: `spec/architecture/decisions/ADR-0014-java-technology.md`
- java_revision_task_id: `LOOP1-JAVA-ARCH-001`
- java_approval_source: `spec/progress/evidence/LOOP1-JAVA-ARCH-001/human-approval.txt`
- java_approval_sha256: `6e8a88246bd9543cf333248e829593b42c09f3adcf3030345f8bd9191b6a72b9`
- java_previous_sha256: `33b7b2a0a29b555b8c2842383890ae67fc382286b582b4681d2cd78b9f5829ca`

APPROVED_PENDING_FREEZE; previous acceptance/PDF unchanged. New dual Review/exact-head CI/integration/actual-main/safe sync pending. JAVA-AUTH backlog; S3 OPEN.

## S4 分类插件平台候选

- s4_revision_task_id: `LOOP1-S4-ARCH-001`
- s4_revision_adr: `spec/architecture/decisions/ADR-0015-s4-plugin-platform.md`
- s4_approval_source: `spec/progress/evidence/LOOP1-S4-ARCH-001/startup.md`
- s4_design_input_sha256: `65ca4fb2bbb826e283badb10e129ac4b2e01fffb05abd14ae4567a10c6945b87`
- s4_previous_sha256: `a52e871d4f48708c1fa7e06ea2e4ffae3922a93a9be6128cb79b3292b6b36bef`

本次为语义修订。v1.1 文档谱系、原 PDF 与既有决定的接受记录保留。分类契约的新版本号由 contracts/ 单独冻结。新候选待双审、精确 HEAD CI、集成、实际 main 验证和安全同步。

## S4 架构冻结接受

- s4_accepted_candidate: `461a4084cd715e9e44bfab65a9e05dfcc3610615`
- s4_accepted_main: `3c4a2b63bdb2d28744852f20443827b634784207`
- s4_acceptance_evidence: `spec/progress/evidence/LOOP1-S4-ARCH-001/acceptance/arch-audit.json`

以上待审记录保留为先前时点的历史。规范哈希为 `ae924126a5d155b4b8057a2b1b3ab82f4a4fbc59fa78c3c2f24c17481cf5456f`，历史 PDF 及 Plugin API v1 保持。任务恢复见 spec/progress/current.md。

## REG 四项人工裁决的冻结候选

- reg_revision_task_id: `LOOP1-PLUGIN-REG-001`
- reg_revision_adr: `spec/architecture/decisions/ADR-0016-registry-contract-boundaries.md`
- reg_approval_source: `spec/progress/evidence/LOOP1-PLUGIN-REG-001/human-decisions.md`
- reg_approval_sha256: `ad292cb4fce495ecaf6a8b2158c02c7fa74647b07fac033ee0dbfb73e467a4c5`
- reg_previous_sha256: `ae924126a5d155b4b8057a2b1b3ab82f4a4fbc59fa78c3c2f24c17481cf5456f`

本次语义修订将四项批准的决定落实到 §8.1。本文首部 sha256 对应本次候选；S4 架构启动的已接受版本与其哈希保留作谱系。本候选双审、精确 HEAD 托管 CI、受保护集成、实际主线验证和安全同步待完成。

## S4 业务插件 Wasmtime 执行进程与资源配额

- wasm_revision_task_id: `LOOP1-PLUGIN-WASM-001`
- wasm_revision_adr: `spec/architecture/decisions/ADR-0017-wasmtime-worker.md`
- wasm_approval_source: `spec/progress/evidence/LOOP1-PLUGIN-WASM-001/freeze-approval.md`
- wasm_approval_sha256: `ac5e821d216d63a75478f11efd822abe708a3cc7c9b1ffea748836eb0152c655`
- wasm_previous_sha256: `9ce1773a03707d370e1cc168e29c59bbe77e48f90050fb5e43ed9c72eab749fe`

本次在正文 §3.1、§8.3 和 §10 落实已批准的运行责任、单机限额及源码归属。文件首部 sha256 绑定本次语义修订。独立双审、精确提交 hosted CI、受保护集成、实际 main 验证和安全同步待完成。

## S4 业务 Wasm 来宾 ABI 与发起成员身份

- guest_abi_revision_task_id: `LOOP1-PLUGIN-WASM-001`
- guest_abi_revision_adr: `spec/architecture/decisions/ADR-0018-business-wasm-guest-abi.md`
- guest_abi_approval_source: `spec/progress/evidence/LOOP1-PLUGIN-WASM-001/abi-approval.md`
- guest_abi_approval_sha256: `41012ae51016607687bb8adf258c1a5fdb1c257e6e213f542d1269cc12bb0b35`
- guest_abi_previous_sha256: `8fb94c898d661f1b409d29c3b999a5b56393838c10532646ce87a81de02d2242`

正文 `8.3 落实本次批准的语义修订。独立双审、适用托管 CI、受保护集成、实际 main 与安全同步决定生效状态。

## 群会话呈现的宿主边界与 Registry 2.1

- surface_revision_task_id: `LOOP1-PLUGIN-UI-001`
- surface_revision_adr: `spec/architecture/decisions/ADR-0019-conversation-surface.md`
- surface_approval_source: `spec/progress/evidence/LOOP1-PLUGIN-UI-001/freeze/human-approval.md`
- surface_approval_sha256: `88a8e77eebc16c694c4cef0bceb62cd2fdbdc105e3dc55591f380b84223bfdee`
- surface_previous_sha256: `ae49a3a2724abe992da642ce3d705904400df320bdcc5ebd933fa6f589b14d31`

本次修订位于 §6.1、§8.1 和 §8.2。首部哈希绑定现行规范；实际验收状态从任务进度与独立收据恢复。

## Windows 独立绑定、Web 受限资源及历史读取

- delivery_revision_task_id: `LOOP1-PLUGIN-UI-001`
- delivery_revision_adr: `spec/architecture/decisions/ADR-0020-surface-delivery-and-history.md`
- delivery_approval_source: `spec/progress/evidence/LOOP1-PLUGIN-UI-001/host-freeze/human-approval.md`
- delivery_approval_sha256: `e2822e608989c21c84e964654c3a3fee583e00e3f6ffd16f4642aec6e5852838`
- delivery_previous_sha256: `a1a8dd0000d1d1beb14e07930d7596ca26c96f256949b84c33fb68ca8ac121eb`

正文 §6.1、§8.2、§9.4 和 §11.5 记录本次语义修订。接受状态按任务的确切候选、独立审查和主线收据核验。

## 群插件生命周期修订

- life_revision_task_id: `LOOP1-PLUGIN-LIFE-001`
- life_revision_adr: `spec/architecture/decisions/ADR-0021-group-plugin-lifecycle.md`
- life_approval_source: `spec/progress/evidence/LOOP1-PLUGIN-LIFE-001/freeze/human-approval.md`
- life_approval_sha256: `1b91e6e5abbe6b9d75e81493df54ca2732990c099b7e8da37aa5b06ec145db90`
- life_previous_sha256: `d269e5b2bf33ca3dd4869284080e50732fa3c45c6d4f04c7bd2b13adf0b5aef3`

正文 §9.1–9.3 与 ADR-0021 共同记录本次语义修订。原提案保留决定前的措辞，批准范围以批准原文为准。

## FIX 业务消息与受限投票

- fix_revision_task_id: `LOOP1-PLUGIN-FIX-001`
- fix_revision_adr: `spec/architecture/decisions/ADR-0022-plugin-messages-and-polls.md`
- fix_approval_source: `spec/progress/evidence/LOOP1-PLUGIN-FIX-001/freeze/human-approval.md`
- fix_approval_sha256: `f996574773b8dd44cf6298a9d364ab79f93deea8d889ebd3dc0116482bdd6109`
- fix_previous_sha256: `418c8ceda7164b8fc6d9ea223f5f5c86a92bfd4b2576ba3faf2a20d358e4d5ff`

正文 §8.1、§8.2、§8.3 和 §9.4 记录三项批准。保留原有签名、会话和历史读取边界。生效状态按任务卡和独立验收证据核对。
