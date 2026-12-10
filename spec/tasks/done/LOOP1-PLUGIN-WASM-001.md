---
task_id: LOOP1-PLUGIN-WASM-001
title: 业务插件 WASM 宿主、权限、资源限制与熔断
status: done
owner: /root
stage: S4
gate: S4
---

# Goal

从 Registry 取用获准的不可变业务制品，在独立 Plugin Host 中执行同一 Wasm 来宾。Go 和 Java 各自经 Core 的事件、Query、Action 正常入口验证权限、幂等、审计、资源计量、熔断和通知。在两个真实 profile 下验证旧授权、重新授权、PUBLIC 撤权及并行 IM。

# Inputs

通过 `spec/architecture/README.md` 和 baseline.md 解析并校验 canonical §2.1–2.3、§3、§6.1、§8、§9、§10（SRC-01 至 SRC-07）、§11、§18.3、§20；适用 ADR-0015、ADR-0016、ADR-0017 与已接受的 ADR-0018。执行 `spec/governance/` 下的 minimality、execution-boundaries、independent-review、technology-selection、error-handling。

业务依据为 `spec/domain/sync-plugin.md`、`spec/invariants/sync-plugin.md` 与 `spec/acceptance/s0-sync-plugin.md`。契约取自 `contracts/plugin-api/v1.schema.json`、`contracts/plugin-api/policy-v1.json`、`contracts/plugin-api/registry-v2.schema.json`、`contracts/plugin-api/registry-policy-v2.json`、`contracts/http/registry.openapi.json`、`contracts/fixtures/sync-plugin/golden.json`、`contracts/fixtures/registry/golden.json` 和数据库迁移 0001、0003、0004。设计资料的来源、授权原话及待验证事项见[领取记录](../../progress/evidence/LOOP1-PLUGIN-WASM-001/intake.md)。

实例授权输入遵循 `contracts/plugin-api/instance-grants-v1.schema.json`、Plugin API v1 权限名和 Registry 已批准的用途资格规则。批准原文见 [实例授权记录](../../progress/evidence/LOOP1-PLUGIN-WASM-001/instance-grants-approval.md)。

# Technology Authorization

已接受的 ADR-0017 和 ADR-0018 授权 Wasmtime 50.0.1 及两端共用的受控 Rust worker。Go 与 Java 分别监督 worker，Core 保有资格、权限判断、持久化和副作用。采用既有依赖和标准库完成服务内装配。验证依据为来宾 ABI v1、实例授权格式 v1、Registry 契约及迁移 0004。

# Dependencies

Registry 已验收。PR119 冻结 Wasmtime 及配额，PR120 冻结来宾 ABI、迁移 0004 和实例授权格式。PR120 的候选为 ad869de809afc9f04c2bc58fd1f0762742aaa414，实际 main 为 baf923bfbadf075b0cd1359837c38e2180cf4651，受保护集成、主线验收及本地安全同步均经独立核验，见下列收据。

# Allowed Paths

- spec/tasks/backlog/LOOP1-PLUGIN-WASM-001.md
- spec/tasks/ready/LOOP1-PLUGIN-WASM-001.md
- spec/tasks/active/LOOP1-PLUGIN-WASM-001.md
- spec/tasks/review/LOOP1-PLUGIN-WASM-001.md
- spec/tasks/done/LOOP1-PLUGIN-WASM-001.md
- spec/progress/current.md
- spec/progress/evidence/LOOP1-PLUGIN-WASM-001/**
- spec/progress/checkpoints/2026-12-02-wasm-guest-freeze.md
- contracts/plugin-api/WASM-GUEST-V1.md
- contracts/plugin-api/verify-wasm-guest.py
- contracts/fixtures/wasm-guest-v1/action-storage.json
- tests/database/test_migrations.py
- backend/plugin-host/worker/Cargo.toml
- backend/plugin-host/worker/Cargo.lock
- backend/plugin-host/worker/src/main.rs
- backend/plugin-host/worker/src/engine.rs
- backend/plugin-host/worker/src/protocol.rs
- backend/plugin-host/worker/tests/execution.rs
- backend/go/Dockerfile
- backend/go/main.go
- backend/go/plugin-host/http.go
- backend/go/plugin-host/worker.go
- backend/go/plugin-host/worker_test.go
- backend/go/core/http.go
- backend/go/core/registry.go
- backend/go/core/message.go
- backend/go/core/group.go
- backend/go/core/wasm_dispatch.go
- backend/go/core/wasm_bridge.go
- backend/go/core/wasm_result.go
- backend/go/core/wasm_test.go
- backend/go/core/group_test.go
- backend/go/core/message_test.go
- backend/go/tests/message_test.go
- backend/java/Dockerfile
- backend/java/Main.java
- backend/java/plugin-host/Health.java
- backend/java/plugin-host/WasmWorker.java
- backend/java/core/auth/CoreAuth.java
- backend/java/core/im/Messages.java
- backend/java/core/im/Groups.java
- backend/java/core/registry/Registry.java
- backend/java/core/im/WasmDispatch.java
- backend/java/core/im/WasmBridge.java
- backend/java/core/im/WasmResult.java
- deploy/compose.yaml
- ci/classify.py
- tests/ci/test_classify.py
- .github/workflows/ci.yml
- tests/e2e/wasm_tls.py
- tests/e2e/go_tls_messaging.py
- tests/e2e/registry_tls.py

本任务的 allowed_paths 仅限定写入范围。§3、§10 的 SRC-01 至 SRC-07 及 §11 约束实际依赖和服务职责。Rust 路径限来宾 ABI 和可信执行计量。两端 plugin-host 限调度、监督及桥接，Core 限现有 Registry、事件绑定和事务执行。部署及 CI 路径限运行本任务的 worker 和双端验收。

# Error Handling Review

业务插件已识别的超时、trap、资源越限按现行熔断规则处理；未知宿主错误和不变量失败必须传播，原型区分测量失败、插件故障与宿主故障。产品冻结、实现和任何修复候选均按 `spec/governance/error-handling.md` 在推送前依次完成 fresh 常规审查及另一 fresh 错误专项，并记录各自精确 SHA、范围、生产文件及结果。

# Acceptance

1. 原型用相同固定输入比较两种部署，记录正常执行、内存和执行量限制、中断、连续异常及并行 IM 的观测与局限，并保留命令、版本和原始结果。裁决前不采用原型数值作为产品指标。
2. 产品在 Go、Java 两个真实 profile 下从 Registry 的获准业务制品取用同一版本。验证权限受限的 Host bridge、只读分页查询、Action 逐次鉴权与幂等审计，及拒绝对数据库、宿主文件、任意网络和其他实例内存的直接访问。纯 UI 制品不得产生后端加载、执行、订阅或后台任务。
3. 以实际执行验证获批资源额度，逐次核验连续三次超时、panic 或越限后的 AUTO_DISABLED、Owner 通知及独立 IM 正常收发；按契约验证成功调用后的连续计数。检查实际服务职责、依赖方向及两端同输入结果。
4. 产品交付须有最终 SHA 的独立双审、适用 hosted CI、受保护集成、实际 main 验收和主目录安全同步。S4 Gate 另行验收。
5. ABI 冻结前从同一固定编译的 Wasm 来宾重放事件及 Query、Action 往返；检查 UTF-8、交换区边界、跨实例拒绝、撤权后重试、发起成员和独立插件审计的兼容向量。

6. 在 PostgreSQL 16 实测 0003 升级、回退、并发、重复投递的结果与 Action 审计、第三次违规停用并通知 Owner 的事务原子性。保留原业务数据、回执与审计证据。

7. 冻结实例授权格式。两个产品 profile 均须验证旧 JSONB 保留和停派、明确授权恢复、PUBLIC 撤权而 TEST 仍有效时停止派发，以及同一 Action 重试重新鉴权。

# Forbidden

Human 明确批准把无法按 PostgreSQL 16 的 text/jsonb 值域原样保存的 Wasm Action 参数冻结为既有 rejected/invalid 并逐次审计。契约写入例外仅限上列 Wasm ABI 说明、Action 存储向量和校验器。数据库测试只检验现有迁移。详情见[裁决记录](../../progress/evidence/LOOP1-PLUGIN-WASM-001/action-storage.md)。

其余工作禁止修改已发布契约、数据库迁移、权限范围、ACK、基础 IM 语义及 Frozen Architecture。插件生命周期、客户端呈现、正式 Echo/Poll 发布和 S4 Gate 验收仍属独立任务。

# Minimality

复用 v1 消息格式、既有能力和 Core 的受限桥接。只增加独立制品需使用的一块交换区、一个事件入口和一个同步调用入口。

# Verification

运行 `tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`、`python -Xutf8 -B tools/verify_frozen_architecture.py`、`python -Xutf8 -B ci/check_architecture.py --scope all --json`、既有 Plugin v1 与 Registry 契约检查，并执行 `python -Xutf8 -B contracts/plugin-api/verify-wasm-guest.py` 和 `node contracts/plugin-api/verify-wasm-guest.mjs`。

`python -Xutf8 -B contracts/plugin-api/verify-instance-grants.py` 从同一组已安装实例向量核对结构、当前版本和选定用途下的授权。

本冻结执行真实 PostgreSQL 16 的 `DB_TEST_ENABLE=1 python3 -Xutf8 -B -m unittest discover -s tests/database -v`（16/16 通过）及上述来宾、Plugin、Registry、架构校验。详情见[本次冻结证据](../../progress/evidence/LOOP1-PLUGIN-WASM-001/action-storage.md)。首轮常规审查对 c0b67ff6 判定 FAIL。修复提交 c6c7e68a 已通过常规审查及另一独立专项审查，详见 PR121 主线验收收据。

# Evidence

2026-12-03 Human 答复“批准调整这三个测试文件”，范围限任务所列三个 Go 测试夹具的数据清理。真实 PostgreSQL 与 NATS 上的整套复验见[产品接入记录](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-integration.md)。

[领取记录与基线](../../progress/evidence/LOOP1-PLUGIN-WASM-001/intake.md)；[PR118 收尾验收与已同步主线](../../progress/evidence/LOOP1-PLUGIN-WASM-001/pr118-main-audit.json)。[ADR-0017 送审草案](../../progress/evidence/LOOP1-PLUGIN-WASM-001/calibration/ADR-0017-wasmtime-worker-draft.md)及[校准方法、结果和重放包](../../progress/evidence/LOOP1-PLUGIN-WASM-001/calibration/report.md)包含 794 条执行、6,912 条调度结果、存储事务对照与 344 条并行 IM 消息。

PR119、PR120 和 PR121 依次冻结执行限额、来宾 ABI / 实例授权、Action 存储值域。运行时确认的 Core 重派语义、Java 宿主最后一次修复及此前候选的回归记录可在任务证据目录恢复。[产品接入](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-integration.md) · [运行时证据](../../progress/evidence/LOOP1-PLUGIN-WASM-001/runtime-qualification.json) · [Java 截止时间与进程回收](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-fix7.md)

# Handoff

产品分支 `task/LOOP1-PLUGIN-WASM-001`，工作树 `H:/.codex/worktrees/w-2228/IM-platform`。从已同步的 PR121 基线 `05870afe28269ed5cfa2a40e535a27df515c09d8` 到最终产品候选 `7513c5699c3238bc21561bed4737afb4d6a6eeac`，/root/regular_7513 常规审查 PASS，随后 /root/error_7513 错误处理专项 PASS。两个真实部署使用同一签名 BUSINESS 制品，覆盖授权与撤权、Action 幂等和逐次审计、配额、熔断及 Owner 通知。两端各 24 条并行 IM 消息均确认并送达。[常规审查](../../progress/evidence/LOOP1-PLUGIN-WASM-001/pr122/product-regular-7513c569.json) · [错误专项](../../progress/evidence/LOOP1-PLUGIN-WASM-001/pr122/product-error-7513c569.json) · [双端实测收据](../../progress/evidence/LOOP1-PLUGIN-WASM-001/pr122/product-parity-7513c569-receipt.json)

PR122 候选 push 47636733116、PR 47636764553 均为 14/14 成功。受保护合入后的实际 main 为 `bc9f2c07255fcfe30281cec94b92080465b78c40`。主线运行 48585512070 首次因 Maven Central HTTP 429 导致 mobile、gate 失败，第二次在相同 SHA 上 14/14 成功。/root/integration_audit6 核对合入父提交、树、实际主线测试与 `H:/IM-platform` 安全同步。该 SHA 为本任务最后已验收并同步的提交。主目录保全原分支、索引和 782 条本地路径。[首次失败收据](../../progress/evidence/LOOP1-PLUGIN-WASM-001/pr122/hosted-main-48585512070-attempt1-failure.json) · [独立主线验收](../../progress/evidence/LOOP1-PLUGIN-WASM-001/pr122/pr122-main-audit.json) · [同步收据](../../progress/evidence/LOOP1-PLUGIN-WASM-001/pr122/sync-bc9f2c07255fcfe30281cec94b92080465b78c40.json)

# Next Action

产品任务已完成，S4 Gate OPEN。收尾记录由 /root/closure_author 编制，/root 负责对其提交安排全新常规审查、另一独立错误专项及适用的精确 SHA 托管 CI、受保护合入、实际 main 验收和主目录安全同步。
