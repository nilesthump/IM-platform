# Current Execution State

Current Loop: `Loop 1`
Current Stage: `S4`
Current Gate: `S4`
Gate Status: `OPEN`
Current Batch: `LOOP1-PLUGIN-WASM-001`
Batch Status: 产品实现已启动
Current Task: `LOOP1-PLUGIN-WASM-001`
Current Task State: `active`
Execution Status: Rust 执行进程及双端产品接入待验证
Assigned Worktree: H:/.codex/worktrees/w-7974/IM-platform
Task Branch: task/LOOP1-PLUGIN-WASM-001
Coordinator: /root

## Immediately Relevant Completed Work

PR120 已完成来宾 ABI、事件身份、实例 grants 和迁移 0004 的独立双审、托管 CI、受保护合入与主目录安全同步。产品任务由 backlog 经 ready 进入 active。

## Current Blockers

当前产品需要共用 worker、两端 Plugin Host 监督和 Core 侧授权与事务接入。S4 OPEN。

## Verification

- Command: `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`
  - Result: 冻结候选在干净工作树通过恢复检查。PostgreSQL 16 的 15 个测试、账本故障回归与来宾和授权向量已通过。
  - Evidence: `spec/progress/evidence/LOOP1-PLUGIN-WASM-001/pr120-main-audit.json`

## Changed Files or Migrations

PR120 验收数据库迁移 0004、来宾 ABI 与实例授权格式。产品准入范围见当前任务。

## Known Failures, Risks, and Assumptions

旧授权按新契约保留，缺失或不可识别时禁止运行。真实 Go 与 Java 双端的资源与故障验证尚待取得。PR120 首次 actual-main 容器构建故障及最终验收已归档。

## Next Exact Action

实现共享 Rust worker，验证受限 ABI、启动与调用的同一预算、宿主可观察的资源拒绝，再接入 Go、Java 宿主与 Core。

## Last Known Good Commit

`baf923bfbadf075b0cd1359837c38e2180cf4651`（PR120 已同步 actual main）。

## Latest Checkpoint

`spec/progress/checkpoints/2026-12-02-wasm-guest-freeze.md`

## Uncommitted Changes / Ownership

任务激活、检查点和验收收据归 /root，共用 worker 首个产品切片归 /root/product_writer。主目录原有 782 条路径归原所有者。

## Architecture Conflicts / ACP / ADR

ADR-0017 和 ADR-0018 及已接受契约约束本任务。用户明确批准实例授权格式与两个真实 profile 的兼容、撤权验证。
