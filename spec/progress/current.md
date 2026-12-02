# Current Execution State

Current Loop: `Loop 1`
Current Stage: `S4`
Current Gate: `S4`
Gate Status: `OPEN`
Current Batch: `LOOP1-PLUGIN-WASM-001`
Batch Status: 实例授权格式已纳入 PR120 账本修复后的本地候选，待最终提交重新双审
Current Task: `LOOP1-PLUGIN-WASM-001`
Current Task State: `backlog`
Execution Status: 产品 BLOCKED_BY_ARCHITECTURE，待 ABI、0004 和安装实例授权契约冻结验收并同步
Assigned Worktree: H:/.codex/worktrees/w-7974/IM-platform
Task Branch: task/LOOP1-PLUGIN-WASM-001
Coordinator: /root

## Immediately Relevant Completed Work

ADR-0017 的集成基线为 401e4745c77d1bda28a137dff1d91218d1cebafd，验收收据见 spec/progress/evidence/LOOP1-PLUGIN-WASM-001/adr-0017-acceptance.json。已准备新增 BUSINESS 来宾 ABI、兼容旧版的事件和桥接格式及发起成员身份裁决。

## Current Blockers

PR120 首个候选 80573a32 已通过常规与错误专项。其托管部署及 Java 消息验证因迁移清单止于 0003 而失败。修复提交 83153072 通过常规审查，错误专项发现 Go 部署冒烟接受非字符串迁移名。严格类型修复已通过本地复验，待最终候选双审、托管 CI、受保护集成、实际 main 校验和同步。S4 OPEN。

## Verification

- Command: `python -Xutf8 -B contracts/plugin-api/verify-wasm-guest.py`
  - Result: 四种 Query 的行格式、逐次审计、嵌套布尔与数值冲突，以及数值等价的跨版本授权重放均通过。
- Command: `node contracts/plugin-api/verify-wasm-guest.mjs`
  - Result: 重新编译的 Wasm 以来宾制品版本 1.0.0 执行了真实的 Query 和 Action 往返。
  - Evidence: `contracts/fixtures/wasm-guest-v1/golden.json`

- Command: `DB_TEST_ENABLE=1 python -B -m unittest discover -s tests/database -v`
  - Result: PostgreSQL 16 共 15 项通过，0 跳过，27.582 秒。
  - Evidence: `spec/progress/evidence/LOOP1-PLUGIN-WASM-001/migration-approval.md`

- Command: `pwsh -NoProfile -File tests/infrastructure/smoke.ps1 -Profile go`、`python -B tests/e2e/go_tls_messaging.py --profile java`
  - Result: 两个真实部署入口均接受 0001–0004 账本，故障回归 7 项通过。
  - Evidence: `spec/progress/evidence/LOOP1-PLUGIN-WASM-001/migration-ledger-fix.md`

- Command: `python -Xutf8 -B contracts/plugin-api/verify-instance-grants.py`
  - Result: 通过 20 种存储格式及 23 个用途和操作授权场景，包括同一成员多用途并存时撤销 PUBLIC 后禁止派发与桥接。
  - Evidence: `spec/progress/evidence/LOOP1-PLUGIN-WASM-001/instance-grants-approval.md`

## Changed Files or Migrations

[ADR-0018](../architecture/decisions/ADR-0018-business-wasm-guest-abi.md)、正文、manifest、增量 ABI 描述、格式、fixtures、校验程序和现有 CI 契约作业。数据库迁移 0004 新增来源绑定、执行结果、Action 回执和审计、实例连续违规计数。

## Known Failures, Risks, and Assumptions

ADR-0018 首轮常规审查在 `8cd0d4c8` 发现 Query 行格式、登记版本与消息标识、逐次审计向量三项问题。修复记录见 [WASM 任务交接](../tasks/backlog/LOOP1-PLUGIN-WASM-001.md)。

两端现有 plugin-host 仅有健康入口，产品验收须经真实制品、授权及双 profile 的 IM 并行验证。

## Next Exact Action

对含 ADR-0018、迁移 0004、账本类型修复及实例授权格式的同一最终提交依次完成常规独立审查、错误专项、托管验收与受保护集成。实际 main 验证和同步后激活双 profile 宿主。

## Last Known Good Commit

`401e4745c77d1bda28a137dff1d91218d1cebafd`（ADR-0017 验收及同步收据见 spec/progress/evidence/LOOP1-PLUGIN-WASM-001/adr-0017-acceptance.json）。

## Latest Checkpoint

`spec/progress/checkpoints/2026-12-02-wasmtime-freeze.md`

## Uncommitted Changes / Ownership

契约撰写归 /root/product_readiness，首轮修复归 /root/abi_fix，本次迁移、运行器及数据库验证归 /root/migration，数据库账本清单修复归 /root/fix_ledger，名称类型修复归 /root/ledger_type_fix，实例授权格式归 /root/grants，发布和主目录安全同步归 /root。

## Architecture Conflicts / ACP / ADR

架构负责人批准来宾 ABI v1 和成员身份，具体实现边界记录于 ADR-0018。
