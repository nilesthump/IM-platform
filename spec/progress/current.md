# Current Execution State

Current Loop: `Loop 1`
Current Stage: `S4`
Current Gate: `S4`
Gate Status: `OPEN`
Current Batch: `LOOP1-PLUGIN-UI-001`
Batch Status: 群会话呈现最小契约冻结
Current Task: `LOOP1-PLUGIN-UI-001`
Current Task State: `active`
Execution Status: 群呈现 HTTPS 契约与增量迁移 0006 候选待独立双审
Assigned Worktree: H:/.codex/worktrees/u/IM-platform
Task Branch: task/LOOP1-PLUGIN-UI-001
Coordinator: /root

## Immediately Relevant Completed Work

PR126 已为两种 Core 接入 Registry 2.1，独立双审、托管验收、受保护合入和主目录同步均已核验。[整合收据](evidence/LOOP1-PLUGIN-UI-001/presentation/pr126-main-audit.json)

## Current Blockers

Human 已批准[最小范围冻结及接受后双后端接入](evidence/LOOP1-PLUGIN-UI-001/presentation/approval.md)。两个新操作的产品实现依赖此次契约冻结独立接受。

## Verification

- Command: `python -Xutf8 -B -m unittest discover -s tests/contract/group -v`
  - Result: 33 项通过。含新操作的 OpenAPI、权限、修订、回执及通知向量，并验证旧群契约与完整迁移清单。
  - Evidence: `spec/progress/evidence/LOOP1-PLUGIN-UI-001/presentation/verification.md`
- Command: `DB_TEST_ENABLE=1 python3 -Xutf8 -B -m unittest discover -s tests/database -v`
  - Result: PostgreSQL 16 上 19 项通过，含 0005 数据升级、重入、无损回退与有配置或回执时拒绝回退。
  - Evidence: `spec/progress/evidence/LOOP1-PLUGIN-UI-001/presentation/pg16-migration.json`

## Changed Files or Migrations

新增 presentation.openapi.json、PRESENTATION_CONFLICT、群共享向量及 0006_group_presentation 迁移。更新对应的错误目录、迁移清单和验证入口。

## Known Failures, Risks, and Assumptions

同一群修订下成员资格仍可能改变。产品需重验当前 Session、授权和实际安装用途。应用回退须保留已提交的修订及回执。三端仍须验证真实签名制品、隔离、权限变化与默认回退。

## Next Exact Action

本轮最终候选的常规审查和错误专项待独立执行。根据任务分支最终 SHA 在 `C:/Users/21441/.codex/visualizations/2026/12/10/01a260e1-0433-72c3-a9c2-c94f5a730251/release/` 依次读取 `regular-<sha>.json`、`error-<sha>.json` 和 `integration-<sha>.json`，核实受保护合入、实际 main 与安全同步。通过后按契约在 Go 与 Java Core 实现两项操作并实测并发、权限变化与故障恢复。

## Last Known Good Commit

`2334d6aba4073fe5058b8267c8be1704aa254159` 为已验收并同步的 PR126 实际 main。

## Latest Checkpoint

`spec/progress/checkpoints/2026-12-12-ui-presentation.md`

## Uncommitted Changes / Ownership

/root/presentation_freeze 负责契约和本轮候选证据，/root 负责整合与安全同步。主目录原有改动归原所有者。

## Architecture Conflicts / ACP / ADR

依据现行 §8.1、§8.2、ADR-0019 和本次最小范围授权。Web 选择驻内存，群主更新只接受确定版本或默认选择。
