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

- spec/architecture/frozen-architecture.md
- spec/architecture/decisions/ADR-0016-registry-contract-boundaries.md
- spec/architecture/baseline.md
- spec/architecture/README.md

2026-11-30，Human 对 REG 三项提案及发布者与插件身份的绑定作出明确选择。依据 canonical §§2.1–2.3，本切片追加以上四个路径，仅用于落实批准的兼容窗口、签发主体与 pluginId 绑定、签名与撤销、资格及拒绝边界；正文仅改 §8.1，记录 ADR 与基线发现。问答原文存于本任务证据范围。现有完整性验证器计算当前规范哈希并保护原 PDF 及旧修订谱系，沿用已有验证入口。

契约与产品仍限于准备。收到具体契约范围、兼容及安全决定后，在相应实现之前明确列出获准的新 Schema、policy、fixture、增量 migration 及其验证文件；产品阶段再按 Core/部署职责逐文件列出写入范围并走独立验收。公开契约仍唯一位于 contracts/。

# Technology Authorization

A01 单机受控文件卷、Core 与现有 PostgreSQL。Human 选定 Ed25519 分离签名、RFC 8785 及平台发布者公钥名单，并要求按 pluginId 绑定账号与公钥；ADR-0016 冻结候选验收同步后才能用于新契约。现有验证器接收的布尔值不能证明真实文件通过验证。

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

本轮恢复与范围：PR114 已完成双审、CI、受保护集成和安全同步，最后已知良好主线为 `10c5cf56f0b09d590ccb7bf22982294a5004aaf8`。准备提交 `cfb54b70f6cfda5554f4f018d85b79319b4cace6` 提出了三个问题。Human 随后[逐项批准并补充了发布者、密钥和 pluginId 的绑定](../../progress/evidence/LOOP1-PLUGIN-REG-001/human-decisions.md)。当前切片在 ADR-0016、canonical §8.1 和 manifest 落实上述决定；此前的 BLOCKED_BY_ARCHITECTURE 已转为冻结候选待验收。原准备[提案及迁移场景](../../progress/evidence/LOOP1-PLUGIN-REG-001/contract-decisions.md)保留供后续契约评审。

/root/writer 在 `H:/.codex/worktrees/reg/IM-platform` 的 `task/LOOP1-PLUGIN-REG-001` 分支负责冻结候选。现有 v1 与数据库迁移 0001/0002 保留。候选本身的两项独立审查、托管 CI、受保护合入与同步当前均待执行。Recorder 写作运行 `R-REG-WRITER-01a22c11`、`R-REG-WRITER-FREEZE-01a22c11`、`R-REG-WRITER-BIND-01a22c11` 与产品验收分开记录。

# Verification

启动及后续变更使用 `tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`、`python -Xutf8 -B ci/check_architecture.py --scope all --json` 和 `python -Xutf8 -B contracts/plugin-api/verify.py`。区分离线契约检查与依赖真实产品实现的登记/读取验证。

# Evidence

启动切片的基线证据为 `spec/progress/evidence/LOOP1-S4-ARCH-001/acceptance/arch-audit.json` 与本任务 Handoff 盘点。后续 REG 证据按允许路径独立归档。

# Next Action

对最终冻结候选依次执行常规独立 Review、不同 fresh 错误处理专项 Review、适用的精确 HEAD CI、受保护集成、实际 main 验证与安全同步。冻结通过后继续 active REG，按实际契约与迁移需求批准具体文件并完成独立契约验收，再实现产品。
