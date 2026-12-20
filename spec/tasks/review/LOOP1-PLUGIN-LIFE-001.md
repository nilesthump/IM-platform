---
task_id: LOOP1-PLUGIN-LIFE-001
title: 群插件安装、启停、卸载、升级与回滚
status: review
owner: /root
stage: S4
gate: S4
---

# Goal

让已有群的有效群主对获准的确定版本执行安装、启停、卸载、同类型升级和失败回滚，基础 IM 保持可用。PR135 已冻结 ADR-0021、接口和迁移。两个后端及现有宿主已接入，等待独立审查。

# Inputs

- 先读 `spec/architecture/README.md` 和 `spec/architecture/baseline.md` 并核验规范及历史 PDF。适用 §2.1–2.3、§3、§4.3、§6.1、§8、§9、§10 SRC-01 至 SRC-07、§11–14 和 §20，以及 ADR-0013 至 ADR-0020。按 [ADR-0015](../../architecture/decisions/ADR-0015-s4-plugin-platform.md) 第三项核实待决边界。
- `spec/domain/sync-plugin.md`、`spec/invariants/sync-plugin.md`、`spec/acceptance/s0-sync-plugin.md`。旧版持续服务和新分类的暂停排空按 §9.2 分别验证。设计输入及摘要见 [S4 启动记录](../../progress/evidence/LOOP1-S4-ARCH-001/startup.md)。
- `spec/governance/minimality.md`、`spec/governance/execution-boundaries.md`、`spec/governance/independent-review.md`、`spec/governance/technology-selection.md`、`spec/governance/error-handling.md`。
- `contracts/database/README.md`、迁移 0001–0006 及各自回退脚本。读取 `contracts/plugin-api/` 的 v1 Schema 和策略、Registry 2.0 与 2.1 的 Schema 和策略、两种实例授权、Wasm 来宾 ABI v1，及 `contracts/fixtures/` 中 sync-plugin、registry、wasm-guest-v1、group 的对应样例。
- `contracts/http/` 下 registry、group、presentation、render、plugin-history 和 sync 的 OpenAPI，以及 `contracts/errors/http-errors.schema.json`、`contracts/websocket/sync-v1.schema.json`。

# Freeze Scope

**2026-12-20 冻结范围。** Human 已明确批准 [原提案](../../progress/evidence/LOOP1-PLUGIN-LIFE-001/proposal.md) 的两项决定。PR135 按 §2.1 冻结 §9、ADR-0021、群生命周期命令、查询、错误及增量迁移，验证准入、幂等、审计、订阅与恢复。产品须保持冻结边界。

- [批准原文](../../progress/evidence/LOOP1-PLUGIN-LIFE-001/freeze/human-approval.md)、[ADR-0021](../../architecture/decisions/ADR-0021-group-plugin-lifecycle.md)、`contracts/http/lifecycle.openapi.json`、`contracts/fixtures/group/lifecycle.json` 和迁移 0007 已在 PR135 获独立接受。

# Technology Authorization

沿用 PostgreSQL 16 和仓库现有 Python 3、Node、PowerShell 验证工具。沿用既有 Go、Java、Rust Wasmtime 与本机受限 worker，测试沿用 Node、WABT、Compose 和 PostgreSQL 16。无新产品依赖。后端职责遵守 §3、§10、§11、ADR-0014、ADR-0017、ADR-0018。

# Dependencies

- [LOOP1-PLUGIN-WASM-001](../done/LOOP1-PLUGIN-WASM-001.md) 已完成，PR122 产品及 PR123 收尾已同步。
- [LOOP1-PLUGIN-UI-001](../done/LOOP1-PLUGIN-UI-001.md) 已完成，PR133 产品及 PR134 收尾已同步。

# Allowed Paths

- spec/tasks/active/LOOP1-PLUGIN-LIFE-001.md
- spec/tasks/review/LOOP1-PLUGIN-LIFE-001.md
- spec/progress/current.md
- spec/progress/evidence/LOOP1-PLUGIN-LIFE-001/product/**
- spec/progress/checkpoints/2026-12-20-life-freeze.md
- backend/plugin-host/worker/src/main.rs
- backend/plugin-host/worker/src/engine.rs
- backend/go/plugin-host/worker.go
- backend/go/plugin-host/worker_test.go
- backend/java/plugin-host/WasmWorker.java
- backend/go/gateway/http.go
- backend/go/core/http.go
- backend/go/core/registry.go
- backend/go/core/presentation.go
- backend/go/core/wasm_dispatch.go
- backend/go/core/wasm_bridge.go
- backend/go/core/wasm_result.go
- backend/go/core/wasm_test.go
- backend/go/core/lifecycle_http.go
- backend/go/core/lifecycle.go
- backend/go/core/lifecycle_recovery.go
- backend/go/core/lifecycle_test.go
- backend/java/gateway/auth/Gateway.java
- backend/java/core/auth/CoreAuth.java
- backend/java/core/registry/Registry.java
- backend/java/core/im/Presentation.java
- backend/java/core/im/WasmDispatch.java
- backend/java/core/im/WasmBridge.java
- backend/java/core/im/WasmResult.java
- backend/java/core/im/Lifecycle.java
- backend/java/core/im/LifecycleRecovery.java
- backend/java/core/im/LifecycleHttp.java
- tests/e2e/lifecycle_tls.py
- tests/e2e/go_tls_messaging.py
- tests/e2e/registry_sign.mjs
- tests/e2e/README.md
- ci/classify.py
- tests/ci/test_classify.py

本轮从 PR135 实际主线开始。上列 allowed_paths 只限定本轮写入范围，不豁免 §3、§10 SRC-01 至 SRC-07 或 §11 的职责与依赖方向。Gateway 仅转发，Core 持有会话、资格、受理、修订、审计、订阅、执行与恢复的权威状态。Plugin Host 和 worker 仅执行受限预检及既有调用。仅在已有角色中接线，禁止跨服务导入。CI 分类只补足新增双端测试的覆盖，不放宽任何既有检查。

# Error Handling Review

未知结果不能当作未提交，未知错误须传播，审计或恢复失败不得报告正常。逐文件记录职责和摘要，每项捕获与回退说明故障、依据及实际处理。全新常规审查通过后由另一全新审查人进行错误处理专项。两份报告绑定同一最终 SHA、分支、范围、干净检出、独立身份、命令、时长和结果。失败交全新修复人，修复后重走双审，之前不允许推送或触发 PR。

# Acceptance

1. 领取须核对 PR134 的候选、双审、适用作业、受保护合入及同步，区分现有授权和待定决定。用临时数据库验证在途写排空、超时、其他实例和会话的进展及快照可见性。保留可复现实验和未覆盖范围。
2. 独立冻结后，用相同向量在 Go 和 Java 的真实 HTTPS 入口验证当前会话、成员、管理权、签名与用途、必要同意、权限子集、状态转换、请求幂等、并发冲突、回执与提交未知，检查审计、Sync 和 Outbox 的事务一致性。
3. 两类纯 UI 不加载或执行后端、不订阅事件、不启动后台任务。按群配置修订验证已选版本的升级、拒绝、撤销和各端独立回退。业务类须经真实宿主配对预检与健康检查。升级逐阶段注入失败，核对停写、在途、快照、迁移、切换、恢复失败与人工恢复，拒绝跨类型升级。并发验证其他实例、基础消息、ACK 与历史引用。禁用保留数据，卸载默认 RETAINED。
4. 检查旧版本、旧授权及不可变历史兼容，验证迁移和回退保护。审查真实职责、导入、依赖、最小性及全部失败路径。候选双审通过后核实对应推送、PR 和实际 main 托管作业，受保护合入并安全同步至主目录后方可结项。

5. 使用真实 PostgreSQL 16 验证旧实例、来源与迁移账本、受理身份和修订唯一性、审计及回执不可变、单个在途调用、订阅边界、数据快照和非空时拒绝回退。保持 0001–0006 的校验和与各自的回退测试。离线验证新增 OpenAPI、正负向量、旧错误和冻结决定的来源与语义。迁移总数和错误目录的既有精确枚举只追加本版本，旧前缀仍须拒绝。

# Forbidden

本轮不得扩展冻结规范、契约、旧迁移、权限或公开运维能力。不得改写旧格式、绕过逐次授权、创建清除权限、删除历史或替代旧 renderer。不得用本地实验宣称产品、正式样包或 S4 Gate 已通过。

# Minimality

复用现有群锁、会话、Registry 验签、群配置修订、存储、通知及宿主 token/claim。仅为获批的真实配对检查增加无事件的内部预检。不得伪造事件、放开桥接或增加来宾导出、服务、公开接口、依赖或数据变换。

# Verification

恢复检查入口为 `tools/verify-loop1-ctrl-002.ps1`。

最低基线为 `python -Xutf8 -B tools/verify_frozen_architecture.py` 和 `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`。未提交时用 Development 模式检查恢复格式。运行 `python -Xutf8 -B ci/check_architecture.py --scope all --json` 及 `python -Xutf8 -B -m unittest discover -s tests/architecture`。契约与实验命令见领取记录。数据库实验须有本机 PostgreSQL 16 容器镜像，无跳过替代。产品命令见下文。

冻结还须执行 `python -Xutf8 -B -m unittest discover -s tests/contract/group -v`、`pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` 及隔离 PostgreSQL 16 下设置 `DB_TEST_ENABLE=1` 的 `python3 -B -m unittest discover -s tests/database -v`。

产品验证包含 Rust worker 的 locked 测试、Go 的 `go test ./...`、Java 的既有构建和 `tools/verify_java_im.py`、`python -Xutf8 -B -m unittest discover -s tests/ci`、`python -Xutf8 -B tests/e2e/test_parity_failures.py` 与 `python -Xutf8 -B tests/e2e/parity.py`。以仓库真实 Compose 双 profile 的 HTTPS、宿主、PostgreSQL 16、WSS 和同组向量为准。逐项核查步骤与真实跳过，保持错误和原始证据。

# Evidence

[领取与核验](../../progress/evidence/LOOP1-PLUGIN-LIFE-001/intake.md) · [决定原提案](../../progress/evidence/LOOP1-PLUGIN-LIFE-001/proposal.md)

[冻结验证](../../progress/evidence/LOOP1-PLUGIN-LIFE-001/freeze/verification.md) 记录了命令及失败重测。群契约 47 项、PostgreSQL 16.14 迁移 21 项通过，架构测试 104 项中通过 103 项，平台跳过 1 项。锁释放后仍可写，当时真实宿主排空与产品尚未验收。

# Handoff

[冻结独立验收及同步](../../progress/evidence/LOOP1-PLUGIN-LIFE-001/product/freeze-integration.md) · [恢复点](../../progress/checkpoints/2026-12-20-life-freeze.md) · [产品验证](../../progress/evidence/LOOP1-PLUGIN-LIFE-001/product/verification.md)

分支 `task/LOOP1-PLUGIN-LIFE-001`，工作树 `H:/.codex/worktrees/u/IM-platform`。最近已验收提交为 PR135 的 `86299ce958db84b3d31f5c95d71b23bde79b2c0a`，已安全同步。主目录既有修改归原所有者。产品实现与验证由 /root 和串行写者提交，本轮未委托未提交文件。S4 OPEN。

已完成签名包与权限核实、受理去重、审计、通知、订阅与业务切换，接入既有宿主的无事件预检。按 [测试及恢复说明](../../../tests/e2e/README.md) 根据原操作和已核实的领取记录恢复。运维核实是必要条件，超时和重启不会解除不明状态的暂停。已知限制、故障与重测在产品验证记录中。

候选 `ed8194b1d148096374d893f4892359d5eda9f68e` 常规审查 FAIL，未执行专项，未推送。修复提交 `bc475e7ab663b9a5f9e9e078fc35ee4c9342e165`。四项修复后的双端真实回归通过。本轮最终 SHA 的两项审查均须重新执行。详见产品验证记录。

候选 `ef0f557718d11bf8bd073eb08805778bcf94b6bc` 常规审查 PASS，错误处理专项 FAIL，未推送。修复提交 `8600f4ac44aab5f7ae53fa626ee755ce69af49cc`。预检原因与旧包损坏审计已修复，完整双端复测通过。本轮最终 SHA 的两项审查均须重新执行。详见产品验证记录。

# Next Action

对当前 review 最终提交执行全新常规独立审查，再由不同的新审查人执行错误处理专项。两项均待执行，报告位于产品验证记录约定的外部目录，文件名绑定完整候选 SHA。失败交新修复人，任何修复重做两审。通过后核实同一候选的推送与 PR 托管验收、受保护集成、实际主线和安全同步，再单独收尾。
