---
task_id: LOOP1-PLUGIN-REG-001
title: Registry 分类登记与不可变制品
status: active
owner: /root
stage: S4
gate: S4
---

# Goal

向获准空间提供可验证、不可变的确定版本；同一登记重试得到同一结果。首个切片为可独立验收的 Registry 契约，随后才实施 Core 登记与制品卷读取。

# Inputs

S3 PASS、LOOP1-S4-ARCH-001 独立接受并同步；canonical §§2.1–2.3、3、8–11、20，ADR-0015，spec/{domain,invariants}/sync-plugin.md、spec/acceptance/s0-sync-plugin.md；现行 contracts/plugin-api/{v1.schema.json,policy-v1.json}、contracts/fixtures/sync-plugin/golden.json、contracts/database/migrations/0001_initial.up.sql。激活前核验 canonical SHA、技术决定与 AGENTS.md 指定治理文件。

# Dependencies

LOOP1-S3-GATE-001 done；LOOP1-S4-ARCH-001 done，已同步到实际 main `3c4a2b63bdb2d28744852f20443827b634784207`。

# Allowed Paths

- spec/tasks/backlog/LOOP1-PLUGIN-REG-001.md
- spec/tasks/ready/LOOP1-PLUGIN-REG-001.md
- spec/tasks/active/LOOP1-PLUGIN-REG-001.md
- spec/tasks/review/LOOP1-PLUGIN-REG-001.md
- spec/tasks/done/LOOP1-PLUGIN-REG-001.md
- spec/progress/current.md
- spec/progress/evidence/LOOP1-PLUGIN-REG-001/**

当前仅限契约准备与任务记录。收到具体契约范围、兼容及安全决定后，在相应实现之前明确列出获准的新 Schema、policy、fixture、增量 migration 及其验证文件；产品阶段再按 Core/部署职责逐文件列出写入范围并走独立验收。公开契约仍唯一位于 contracts/。

# Technology Authorization

A01 单机受控文件卷、Core 与现有 PostgreSQL。签名算法、信任根及发行/撤销策略须经架构与契约评审冻结。现有验证器接收的布尔值不能证明真实文件通过验证。

# Acceptance

旧 v1 仍严格要求 backend/renderer 配对，既有版本哈希保持。登记合法三类包并检验签名、入口、清单和内容；拒绝非法后端、隐藏组件、同版本异包和伪造检查结果；同请求重试、入卷成功但登记失败、被引用内容缺失或损坏、仅能访问获准制品均有可重复结果。以新旧数据演练增量迁移、双版本读取和撤回新写；不得靠删除数据恢复。真实双 profile 以及适用精确 HEAD CI 验证产品切片。`python -Xutf8 -B contracts/plugin-api/verify.py` 只检验原契约向量。

# Forbidden

不得发布未冻结的 wire 格式、改写原 v1/0001、加入 WASM 引擎、UI 宿主、生命周期实现或自动清理。架构先决条件通过后，先提请登记契约与迁移评审（新版标识和字段、签名规范与信任、版本资格/兼容窗口）；哪些决定待批记录在 ADR-0015。当前 active 切片限于契约准备。

# Handoff

依赖已满足：ADR-0015 冻结于 `3c4a2b63bdb2d28744852f20443827b634784207`（PR113），见 [独立审计](../../progress/evidence/LOOP1-S4-ARCH-001/acceptance/arch-audit.json)。Coordinator /root 负责准备工作。此处记录截至启动时的第一轮盘点，便于在选型前复核。

| 现有权威 | 已核实行为 | 新分类契约需证明 |
| --- | --- | --- |
| contracts/plugin-api/v1.schema.json 的 Manifest 和 Artifact | apiVersion 固定 1.0；两者均拒绝未知字段，Manifest 必须有 backendEntry/rendererEntry，Artifact 必须有 backendHash/rendererHash/packageHash/signature。 | 原格式照旧校验；新格式的两类纯 UI 缺后端合法，有后端字段、文件或能力即拒绝。业务类缺任一配对组件拒绝。 |
| contracts/database/migrations/0001_initial.up.sql | plugin_artifacts 以 (plugin_id, version) 唯一，backend_hash/renderer_hash 均非空。更新触发器保护哈希与 Manifest，删除触发器保护已登记版本。 | 增量演练从既有配对数据双读、按类型约束哈希、同版本内容替换拒绝；停新写后持久化引用仍能恢复。 |
| contracts/plugin-api/policy-v1.json、verify.py 及 contracts/fixtures/sync-plugin/ | 79 个离线规范用例与 16 项变异控制。校验器使用测试中的预检/签名结果；当前两个 profile 的规范向量用于比对预期。 | 平台从真实字节校验签名、内容清单及入口；验证正常包获取、同输入重试、受控卷与元数据单边失败、失效授权、损坏制品以及历史引用保护。 |

下一步对登记契约作出三组明确决定：新版本的标识、兼容读写与窗口；签名覆盖的规范字节、信任根与撤销；版本用途资格、当前空间授权和拒绝结果。先评审决定及影响，再收窄列出需授权的具体契约/迁移路径。尚无新版 wire、数据库迁移或运行时代码。基础验证为 `python -Xutf8 -B contracts/plugin-api/verify.py`；实现验收另行采集双 profile 的运行证据。

REG 契约准备已形成[三项待裁决提案与迁移验收场景](../../progress/evidence/LOOP1-PLUGIN-REG-001/contract-decisions.md)。PR114 的启动状态已独立接受并安全同步，最后已知良好 main 为 `10c5cf56f0b09d590ccb7bf22982294a5004aaf8`。本轮写入仅有任务记录、current、提案和前序收据，无新增契约或迁移。

`BLOCKED_BY_ARCHITECTURE` 限于 REG 新契约、迁移与运行时。最小裁决是是否接受提案中的 2.0 与 v1 支持窗口、签发信任及撤销策略、按用途与空间重新授权及拒绝边界。/root/writer 在 `H:/.codex/worktrees/reg/IM-platform` 的 `task/LOOP1-PLUGIN-REG-001` 分支负责本交接。基线恢复、架构和 v1 金样均通过，命令与范围见提案。当前候选自身的独立双审、托管 CI、受保护合入及同步均待执行。Recorder `R-REG-WRITER-01a22c11` 独立记录写作过程。

# Verification

启动及后续变更使用 `tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`、`python -Xutf8 -B ci/check_architecture.py --scope all --json` 和 `python -Xutf8 -B contracts/plugin-api/verify.py`。区分离线契约检查与依赖真实产品实现的登记/读取验证。

# Evidence

启动切片的基线证据为 `spec/progress/evidence/LOOP1-S4-ARCH-001/acceptance/arch-audit.json` 与本任务 Handoff 盘点。后续 REG 证据按允许路径独立归档。

# Next Action

先对本次契约准备记录执行常规和专项独立 Review，再完成适用的精确 HEAD CI、受保护集成、实际 main 核验与安全同步。待 Human/Architect 裁决并冻结签名、兼容与资格边界后，再逐文件授权 contracts 切片。
