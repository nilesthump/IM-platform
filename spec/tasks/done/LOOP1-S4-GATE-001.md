---
task_id: LOOP1-S4-GATE-001
title: S4 插件平台阶段验收
status: done
owner: /root
stage: S4
gate: S4
---

# Goal

依据冻结架构 §15、§20 和附录 A，在已同步的 PR140 产品树上逐项核实插件平台证据，给出可恢复的 S4 判定。

# Inputs

- spec/architecture/README.md → spec/architecture/baseline.md，校验正文与历史 PDF。读 §2.3、§3、§6.1、§8–§15、§20、附录 A/B，ADR-0004、0005、0006、0009、0014–0022。
- AGENTS.md、research/README.md、spec/governance/ 下 minimality.md、execution-boundaries.md、independent-review.md、technology-selection.md、error-handling.md。
- spec/domain/sync-plugin.md、spec/invariants/sync-plugin.md、spec/acceptance/s0-sync-plugin.md、spec/acceptance/client-gui.md。核对 contracts/ 下 plugin-api、http、database（至 0008）、errors、websocket 及 fixtures。
- 下列六张已完成任务卡、各自的集成及实测证据、spec/progress/checkpoints/2026-12-21-fix-product.md 及 PR140 收尾收据。

# Technology Authorization

只使用现有 Git、Python 和 PowerShell 核验资料。无运行时、技术选型或依赖变动。

# Dependencies

- LOOP1-S4-ARCH-001
- LOOP1-PLUGIN-REG-001
- LOOP1-PLUGIN-WASM-001
- LOOP1-PLUGIN-UI-001
- LOOP1-PLUGIN-LIFE-001
- LOOP1-PLUGIN-FIX-001

# Allowed Paths

- spec/tasks/backlog/LOOP1-S4-GATE-001.md
- spec/tasks/ready/LOOP1-S4-GATE-001.md
- spec/tasks/active/LOOP1-S4-GATE-001.md
- spec/tasks/review/LOOP1-S4-GATE-001.md
- spec/tasks/done/LOOP1-S4-GATE-001.md
- spec/progress/current.md
- spec/progress/evidence/LOOP1-S4-GATE-001/evaluation.md
- spec/progress/evidence/LOOP1-S4-GATE-001/acceptance.md
- spec/progress/checkpoints/2026-12-22-s4-gate.md

# Error Handling Review

每次提交 CI 前由两名不同的全新审查人依次核查常规内容和错误处理。按完整 SHA、分支、范围、干净检出、独立身份、命令、退出码、耗时、逐文件哈希与职责记录发现。核实生产改动和保留捕获范围，禁止把未知结果、缺失证据、失败或跳过写成成功。失败交新修复人，最终 SHA 重新双审。

# Acceptance

1. 核实六项完成状态、来源、主线祖先关系及 PR140 收尾。确认无未审产品差异。
2. 对照 Registry 不可变性、Wasm 权限与限额、三端隔离、生命周期、失败回退及历史读取。核实四个样包在两 profile 和真实三端的输入、修订、加载、执行、纯 UI 零后端及独立视觉审批。保留已知限制和历史失败。
3. 双审后按精确提交核实推送、PR 及受保护合入后的实际主线 CI，核对作业和步骤。安全同步至 H:/IM-platform 后完成独立阶段判定。仅在全部成立时记录 PASS 与恢复点。收尾本身也须双审、托管核验、集成与同步。

# Forbidden

不得修改产品、CI、架构、公共契约、旧任务或既有证据。不得以本地检查替代独立验收，不激活 S5。

# Minimality

复用原始验收及实测清单，按条件建立索引。无新增测试框架或复制截图。

# Verification

恢复入口为 `tools/verify-loop1-ctrl-002.ps1`。在干净提交执行 `python -Xutf8 -B tools/verify_frozen_architecture.py`、`pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` 与 `python -Xutf8 -B ci/check_architecture.py --scope all --json`。修改期间使用 Development。阶段基线执行 `python -Xutf8 -B -m unittest discover -s tests/architecture`。独立核对收据摘要、原始输入与实际变更。

# Evidence

[阶段核验](../../progress/evidence/LOOP1-S4-GATE-001/evaluation.md) · [双审、托管、同步与独立判定](../../progress/evidence/LOOP1-S4-GATE-001/acceptance.md) · [恢复点](../../progress/checkpoints/2026-12-22-s4-gate.md)

# Handoff

[PR141](https://github.com/nilesthump/IM-platform/pull/141) 候选 `15491b1b6632f1e6cd2acce9fdf8feafaca58387` 由 /root/regular1549 与 /root/error1549 依次独立审查通过。实际主线 `f2b71811f3cfd7f67cc844bd4abdcd57cf2c3155` 已验收并安全同步至 H:/IM-platform。/root/gate141 在同步后独立判定 S4 PASS。

分支 `task/LOOP1-S4-GATE-001`，工作树 `H:/.codex/worktrees/u/IM-platform`。上面的实际主线是最近已验收的恢复提交。冻结、架构和恢复 Acceptance 在干净工作树退出 0。架构测试 103 通过，Windows 跳过 1 项。首次推送的 Java 存储超限检查读到 timeout，同提交完整复跑通过，首轮中断原因未确定。Poll 为固定午餐选项、真实计票。断网、超时和空 502 仅做受控验证。Java 曾出现 Echo 已提交、执行结果未确认，保留在途领取以防重复。早期异常回包及 TLS 错误根因未确定，同版复跑通过。ADR-0004 的好友授权拒绝仍延期。

本次只发布状态、验收记录与恢复点，归 /root。原有 783 条本地路径仍归原所有者。无新增架构决定。收尾候选的常规审查与专项均待按自身提交核实。

# Next Action

先核对 PR141 之后的收尾提交。在 `C:/Users/21441/.codex/visualizations/2026/12/22/01a29b56-e935-7d10-9fdf-f25366f58de0/` 按收尾候选完整 SHA 读取 `regular-<sha>.json`、`error-<sha>.json`、`integration-<sha>.json`，按合入提交核对同步收据。缺项则从常规审查、不同审查人的错误专项、托管推送与 PR、受保护合入、实际主线、同步和独立复核中首个未完成步骤恢复。核实收尾后，§20 的下一项是 S5 的 `LOOP1-COMPAT-001`，须先按模板建卡并核实输入。本轮未激活 S5。
