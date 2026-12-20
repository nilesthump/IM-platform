---
task_id: LOOP1-PLUGIN-LIFE-001
title: 群插件安装、启停、卸载、升级与回滚
status: active
owner: /root
stage: S4
gate: S4
---

# Goal

让群内获准的确定版本可以安装、启停、卸载、同类型升级和失败回滚，基础 IM 保持可用。首步核实依赖和既有契约，验证数据库排空前提，提出 ADR-0015 留给 LIFE 的最小决定。`APPROVED_PENDING_FREEZE`。Human 已批准两项决定，涵盖权限、接口、增量迁移、升级与恢复。待按 §2.1 正式冻结、独立双审及受保护集成。冻结验收完成前不实施产品。

# Inputs

- 先读 `spec/architecture/README.md` 和 `spec/architecture/baseline.md` 并核验规范及历史 PDF。适用 §2.1–2.3、§3、§4.3、§6.1、§8、§9、§10 SRC-01 至 SRC-07、§11–14 和 §20，以及 ADR-0013 至 ADR-0020。按 [ADR-0015](../../architecture/decisions/ADR-0015-s4-plugin-platform.md) 第三项核实待决边界。
- `spec/domain/sync-plugin.md`、`spec/invariants/sync-plugin.md`、`spec/acceptance/s0-sync-plugin.md`。旧版持续服务和新分类的暂停排空按 §9.2 分别验证。设计输入及摘要见 [S4 启动记录](../../progress/evidence/LOOP1-S4-ARCH-001/startup.md)。
- `spec/governance/minimality.md`、`spec/governance/execution-boundaries.md`、`spec/governance/independent-review.md`、`spec/governance/technology-selection.md`、`spec/governance/error-handling.md`。
- `contracts/database/README.md`、迁移 0001–0006 及各自回退脚本。读取 `contracts/plugin-api/` 的 v1 Schema 和策略、Registry 2.0 与 2.1 的 Schema 和策略、两种实例授权、Wasm 来宾 ABI v1，及 `contracts/fixtures/` 中 sync-plugin、registry、wasm-guest-v1、group 的对应样例。
- `contracts/http/` 下 registry、group、presentation、render、plugin-history 和 sync 的 OpenAPI，以及 `contracts/errors/http-errors.schema.json`、`contracts/websocket/sync-v1.schema.json`。

# Freeze Scope

**2026-12-20 冻结范围。** Human 已明确批准 [原提案](../../progress/evidence/LOOP1-PLUGIN-LIFE-001/proposal.md) 的两项决定。本候选按 §2.1 冻结 §9、ADR-0021、群生命周期命令、查询、错误及增量迁移，验证准入、幂等、审计、订阅与恢复。正式接受后才实施产品。

- [批准原文](../../progress/evidence/LOOP1-PLUGIN-LIFE-001/freeze/human-approval.md)、[ADR-0021](../../architecture/decisions/ADR-0021-group-plugin-lifecycle.md)、`contracts/http/lifecycle.openapi.json`、`contracts/fixtures/group/lifecycle.json` 和迁移 0007 是本轮待审对象。

# Technology Authorization

沿用 PostgreSQL 16 和仓库现有 Python 3、Node、PowerShell 验证工具。无新产品依赖。后端职责遵守 §3、§10、§11、ADR-0014、ADR-0017、ADR-0018。

# Dependencies

- [LOOP1-PLUGIN-WASM-001](../done/LOOP1-PLUGIN-WASM-001.md) 已完成，PR122 产品及 PR123 收尾已同步。
- [LOOP1-PLUGIN-UI-001](../done/LOOP1-PLUGIN-UI-001.md) 已完成，PR133 产品及 PR134 收尾已同步。

# Allowed Paths

- spec/tasks/active/LOOP1-PLUGIN-LIFE-001.md
- spec/progress/current.md
- spec/progress/evidence/LOOP1-PLUGIN-LIFE-001/intake.md
- spec/progress/evidence/LOOP1-PLUGIN-LIFE-001/pr134-main-audit.json
- spec/progress/evidence/LOOP1-PLUGIN-LIFE-001/proposal.md
- spec/progress/evidence/LOOP1-PLUGIN-LIFE-001/drain.py
- spec/progress/evidence/LOOP1-PLUGIN-LIFE-001/drain.json

- spec/architecture/README.md
- spec/architecture/baseline.md
- spec/architecture/frozen-architecture.md
- spec/architecture/decisions/ADR-0021-group-plugin-lifecycle.md
- tools/verify_frozen_architecture.py
- tests/architecture/test_frozen_architecture.py
- contracts/http/lifecycle.openapi.json
- contracts/errors/http-errors.schema.json
- contracts/http/verify-auth-user-friend.ps1
- contracts/fixtures/group/lifecycle.json
- contracts/database/README.md
- contracts/database/migrate.py
- contracts/database/migrations/0007_plugin_lifecycle.up.sql
- contracts/database/migrations/0007_plugin_lifecycle.down.sql
- tests/database/test_migrations.py
- tests/contract/group/test_lifecycle.py
- tests/contract/group/test_verification_failures.py
- tests/infrastructure/smoke.ps1
- tests/e2e/go_tls_messaging.py
- spec/progress/evidence/LOOP1-PLUGIN-LIFE-001/freeze/**

本次限于领取、隔离实验、已批准的冻结与恢复记录。基础设施和端到端入口仅同步既有精确迁移清单。产品路径待冻结接受后按职责列出。

# Error Handling Review

未知结果不能当作未提交，未知错误须传播，审计或恢复失败不得报告正常。逐文件记录职责和摘要，每项捕获与回退说明故障、依据及实际处理。全新常规审查通过后由另一全新审查人进行错误处理专项。两份报告绑定同一最终 SHA、分支、范围、干净检出、独立身份、命令、时长和结果。失败交全新修复人，修复后重走双审，之前不允许推送或触发 PR。

# Acceptance

1. 领取须核对 PR134 的候选、双审、适用作业、受保护合入及同步，区分现有授权和待定决定。用临时数据库验证在途写排空、超时、其他实例和会话的进展及快照可见性。保留可复现实验和未覆盖范围。
2. 独立冻结后，用相同向量在 Go 和 Java 的真实 HTTPS 入口验证当前会话、成员、管理权、签名与用途、必要同意、权限子集、状态转换、请求幂等、并发冲突、回执与提交未知，检查审计、Sync 和 Outbox 的事务一致性。
3. 两类纯 UI 不加载或执行后端、不订阅事件、不启动后台任务。按群配置修订验证已选版本的升级、拒绝、撤销和各端独立回退。业务类须经真实宿主配对预检与健康检查。升级逐阶段注入失败，核对停写、在途、快照、迁移、切换、恢复失败与人工恢复，拒绝跨类型升级。并发验证其他实例、基础消息、ACK 与历史引用。禁用保留数据，卸载默认 RETAINED。
4. 检查旧版本、旧授权及不可变历史兼容，验证迁移和回退保护。审查真实职责、导入、依赖、最小性及全部失败路径。候选双审通过后核实对应推送、PR 和实际 main 托管作业，受保护合入并安全同步至主目录后方可结项。

5. 使用真实 PostgreSQL 16 验证旧实例、来源与迁移账本、受理身份和修订唯一性、审计及回执不可变、单个在途调用、订阅边界、数据快照和非空时拒绝回退。保持 0001–0006 的校验和与各自的回退测试。离线验证新增 OpenAPI、正负向量、旧错误和冻结决定的来源与语义。迁移总数和错误目录的既有精确枚举只追加本版本，旧前缀仍须拒绝。

# Forbidden

本轮不得接入产品或扩展批准范围。不得改写旧格式、绕过逐次授权、创建清除权限、删除历史或替代旧 renderer。不得用本地实验宣称产品、正式样包或 S4 Gate 已通过。

# Minimality

复用现有实例键、版本、用途、私有数据和配置修订。确认缺口后才提出增量存储。隔离实验只用现有迁移和合成数据，不增加服务、消息通道、宿主权限或迁移语言。

# Verification

恢复检查入口为 `tools/verify-loop1-ctrl-002.ps1`。

最低基线为 `python -Xutf8 -B tools/verify_frozen_architecture.py` 和 `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`。未提交时用 Development 模式检查恢复格式。运行 `python -Xutf8 -B ci/check_architecture.py --scope all --json` 及 `python -Xutf8 -B -m unittest discover -s tests/architecture`。契约与实验命令见领取记录。数据库实验须有本机 PostgreSQL 16 容器镜像，无跳过替代。产品阶段另列双后端和宿主验收命令。

冻结还须执行 `python -Xutf8 -B -m unittest discover -s tests/contract/group -v`、`pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` 及隔离 PostgreSQL 16 下设置 `DB_TEST_ENABLE=1` 的 `python3 -B -m unittest discover -s tests/database -v`。

# Evidence

[领取与核验](../../progress/evidence/LOOP1-PLUGIN-LIFE-001/intake.md) · [决定原提案](../../progress/evidence/LOOP1-PLUGIN-LIFE-001/proposal.md)

[冻结验证](../../progress/evidence/LOOP1-PLUGIN-LIFE-001/freeze/verification.md) 记录了命令及失败重测。群契约 47 项、PostgreSQL 16.14 迁移 21 项通过，架构测试 104 项中通过 103 项，平台跳过 1 项。锁释放后仍可写，真实宿主排空与产品未验收。

# Handoff

分支 `task/LOOP1-PLUGIN-LIFE-001`，已附加工作树 `H:/.codex/worktrees/u/IM-platform`。最近已验收且同步的主线为 `f8cdcfb81099e8121e47086766680efdd6cb7c5e`。/root 负责协调及冻结，/root/life_fix_resume 已修复领取实验及记录。主目录既有变更归原所有者。S4 OPEN，迁移 0007 仅在隔离库验证，未实施产品。

原候选 `89d62e6e2af5834db29dd12b421c759b5fe8ca31` 常规 PASS、错误专项 FAIL。冻结候选 `b30f67a0a4d0eccc7426fef910682175ae8c8055` 常规 FAIL，未进入专项。/root/life_freeze_sqlfix 已修复固定快照下终态仍可追加步骤的问题。修复后最终候选的全新常规审查、另一全新错误专项、精确提交托管 CI、受保护合入、实际 main 验证与主目录同步均待执行。隔离替身与真实容器的本地复测均退出 0，命令和结果见[领取与核验](../../progress/evidence/LOOP1-PLUGIN-LIFE-001/intake.md)。

审查与集成收据位于 `C:/Users/21441/.codex/visualizations/2026/12/19/01a28dcd-157d-7123-be97-5095fd26053a/`。以候选完整 40 位提交号替换 `<sha>`，依次核对 `regular-<sha>.json`、`error-<sha>.json`、`integration-<sha>.json`。只有报告所列提交与候选相同才可采用。

# Next Action

在干净提交上执行 Acceptance，交全新常规审查人核实整个冻结候选。通过后再由另一全新审查人执行错误专项。双审均通过才可推送并核实托管 CI、受保护合入、实际主线与安全同步。
