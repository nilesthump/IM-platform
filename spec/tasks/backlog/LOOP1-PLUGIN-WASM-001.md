---
task_id: LOOP1-PLUGIN-WASM-001
title: 业务插件 WASM 宿主、权限、资源限制与熔断
status: backlog
owner: /root
stage: S4
gate: S4
---

# Goal

从已登记、已授权的业务制品加载确定版本，在独立 Plugin Host 中执行 WASM。Go 与 Java profile 对同一制品、输入、权限和资源故障产生等价结果。本次落实业务制品来宾 ABI 与触发成员身份的架构和契约冻结。

# Inputs

通过 `spec/architecture/README.md` 和 baseline.md 解析并校验 canonical §2.1–2.3、§3、§6.1、§8、§9、§10（SRC-01 至 SRC-07）、§11、§18.3、§20；适用 ADR-0015、ADR-0016、ADR-0017 与本次 ADR-0018 冻结候选。执行 `spec/governance/` 下的 minimality、execution-boundaries、independent-review、technology-selection、error-handling。

业务依据为 `spec/domain/sync-plugin.md`、`spec/invariants/sync-plugin.md` 与 `spec/acceptance/s0-sync-plugin.md`。契约取自 `contracts/plugin-api/v1.schema.json`、`contracts/plugin-api/policy-v1.json`、`contracts/plugin-api/registry-v2.schema.json`、`contracts/plugin-api/registry-policy-v2.json`、`contracts/http/registry.openapi.json`、`contracts/fixtures/sync-plugin/golden.json`、`contracts/fixtures/registry/golden.json` 和数据库迁移 0001、0003。设计资料的来源、授权原话及待验证事项见[领取记录](../../progress/evidence/LOOP1-PLUGIN-WASM-001/intake.md)。

实例授权输入遵循 `contracts/plugin-api/instance-grants-v1.schema.json`、Plugin API v1 权限名和 Registry 已批准的用途资格规则。批准原文见 [实例授权记录](../../progress/evidence/LOOP1-PLUGIN-WASM-001/instance-grants-approval.md)。

# Technology Authorization

ADR-0017 冻结验收收据见 spec/progress/evidence/LOOP1-PLUGIN-WASM-001/adr-0017-acceptance.json。架构负责人批准另立兼容的来宾 ABI，并按已提交事件发起成员的当前权限执行、分别审计插件。具体落实见 [ADR-0018](../../architecture/decisions/ADR-0018-business-wasm-guest-abi.md)。产品在本候选独立验收并同步前仍为 BLOCKED_BY_ARCHITECTURE。

# Dependencies

LOOP1-PLUGIN-REG-001 done。PR117 验收 Registry 产品，PR118 验收并同步收尾，实际 main 为 `8bd8f86b6b958138ca83cc98bdc94aa441f158bf`。当前工作树从该提交分配。WASM 排在 §20 中首个依赖已满足的位置。

# Allowed Paths

- spec/tasks/backlog/LOOP1-PLUGIN-WASM-001.md
- spec/progress/current.md
- spec/progress/evidence/LOOP1-PLUGIN-WASM-001/**
- spec/progress/checkpoints/2026-12-02-wasmtime-freeze.md
- spec/architecture/frozen-architecture.md
- spec/architecture/baseline.md
- spec/architecture/README.md
- spec/architecture/decisions/ADR-0018-business-wasm-guest-abi.md
- .github/workflows/ci.yml
- contracts/database/migrations/0004_wasm_execution.up.sql
- contracts/database/migrations/0004_wasm_execution.down.sql
- contracts/database/migrate.py
- contracts/database/README.md
- tests/database/test_migrations.py
- tests/infrastructure/smoke.ps1
- tests/e2e/go_tls_messaging.py
- tests/contract/group/test_verification_failures.py
- contracts/plugin-api/instance-grants-v1.schema.json
- contracts/fixtures/wasm-guest-v1/instance-grants.json
- contracts/plugin-api/verify-instance-grants.py
- contracts/fixtures/wasm-guest-v1/callback.wasm
- contracts/fixtures/wasm-guest-v1/callback.wat
- contracts/fixtures/wasm-guest-v1/golden.json
- contracts/plugin-api/WASM-GUEST-V1.md
- contracts/plugin-api/verify-wasm-guest.mjs
- contracts/plugin-api/verify-wasm-guest.py
- contracts/plugin-api/wasm-guest-v1.json
- contracts/plugin-api/wasm-guest-v1.schema.json

上述部署、端到端和故障测试的变更仅限 0004 数据库迁移账本的完整有序断言及其正负例。

本轮冻结已批准的来宾 ABI、既有事件触发和 Action 执行身份。架构负责人已在当前聊天明确授权增列迁移 0004、运行器、数据库说明和测试，保存按插件及会话隔离的 Action 回执、逐次审计、已提交事件的发起成员和每实例执行结果。重复投递只计一次故障，第三次违规、停用与 Owner 通知在同一事务提交。产品激活前再按实际责任列出源码及构建路径。

用户已授权冻结现有 plugin_instances.grants JSONB 列的共享格式，绑定安装版本、选定用途与实际授予的操作权限。缺失或旧格式保留原值并停止派发，明确重新授权后恢复。两端须验证兼容性和撤权。契约切片先在此范围内冻结数据格式和机器验证，再由产品切片验证真实 Go 和 Java 执行。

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

本次可变更范围为获批的 ABI、迁移 0004、现有实例 grants 格式、相关验证和交接。0001–0003 已发布的迁移保持不可变。产品运行接入、客户端 API、完整生命周期和正式 Echo/Poll 另行按任务治理。

# Minimality

复用 v1 消息格式、既有能力和 Core 的受限桥接。只增加独立制品需使用的一块交换区、一个事件入口和一个同步调用入口。

# Verification

运行 `tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`、`python -Xutf8 -B tools/verify_frozen_architecture.py`、`python -Xutf8 -B ci/check_architecture.py --scope all --json`、既有 Plugin v1 与 Registry 契约检查，并执行 `python -Xutf8 -B contracts/plugin-api/verify-wasm-guest.py` 和 `node contracts/plugin-api/verify-wasm-guest.mjs`。

`python -Xutf8 -B contracts/plugin-api/verify-instance-grants.py` 从同一组已安装实例向量核对结构、当前版本和选定用途下的授权。

# Evidence

[领取记录与基线](../../progress/evidence/LOOP1-PLUGIN-WASM-001/intake.md)；[PR118 收尾验收与已同步主线](../../progress/evidence/LOOP1-PLUGIN-WASM-001/pr118-main-audit.json)。[ADR-0017 送审草案](../../progress/evidence/LOOP1-PLUGIN-WASM-001/calibration/ADR-0017-wasmtime-worker-draft.md)及[校准方法、结果和重放包](../../progress/evidence/LOOP1-PLUGIN-WASM-001/calibration/report.md)包含 794 条执行、6,912 条调度结果、存储事务对照与 344 条并行 IM 消息。

# Handoff

分支 task/LOOP1-PLUGIN-WASM-001。ADR-0018 的具体批准原文、合同入口和验证见[ABI 批准收据](../../progress/evidence/LOOP1-PLUGIN-WASM-001/abi-approval.md)。S1–S3 PASS，S4 OPEN。契约通过后进入双端真实产品验收。

首轮常规审查在 `8cd0d4c81aa774d279961b747dff39d822c09b16` 判定 FAIL，签署报告 SHA-256 为 `ba180a1c61a48f625e11482a08788ee83c6096a1e9ee91a318274422e22a79e2`。修复候选已明确四种 Query 返回的字段，更新已编译来宾的登记版本及消息标识，并新增触发事件、成员、插件、操作与逐次结果的审计对照。该候选须重新完成两项独立审查。

0004 与 ADR-0018 共用候选分支。预审发现来宾契约校验器将嵌套布尔 true 与数字 1 判为相等。已用独立金样验证同键变更产生 conflict，相同原操作在当前已授权的新版本中重放，保留逐次实际版本审计。PostgreSQL 16 迁移测试 15 项通过，包含双连接重复投递、审计和 Owner 通知失败回滚。[授权、命令与运行结果](../../progress/evidence/LOOP1-PLUGIN-WASM-001/migration-approval.md)。

PR120 首个候选 `80573a32` 经双审通过后，托管部署及 Java 端到端作业发现迁移清单仍止于 0003。已修正两处数据库验证和故障负例，真实 Go 部署与 Java TLS 消息验证通过；修复提交 83153072 通过常规独立审查，错误专项在布尔值和嵌套数组两种输入上发现部署冒烟误报成功。后续修复逐项验证字符串类型并按序使用 ordinal 比较，已复验这两个拒绝场景和正常部署。新候选仍须重新双审及托管验收。[故障证据及复验](../../progress/evidence/LOOP1-PLUGIN-WASM-001/migration-ledger-fix.md)

以 `2987fc2323915c2d62f06634a2840b926b413caa` 的账本名称类型修复为基础加入实例授权格式。最终提交须重新进行独立双审和托管验收。双 profile 的实际旧记录兼容与撤权结果在契约集成和同步后由产品验证收集。[授权与本地验证](../../progress/evidence/LOOP1-PLUGIN-WASM-001/instance-grants-approval.md)

# Next Action

先由全新常规审查者、不同的专项审查者分别检查 ADR-0018 最终提交。通过后核对托管作业及受保护集成和 actual-main 同步，才激活产品。
