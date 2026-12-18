# Current Execution State

Current Loop: `Loop 1`
Current Stage: `S4`
Current Gate: `S4`
Gate Status: `OPEN`
Current Batch: `LOOP1-PLUGIN-UI-001`
Batch Status: 群快照与签名制品取用
Current Task: `LOOP1-PLUGIN-UI-001`
Current Task State: `active`
Execution Status: 双后端撤权复验本地通过，Windows 独立控件直接依赖 BLOCKED_BY_ARCHITECTURE
Assigned Worktree: H:/.codex/worktrees/u/IM-platform
Task Branch: task/LOOP1-PLUGIN-UI-001
Coordinator: /root

## Immediately Relevant Completed Work

[PR128 双后端产品](evidence/LOOP1-PLUGIN-UI-001/presentation-core/pr128-main-audit.json)已通过两项独立审查、适用托管 CI、受保护合入、实际主线验证和安全同步。新增签名制品取包测试提交 `f2562c978464d5c1063272f7ee8ed036ee3d02de`。

## Current Blockers

当前可写范围限双后端及验收交接。三端产品接入待明确切片路径。Windows 的直接绑定须先获批准并冻结。详见[宿主输入核对](evidence/LOOP1-PLUGIN-UI-001/presentation-core/artifact-reads.md)。

## Verification

- Command: `python -Xutf8 -B tests/e2e/parity.py`
  - Result: 补上 WABT 1.0.39 路径后完整通过。Go、Java 均验证声明式和自定义包的同群快照、按摘要取用、同修订撤权、成员隔离和独立实例权限。
  - Evidence: `spec/progress/evidence/LOOP1-PLUGIN-UI-001/presentation-core/artifact-reads.md`
- Command: `python -Xutf8 -B -m unittest discover -s tests/contract/group -v`
  - Result: 33 项通过。另有 PostgreSQL 16.14 迁移 19 项通过，架构测试 98 项通过、1 项平台跳过。
  - Evidence: `spec/progress/evidence/LOOP1-PLUGIN-UI-001/presentation-core/artifact-reads.md`

## Changed Files or Migrations

仅两份双后端 HTTPS 测试及本任务证据和交接。沿用 0006，没有产品、迁移或契约变更。

## Known Failures, Risks, and Assumptions

Android API 34 所测镜像不提供系统 Ed25519，API 37 所测镜像通过三个签名及三个篡改对照。独立设备能力测试未覆盖产品宿主。v1 只传 TEXT，不能据此认定已验证历史 PLUGIN 消息回退。

## Next Exact Action

本轮为 UI 任务的双后端取包与撤权验证。按最终提交 SHA 在 `C:/Users/21441/.codex/visualizations/2026/12/18/01a286e8-2ed9-7971-9103-2a5f9a259615/release/` 查收 `regular-<sha>.json`、`error-<sha>.json` 和 `integration-<sha>.json`。依次核对独立常规审查、另一位新审查人的错误处理专项、适用的候选及实际 main 作业与步骤、受保护合入和主目录同步。缺一项先补该环节。当前提交不预写独立通过结论。

继续同一 active 任务。客户端生产路径未在当前切片开放。先确认三端切片的精确文件和 GUI 证据矩阵。Windows 直接绑定须有 Human 决定并完成冻结验收。按端检查签名、同修订撤权、默认优先、隔离和历史文本回退。Web 选择只驻内存。

## Last Known Good Commit

`19618ce15a5569dc65f36c3e4103f0625ee22d4e` 为已验收并同步的 PR128 实际 main。

## Latest Checkpoint

`spec/progress/checkpoints/2026-12-12-ui-presentation-core.md`

## Uncommitted Changes / Ownership

/root/group_artifact 负责两份测试，/root 负责收据、验证和交接。主目录原有改动归原所有者，保留原分支和索引。

## Architecture Conflicts / ACP / ADR

ADR-0019 已批准独立 WebView2 控件。是否仅为其创建、隔离和释放，将 webview2-com 0.39.1 与 windows 0.62.2 加入 §6.1 直接原生依赖授权？当前二者只作为间接依赖锁定。
