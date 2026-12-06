---
task_id: LOOP1-PLUGIN-WASM-001
title: 业务插件 WASM 宿主、权限、资源限制与熔断
status: review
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

[领取记录与基线](../../progress/evidence/LOOP1-PLUGIN-WASM-001/intake.md)；[PR118 收尾验收与已同步主线](../../progress/evidence/LOOP1-PLUGIN-WASM-001/pr118-main-audit.json)。[ADR-0017 送审草案](../../progress/evidence/LOOP1-PLUGIN-WASM-001/calibration/ADR-0017-wasmtime-worker-draft.md)及[校准方法、结果和重放包](../../progress/evidence/LOOP1-PLUGIN-WASM-001/calibration/report.md)包含 794 条执行、6,912 条调度结果、存储事务对照与 344 条并行 IM 消息。

# Handoff

分支 `task/LOOP1-PLUGIN-WASM-001`，工作树 `H:/.codex/worktrees/w-2228/IM-platform`。PR121 候选 `c6c7e68affdbc27cb6bad5f028a05b7bd5955efa` 已通过两项独立审查、托管验收和受保护集成；实际主线 `05870afe28269ed5cfa2a40e535a27df515c09d8` 已验证并安全同步。[PR121 原始收据](../../progress/evidence/LOOP1-PLUGIN-WASM-001/pr121-main-audit.json)

共用 Rust worker 在固定编译来宾上交付两次实际桥接，五页初始内存现能报告已确认的配额违规。`cargo test --locked --offline --target x86_64-unknown-linux-gnu -- --test-threads=1` 六项全过。实现及此交接归 /root/worker，双端产品和受保护同步由 /root 协调。[本地运行结果与待验事项](../../progress/evidence/LOOP1-PLUGIN-WASM-001/worker-verification.md)

# Next Action

双端 Core、Plugin Host、真实 TLS 消息链与 4 MiB 存储边界已在产品提交 `89c75bc266e6fbec5ea0614300b5586a0d48ac6d` 上完成本地验证。Go 旧测试清理曾遇到 23503。Human 于 2026-12-03 答复“批准调整这三个测试文件”，范围限上述三个既有 Go 测试夹具的数据清理；对应修复与真实 PostgreSQL/NATS 整套复验已完成。[产品记录](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-integration.md) · [最终双端原始结果](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-parity.txt)

候选 `d59507bc59cdb5433fcc183f443af19c8eb3414c` 常规独立审查 FAIL，未进入错误处理专项。/root/product_fix1 已修正 Go Core 的确定性失败重派、Go Plugin Host 启动前的完整事件验证，以及恢复记录的 Verification 格式。真实 PostgreSQL 扫描、授权回归及 Host 入口测试均已通过。[原审查报告](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-regular-d59507bc.json) · [修复与验证](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-fix1.md)

候选 `c2b17bd5e728fe816d20a9d705b95001ef486c8a` 常规独立审查 FAIL，未进入专项。/root/product_fix2 已修复 Java 成功回复绑定及双端资源标记校验，Go 保留每次 Action 请求的 UUID 拼写。Go、Java 宿主向量和 PostgreSQL 幂等审计回归均通过。[独立报告](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-regular-c2b17bd5.json) · [原候选双端原始结果](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-parity-c2b17bd5.txt) · [修复与验证](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-fix2.md)

候选 `0120a13e0657607515388f5ea09a890bcee5e667` 常规独立审查 FAIL，未进入专项。/root/product_fix3 已修复两端宿主对不可保存参数的回复校验，以及 Java Core 与宿主邮箱内长字段名解析。两端宿主均已验证冻结 Action 存储向量与资源标记。E2E 新来宾在同一幂等键下先提交具有 50001 字符成员名的有效值，再尝试带 U+0000 的值，核对独立审计及先前的持久结果。[独立报告](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-regular-0120a13e.json) · [原候选两端结果](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-parity-0120a13e.txt) · [本轮本地验证](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-fix3.json)

候选 `c45d779b0ef955bff0c5b4dd72172393984aab47` 的双端 parity 已通过。独立常规审查在 Java 实测出 `createdAt` 五位年份误收及十位小数秒误拒，随后中断。/root/timestamp_fix 已按既有消息时间规则修复两个宿主，保留来宾收到的原始字符串。Go 宿主入口回归、Java 编译及两套冻结校验器的日期对照通过。[复现与修复验证](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-fix4.md) · [c45d779b 双端运行原文](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-parity-c45d779b.txt)

候选 `8ae8292b01141730114319254e5ba3a219343f4d` 在相同签名来宾上通过双端 parity。常规独立审查发现，Go Core 的整树解码会提前拒绝部分邮箱内的合法 Action，导致遗漏逐次鉴权与审计。/root/depth_fix 修复了 Go Core 的请求解析和 Host 的回执核对。在本地离线解析与 PostgreSQL 16.14 正常业务回归中验证了值域、等价重放、已存值和逐次审计。[独立报告](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-regular-8ae8292b.json) · [双端运行原文](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-parity-8ae8292b.txt) · [本轮验证](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-fix5.md)

候选 `2b7ac7a4f6f30bff1877bfa3556bda0f820f9193` 通过双端 parity 和常规独立审查，错误处理专项判定 FAIL。/root/reply_fix6 修复了宿主对拒绝原因的校验、Go 子进程回收期限及两端同时失败时的错误保留。Java 关闭时也会处理全部子进程。[常规审查](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-regular-2b7ac7a4.json) · [错误处理专项](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-error-2b7ac7a4.json) · [修复与本地验证](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-fix6.md)

候选 `2bae343440471852139749aac9c131580961a4f7` 通过两端 parity 和常规独立审查。错误处理专项发现 Java 宿主在截止时无法保证请求返回，正在终止的子进程也可能被复用。/root/java_deadline_fix7 修复正常入口的等待、错误归因和回收。Go、Java、架构、Plugin/Registry 与 ABI 的本地检查详见本轮记录。[常规审查](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-regular-2bae3434.json) · [错误专项](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-error-2bae3434.json) · [修复及验证](../../progress/evidence/LOOP1-PLUGIN-WASM-001/product-fix7.md)

下一步由 /root 在本修复的干净提交执行双端 parity。对已同步基线 `05870afe28269ed5cfa2a40e535a27df515c09d8` 至本候选的全部改动安排全新常规独立审查，常规通过后由不同的新审查者在同一 SHA 做错误处理专项。两项均待审。随后核验精确候选 CI、受保护集成、实际 main 和主目录同步。分支 `task/LOOP1-PLUGIN-WASM-001` 仍在 review，最后已接受并同步的版本为上述基线，S4 Gate OPEN。
