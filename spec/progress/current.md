# Current Execution State

Current Loop: `Loop 1`
Current Stage: `S4`
Current Gate: `S4`
Gate Status: `OPEN`
Current Batch: `LOOP1-PLUGIN-WASM-001`
Batch Status: 双端 Core、Plugin Host 和签名制品端到端测试已提交，正在验证
Current Task: `LOOP1-PLUGIN-WASM-001`
Current Task State: `active`
Execution Status: 产品实现中
Assigned Worktree: H:/.codex/worktrees/w-2228/IM-platform
Task Branch: task/LOOP1-PLUGIN-WASM-001
Coordinator: /root

## Immediately Relevant Completed Work

PR121 已冻结 Action 参数的存储值域和逐次拒绝审计。独立常规、专项、候选与实际主线 CI、受保护集成和主目录同步均已核验。[独立收据](evidence/LOOP1-PLUGIN-WASM-001/pr121-main-audit.json)

常驻 Rust worker 已运行冻结的 Wasm 来宾，按 ABI 透传一次成员查询和一次发送消息 Action。启动与处理函数共用 fuel 和时钟，超额的初始或增长内存按调用归类。

## Current Blockers

Go 的旧测试夹具逐行清理 Outbox 时遇到不可变来源外键 23503。Human 已批准三个测试文件调整，修复后须重跑真实 PostgreSQL 与 NATS 集成测试。[产品接入与验证记录](evidence/LOOP1-PLUGIN-WASM-001/product-integration.md)

## Verification

- Command: `cargo test --locked --offline --target x86_64-unknown-linux-gnu -- --test-threads=1`
  - Result: Wasmtime 50.0.1，六项子进程测试通过，包括初始五页拒绝、增长拒绝、启动与处理函数共用执行量，以及可信桥接超时明确失败。
  - Evidence: `spec/progress/evidence/LOOP1-PLUGIN-WASM-001/worker-verification.md`

## Changed Files or Migrations

Go 与 Java 镜像装入同一 Wasmtime 可执行文件，两端各自的 Core 负责授权、审计和事务，端到端测试经公开 Registry 和 WSS 驱动。提交见产品接入记录。

## Known Failures, Risks, and Assumptions

旧授权恢复、PUBLIC 撤权、逐次审计及连续三次违规后的停用和通知需要两个真实 profile 实测。并行 IM 正常收发、落库及尾延迟也待验证。

## Next Exact Action

验证两个真实 profile 的签名制品，修复测试清理后执行完整回归。最终产品 SHA 的独立常规审查、错误专项、托管 CI 和主目录同步均待执行。

## Last Known Good Commit

`05870afe28269ed5cfa2a40e535a27df515c09d8`（PR121 已同步实际 main）。

## Latest Checkpoint

`spec/progress/checkpoints/2026-12-02-wasm-guest-freeze.md`

## Uncommitted Changes / Ownership

已提交的 worker、Go、Java、端到端测试分别由 /root/worker、/root/go_design、/root/java_design、/root/e2e3 实现。协调者负责接入验证和同步。主目录已有 782 项变更归原所有者。

## Architecture Conflicts / ACP / ADR

PR121 的冻结依据和批准原文见 [Action 存储值域决定](evidence/LOOP1-PLUGIN-WASM-001/action-storage.md)。当前 worker 使用 ADR-0017 的引擎及限额和 ADR-0018 的来宾 ABI。
