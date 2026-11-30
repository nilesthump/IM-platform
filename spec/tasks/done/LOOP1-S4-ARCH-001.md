---
task_id: LOOP1-S4-ARCH-001
title: 冻结 S4 分类插件架构并启动阶段
status: done
owner: /root/writer
stage: S4
gate: S4
---

# Goal

在 S3 PASS 后启动 S4 架构工作。将设计书明确的分类制品、空间授权、按端加载、升级与交付边界落入 canonical；保护现行 v1，给首个 Registry 任务明确输入。

# Inputs

通过 spec/architecture/README.md、baseline.md 校验 canonical §§2–3、6.1、6.5、8–12、15、20 和附录 A/B；ADR-0003、0004、0005、0006、0007、0009、0013、0014；spec/{domain,invariants}/sync-plugin.md、spec/acceptance/{s0-sync-plugin,client-gui}.md；contracts/plugin-api/、contracts/fixtures/sync-plugin/、contracts/database/migrations/0001_initial.up.sql。设计来源、摘要和明确决定见下列 Evidence。

# Technology Authorization

单机受控文件卷限于 A01 不可变制品内容；既有 PostgreSQL、Core、Plugin Host 和各端技术边界继续适用。WASM 引擎、签名信任机制和具体端隔离集成另需具名决定。按 AGENTS.md、research/README.md、spec/governance/{minimality,execution-boundaries,technology-selection,independent-review,error-handling}.md 执行。

# Dependencies

LOOP1-S3-GATE-001 done。PR112 收尾发布已集成至 43b1e4e507545aec7f6c208180571b90ac15a05c。

# Allowed Paths

- spec/architecture/frozen-architecture.md
- spec/architecture/baseline.md
- spec/architecture/README.md
- spec/architecture/decisions/ADR-0015-s4-plugin-platform.md
- spec/tasks/active/LOOP1-S4-ARCH-001.md
- spec/tasks/review/LOOP1-S4-ARCH-001.md
- spec/tasks/done/LOOP1-S4-ARCH-001.md
- spec/tasks/backlog/LOOP1-PLUGIN-REG-001.md
- spec/tasks/ready/LOOP1-PLUGIN-REG-001.md
- spec/tasks/active/LOOP1-PLUGIN-REG-001.md
- spec/progress/current.md
- spec/progress/evidence/LOOP1-S4-ARCH-001/**
- spec/progress/checkpoints/2026-11-30-s4-architecture.md

# Acceptance

设计书页码、SHA、人工决定与现行契约可追溯；旧版契约、历史制品和迁移可复核；各类型能够确定制品、执行端、授权、状态和失败路径。§20 说明五项既有任务的先决条件和可观察的 Gate 证据。常规独立 Review 以及不同 Agent 的错误处理专项 Review 均覆盖最终 SHA，然后通过适用的精确 SHA 托管 CI、受保护集成、实际 main 验证和主目录安全同步。此处验收覆盖架构启动，S4 产品 Gate OPEN。

# Forbidden

本任务不实现产品、修改公共 contracts 或历史迁移、重做群生命周期、执行数据清除、选用未批准依赖或宣布 S4 Gate PASS。

# Minimality

复用既有 Registry/WASM/UI/LIFE/FIX 链、两 profile、三端和官方 fixtures。只增加一个冻结前置任务，首个产品任务沿用既有 REG ID。

# Verification

`python -Xutf8 -B tools/verify_frozen_architecture.py`、`python -Xutf8 -B ci/check_architecture.py --scope all --json`、`python -Xutf8 -B contracts/plugin-api/verify.py`、干净已提交候选的 `tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`；核对 git diff 和 manifest SHA。

# Evidence

spec/progress/evidence/LOOP1-S4-ARCH-001/startup.md

# Handoff

/root/writer 在 H:/.codex/worktrees/s4/IM-platform 的 task/LOOP1-S4-ARCH-001 分支提交本候选。最后已知良好 main 为 43b1e4e507545aec7f6c208180571b90ac15a05c。双审、候选 CI、集成和安全同步待完成。当前无产品或数据库迁移；Recorder R-S4-ARCH-WRITER-20261130。已接受的 S3 记录与主目录原有工作归原所有者。

# Next Action

Coordinator 指派 fresh 常规 Review，PASS 后指派 different fresh 错误专项。最终 SHA 两项均通过后才提交托管 CI，按实际 main 核验并同步。接受记录就绪后按 REG 任务先解决所需契约决定。

本次启动完成条件：架构接受且同步后，记录检查点并将 REG 的契约准备切片按实际状态转入 ready、再 active，更新 current；完成启动记录的独立验收、集成和同步后停止。不在本启动任务内编写新公共契约或产品，不启动后续四项产品任务。

# Completion Metadata

acceptance_result: PASS
accepted_candidate_sha: 461a4084cd715e9e44bfab65a9e05dfcc3610615
integrated_main_sha: 3c4a2b63bdb2d28744852f20443827b634784207
main_sync_result: PASS
independent_review_evidence: spec/progress/evidence/LOOP1-S4-ARCH-001/acceptance/arch-audit.json
hosted_acceptance_evidence: spec/progress/evidence/LOOP1-S4-ARCH-001/acceptance/arch-main.json
main_sync_evidence: spec/progress/evidence/LOOP1-S4-ARCH-001/acceptance/arch-sync.json

# 已接受并同步的交接

task/LOOP1-S4-ARCH-001 的架构候选在 PR113 完成。证据目录保存两项独立 Review、精确 SHA 的 push/PR/main 与受保护集成和安全同步的原始收据。先前 Handoff/Next Action 记录提交时状态。当前发布检查点 spec/progress/checkpoints/2026-11-30-s4-architecture.md。REG 在现有 ID 下进入契约准备；本次状态发布由 /root/writer 负责，尚须新的双审、CI、集成和同步，完成后在 S4 OPEN 停止。
