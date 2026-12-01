---
task_id: LOOP1-PLUGIN-REG-001
title: Registry 分类登记与不可变制品
status: done
owner: /root
stage: S4
gate: S4
---

# Goal

向获准空间提供可验证、不可变的确定版本；同一登记重试得到同一结果。首个切片为可独立验收的 Registry 契约，随后才实施 Core 登记与制品卷读取。

# Inputs

S3 PASS、LOOP1-S4-ARCH-001 独立接受并同步；canonical §§2.1–2.3、3、8–11、20，ADR-0015、已接受的 ADR-0016，spec/{domain,invariants}/sync-plugin.md、spec/acceptance/s0-sync-plugin.md；现行 contracts/plugin-api/{v1.schema.json,policy-v1.json}、contracts/fixtures/sync-plugin/golden.json、contracts/database/migrations/0001_initial.up.sql。激活前核验 canonical SHA、技术决定与 AGENTS.md 指定治理文件。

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

- spec/progress/checkpoints/2026-11-30-registry-freeze.md
- contracts/http/registry.openapi.json
- contracts/plugin-api/registry-v2.schema.json
- contracts/plugin-api/registry-policy-v2.json
- contracts/fixtures/registry/golden.json
- contracts/plugin-api/verify-registry.mjs
- contracts/errors/http-errors.schema.json
- contracts/http/verify-auth-user-friend.ps1
- contracts/database/migrations/0003_plugin_registry.up.sql
- contracts/database/migrations/0003_plugin_registry.down.sql
- contracts/database/migrate.py
- contracts/database/README.md
- tests/database/test_migrations.py
- tests/infrastructure/smoke.ps1
- tests/e2e/go_tls_messaging.py
- tests/contract/group/test_verification_failures.py
- .github/workflows/ci.yml
- backend/go/core/http.go
- backend/go/core/registry.go
- backend/go/core/registry_package.go
- backend/go/core/registry_volume.go
- backend/go/core/registry_test.go
- backend/java/core/auth/CoreAuth.java
- backend/java/core/registry/Registry.java
- backend/java/core/registry/RegistryPackage.java
- backend/java/core/registry/RegistryVolume.java
- backend/java/gateway/auth/Gateway.java
- backend/java/shared/transport/EncodedSlashSegment.java
- backend/java/Dockerfile
- deploy/compose.yaml
- deploy/README.md
- deploy/verify_registry_volume.py
- deploy/migrate.Dockerfile
- tests/e2e/registry_tls.py
- tests/e2e/parity.py
- tests/e2e/registry_sign.mjs
- ci/classify.py
- tests/ci/test_classify.py

独立验收并同步的 ADR-0016 已生效。Human 明确授权 Registry 2.0 两个 HTTPS 操作、三类包 Schema/签名与错误、金样、0003 和验证。测试/CI 文件仅更新当前迁移精确列表及执行契约验证。产品另行列出路径并在本切片验收后开始。

PR116 主线 21b9e363b005f48d5a8c61abca8dd144fb1715f8 已验收并同步。以上新增路径仅供现行 Registry 产品切片实现 Go/Java Core 校验、登记与获取，Java Gateway 路由，受控卷部署、恢复核验以及双端 TLS 同行为验收和 CI 选路。禁止改写已接受的 Registry 契约和迁移。

产品 allowed_paths 按 spec/architecture/README.md 解析的 canonical §§3、10、11 和 SRC-01 至 SRC-07 收窄。Core 独占 Registry 业务 SQL、内容校验与文件卷写入；Gateway 只转发上述公开操作。双端 Profile 独立装配，检查实际源码归属、imports 和正常入口行为。

产品常规审查修复允许在上述 shared/transport 文件配置既有 Java HTTP 连接器并检查末段编码边界（SRC-03）。Gateway/Core 分别提供其允许的精确 GET 路径；使用者的授权及数据访问仍由 Core 判定。

# Technology Authorization

A01 单机受控文件卷、Core 与现有 PostgreSQL。Human 选定 Ed25519 分离签名、RFC 8785 及平台发布者公钥名单，并要求按 pluginId 绑定账号与公钥；ADR-0016 已在 PR115 actual main 验收同步。现有验证器接收的布尔值不能证明真实文件通过验证。

# Acceptance

旧 v1 仍严格要求 backend/renderer 配对，既有版本哈希保持。登记合法三类包并检验签名、入口、清单和内容；拒绝非法后端、隐藏组件、同版本异包和伪造检查结果；同请求重试、入卷成功但登记失败、被引用内容缺失或损坏、仅能访问获准制品均有可重复结果。以新旧数据演练增量迁移、双版本读取和撤回新写；不得靠删除数据恢复。真实双 profile 以及适用精确 HEAD CI 验证产品切片。`python -Xutf8 -B contracts/plugin-api/verify.py` 只检验原契约向量。

# Forbidden

不得发布未冻结的 wire 格式、改写原 v1/0001、加入 WASM 引擎、UI 宿主、生命周期实现或自动清理。当前 active 产品切片限于上列双端 Registry 范围。

# Handoff

以下各轮交接与修复叙述保留当时的状态。最终的任务验收、主目录同步与收尾动作见文末。

依赖已满足：ADR-0015 冻结于 `3c4a2b63bdb2d28744852f20443827b634784207`（PR113），见 [独立审计](../../progress/evidence/LOOP1-S4-ARCH-001/acceptance/arch-audit.json)。Coordinator /root 负责准备工作。此处记录截至启动时的第一轮盘点，便于在选型前复核。

| 现有权威 | 已核实行为 | 新分类契约需证明 |
| --- | --- | --- |
| contracts/plugin-api/v1.schema.json 的 Manifest 和 Artifact | apiVersion 固定 1.0；两者均拒绝未知字段，Manifest 必须有 backendEntry/rendererEntry，Artifact 必须有 backendHash/rendererHash/packageHash/signature。 | 原格式照旧校验；新格式的两类纯 UI 缺后端合法，有后端字段、文件或能力即拒绝。业务类缺任一配对组件拒绝。 |
| contracts/database/migrations/0001_initial.up.sql | plugin_artifacts 以 (plugin_id, version) 唯一，backend_hash/renderer_hash 均非空。更新触发器保护哈希与 Manifest，删除触发器保护已登记版本。 | 增量演练从既有配对数据双读、按类型约束哈希、同版本内容替换拒绝；停新写后持久化引用仍能恢复。 |
| contracts/plugin-api/policy-v1.json、verify.py 及 contracts/fixtures/sync-plugin/ | 79 个离线规范用例与 16 项变异控制。校验器使用测试中的预检/签名结果；当前两个 profile 的规范向量用于比对预期。 | 平台从真实字节校验签名、内容清单及入口；验证正常包获取、同输入重试、受控卷与元数据单边失败、失效授权、损坏制品以及历史引用保护。 |


PR115 冻结候选 8fb40b1ae4a081dad368d8c73cb5843659c75bf2 经独立常规与不同 fresh 错误专项通过。push 46408277613、PR 46408368217、实际 main 46410097629 各自适用作业成功，受保护合入并安全同步至 H:/IM-platform 的 1641505871f86b366c8da08621d1a6c07c1cb429。原分支、索引及 782 条既有本地路径保全。[PR115 独立审计与关联收据](../../progress/evidence/LOOP1-PLUGIN-REG-001/pr115/freeze-audit.json)

Human 随后明确批准两个公开操作、三类包与签名、错误、fixture、0003 和验收后双端产品。[批准原文](../../progress/evidence/LOOP1-PLUGIN-REG-001/registry-contract-authorization.md) 本轮 /root/registry_contract 在原分配工作树与任务分支编制契约和迁移，注册、部分失败与取用行为的离线向量已验证。S4 OPEN，REG active。初稿常规审查已拒绝 `c79a82db26314f212d2e27f9b7f6456f8934d1c3`，该 SHA 未送专项或 hosted CI。/root/contract_fix 已修正两个阻断项，见[原审查](../../progress/evidence/LOOP1-PLUGIN-REG-001/contract-regular-c79a82db.md)与[本地修复验证](../../progress/evidence/LOOP1-PLUGIN-REG-001/registry-contract-fix1.md)。随后候选 `c6825d49a27968b7e793ea218e6e92f2b9ac0912` 的[常规独立审查](../../progress/evidence/LOOP1-PLUGIN-REG-001/contract-regular-c6825d49.md) PASS、[错误专项](../../progress/evidence/LOOP1-PLUGIN-REG-001/contract-special-c6825d49.md) FAIL，未推送。/root/contract_fix2 已修复三种用途缺失 grant 时的错误处理并核实会话与资格缺失及查询异常。见[第二轮本地回归](../../progress/evidence/LOOP1-PLUGIN-REG-001/registry-contract-fix2.md)。修复后最终 SHA 的两项独立审查与 hosted 接受均待执行。

# Verification

启动及后续变更使用 `tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`、`python -Xutf8 -B ci/check_architecture.py --scope all --json` 和 `python -Xutf8 -B contracts/plugin-api/verify.py`。本切片还须执行 node contracts/plugin-api/verify-registry.mjs 与启用真实 PostgreSQL 的 tests/database 套件；既有群聊与 HTTP 兼容检查仍须通过。

# Evidence

架构冻结、契约及迁移、产品验收依次归档于本任务的 [PR115](../../progress/evidence/LOOP1-PLUGIN-REG-001/pr115/freeze-audit.json)、[PR116](../../progress/evidence/LOOP1-PLUGIN-REG-001/pr116/contract-audit.json) 与 [PR117](../../progress/evidence/LOOP1-PLUGIN-REG-001/pr117/product-pr117-0057cd808bc7-main-audit.json)。各审计记录列明提交、托管运行和同步结果。

# 产品审查与修复历史

PR116 的契约候选已独立接受并同步至实际 main `21b9e363b005f48d5a8c61abca8dd144fb1715f8`，见[独立审计](../../progress/evidence/LOOP1-PLUGIN-REG-001/pr116/contract-audit.json)。/root/registry_product 的产品提交为 `349a5a8dfc4a6416ea09def1f14570503167bd31`。最终 Go 和 Java TLS 命令均退出 0，五个版本经跨 profile 实际恢复，并通过两个故障引用的核验。见[命令、范围与失败记录](../../progress/evidence/LOOP1-PLUGIN-REG-001/product-local.md)。产品与本次交接文件均由该写者拥有。本任务已转 review，等待 /root 委派 fresh 常规独立 Review，再委派不同 fresh 错误处理专项审查。两项均应绑定本次交接后精确 HEAD 与 PR116 基线的完整范围。尚未提交 hosted CI 或同步产品，最后已知良好提交仍为上述 PR116 actual main。

首轮交接候选 `053adc0fe85656bd2c83472a49380d25b8d2dfc4` 的[常规独立审查](../../progress/evidence/LOOP1-PLUGIN-REG-001/product-regular-053adc0f.md) FAIL，未送专项或 hosted CI。/root/product_fix 在当前任务分支提交 `45d2fe88389208c0b4e3680caf18036ae770712d`，修复读取带编码斜线的合法原 v1 版本，以及 GET 校验拒绝时的关联 ID。见[复核命令与两端实际结果](../../progress/evidence/LOOP1-PLUGIN-REG-001/product-fix1.md)。本次修复及交接归该写者。下一步由 /root 在更新后的干净 HEAD 对 PR116 至 HEAD 的完整差异重新安排常规与不同错误专项审查；两项均待执行。S4 OPEN，实际 main 及最后已知良好提交仍为上述 PR116。

第二轮常规独立审查拒绝了候选 `fc3f3f517064123710d624b83a4183ce89d966d9`，见[独立审查报告](../../progress/evidence/LOOP1-PLUGIN-REG-001/product-regular-fc3f3f51.md)。该候选未送错误专项或托管 CI。/root/product_fix2 在已分配任务分支提交 `5ca59e09bbc9a432a3dc7b8e2b8248a517f26d62`，支持 v1 末段编码反斜线，恢复核验按 psql 记录边界保留 Unicode 原标签。Go 与 Java 的真实 TLS、跨 profile 恢复、13 项 PostgreSQL 迁移及本地契约/架构检查均通过。十二条逐版本健康和注入故障后原始报告及完整命令见[第二轮修复证据](../../progress/evidence/LOOP1-PLUGIN-REG-001/product-fix2.md)。本次修复、测试和交接归 /root/product_fix2。协调者应对交接后的精确 HEAD 相对 PR116 的全部改动安排 fresh 常规审查、不同 fresh 错误专项，两项均待执行。其后执行适用托管 CI、受保护合入、实际 main 验收和同步。S4 OPEN，最后已知良好 main 为 `21b9e363b005f48d5a8c61abca8dd144fb1715f8`。

第三轮产品候选 `a668ee480de8b6dd2dcd85b7bc3d23d7c16de13a` 的[独立常规审查](../../progress/evidence/LOOP1-PLUGIN-REG-001/product-regular-a668ee48.md)通过，[独立错误专项](../../progress/evidence/LOOP1-PLUGIN-REG-001/product-special-a668ee48.md)拒绝，未送 CI。/root/product_fix3 提交 `e09ad58e841cb85a9abe0b9da8ab9cf4f478f3f9`，修复恢复核验及双端已授权读取对非文件引用的判断。Go、Java 实际 TLS、三轮十二引用跨端恢复、真实权限错误和 PostgreSQL 16 迁移验证通过。精确命令、审查报告哈希、目录故障逐行输出与归属见[第三轮修复证据](../../progress/evidence/LOOP1-PLUGIN-REG-001/product-fix3.md)。本轮修复、测试和交接归该写者。下一步由 /root 安排交接后精确 HEAD 的 fresh 常规审查，再由不同 fresh 错误专项复核。两项均待执行，随后执行托管 CI、受保护集成、实际 main 验收与同步。任务仍在 review，S4 OPEN，最后已知良好 main 为 PR116 `21b9e363b005f48d5a8c61abca8dd144fb1715f8`。

# Completion Metadata

acceptance_result: PASS
accepted_candidate_sha: 0057cd808bc7bf8b05b3ea44bc66ae8212d8f525
integrated_main_sha: ca69708695f38c31a6333b355a1394559306e747
main_sync_result: PASS
independent_review_evidence: spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr117/product-pr117-0057cd808bc7-main-audit.json
hosted_acceptance_evidence: spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr117/registry-main-46613349778-attempt2.json
main_sync_evidence: spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr117/sync-ca69708695f38c31a6333b355a1394559306e747.json

# 已接受并同步的交接

产品候选 `0057cd808bc7bf8b05b3ea44bc66ae8212d8f525`（`task/LOOP1-PLUGIN-REG-001`）通过[常规独立审查](../../progress/evidence/LOOP1-PLUGIN-REG-001/pr117/product-regular-r4.md)和[错误处理专项审查](../../progress/evidence/LOOP1-PLUGIN-REG-001/pr117/product-special-r4.md)。PR117 受保护合入实际 main `ca69708695f38c31a6333b355a1394559306e747`，H:/IM-platform 已安全同步。push 46448111687（14 项成功、0 项按选路跳过）、pr 46448182766（14 项成功、0 项按选路跳过）、main 46613349778（14 项成功、0 项按选路跳过）。实际 main 首次运行的 Android 作业因下载依赖收到 HTTP 429 而失败。同一提交第 2 次运行通过；原始[失败记录](../../progress/evidence/LOOP1-PLUGIN-REG-001/pr117/failed-main-46613349778-job-142524436602.json)已归档。Go 与 Java 均通过真实 TLS 登记及读取验证。Java 恢复 Go 快照后，逐项核对十二条引用在健康、目录损坏、缺失及哈希损坏三轮场景中的结果。真实 PostgreSQL 迁移套件 10 项实库、3 项静态检查均通过。同步核对保全了原分支、索引与 782 条本地路径。独立核对结果与逐份收据的 SHA-256 见[产品验收审计](../../progress/evidence/LOOP1-PLUGIN-REG-001/pr117/product-pr117-0057cd808bc7-main-audit.json)。

# Next Action

REG 已完成，S1–S3 PASS，S4 OPEN。/root/closure_writer 负责本次任务状态和证据归档。/root 对本次收尾提交另行安排 fresh 常规独立审查与不同 fresh 错误专项，再执行适用的精确 SHA 托管 CI、受保护集成、实际 main 验收及安全同步。完成收尾后在本任务终点停止。
