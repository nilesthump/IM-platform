---
task_id: LOOP1-PLUGIN-UI-001
title: 三端插件 UI 宿主与受限群会话呈现
status: active
owner: /root
stage: S4
gate: S4
---

# Goal

Web、Desktop 和 Android 宿主应能在授权区域内呈现声明式 UI 和已审查的自定义 Render Bundle。当前获准进行新版群会话插槽与授权契约的准备，以及三端隔离原型验证。产品接入须待有关决定与机器契约分别获得独立验收。

# Inputs

通过 `spec/architecture/README.md`、`spec/architecture/baseline.md` 校验单一规范正文及历史 PDF。适用 §2.1–2.3、§3、§6.1、§6.5、§8.1–8.2、§10 SRC-01 至 SRC-07、§11、§12 和 §20。已接受的 ADR-0005、0006、0009、0011、0012、0015 和 0016 界定客户端技术、界面、设备能力、偏好和插件制品责任。

业务依据为 `spec/domain/sync-plugin.md`、`spec/invariants/sync-plugin.md`、`spec/acceptance/s0-sync-plugin.md` 和 `spec/acceptance/client-gui.md`。执行 `spec/governance/minimality.md`、`spec/governance/execution-boundaries.md`、`spec/governance/independent-review.md`、`spec/governance/technology-selection.md` 与 `spec/governance/error-handling.md`。

既有契约为 `contracts/plugin-api/v1.schema.json`、`contracts/plugin-api/policy-v1.json`、`contracts/plugin-api/registry-v2.schema.json`、`contracts/plugin-api/registry-policy-v2.json`、`contracts/http/registry.openapi.json`、`contracts/fixtures/registry/golden.json`、`contracts/fixtures/sync-plugin/golden.json` 和 `contracts/database/migrations/0003_plugin_registry.up.sql`。人工决定及设计书来源见 [领取记录](../../progress/evidence/LOOP1-PLUGIN-UI-001/intake.md)。

# Technology Authorization

沿用 §6.1、§8.2 与上述 ADR。Web、Desktop 的宿主层继续用 TypeScript，Desktop 保留 Tauri，Android 继续使用 Kotlin 和 Jetpack Compose。原型仅评估本次获准的三端隔离方案，不向产品引入新运行时、网络库、原生接口或持久化能力。

# Dependencies

LOOP1-PLUGIN-REG-001 done，LOOP1-CLIENT-GUI-001 done，LOOP1-S2-GATE-001 done。WASM 已于 PR123 完成收尾。§20 规定 UI 依赖 Registry 与客户端宿主，LIFE 在两种宿主之后。

# Allowed Paths

- spec/tasks/active/LOOP1-PLUGIN-UI-001.md
- spec/progress/current.md
- spec/progress/evidence/LOOP1-PLUGIN-UI-001/intake.md
- spec/progress/evidence/LOOP1-PLUGIN-UI-001/pr123-main-audit.json
- spec/progress/evidence/LOOP1-PLUGIN-UI-001/prototype/**

原型目录只容纳可复验的试验源码、测试输入、契约建议及原始结果。公开契约、迁移、架构冻结和产品文件均不在本切片写入范围。

# Error Handling Review

声明式或自定义包的已知拒绝须记录实际原因。仅在旧版本仍获授权且与当前配置兼容时才恢复它；否则回到默认界面，历史消息保留 fallback TEXT。内部错误和原型测试失败须显式失败。每个保留的捕获或回退应说明故障、依据和实际恢复。最终候选先由未参与实现或修复的常规审查人检查，再由另一位全新审查人逐文件做错误处理专项；两份报告均绑定同一 SHA。

# Acceptance

1. 当前切片给出新版群会话插槽和对应权限的最小契约建议及兼容向量。区分注册声明、审核、用户同意和逐次实际授权。旧包、旧签名和七个旧插槽保持原义，旧宿主能保持默认呈现。明确需要的增量存储变更、保留旧引用和回退条件。
2. 在真实浏览器、Windows 桌面宿主及 Android Studio 模拟器分别以原生测试手段验证同一场景：授权呈现，撤回后回到宿主默认界面或文本回退。各自记录来源身份、授权调用、拒绝非授权来源或空间、撤权以及隔离宿主敏感接口的实测证据。记下具体版本、命令、结果与未执行项。Web 的插件选择只驻内存。不可用某一端成功推定另一端结果。
3. 产品阶段需要来自 Registry 已准入的实际制品、端侧复验、同区域单个呈现、显式默认优先、同群修订与本机结果分别记录、撤权与历史回退，以及纯 UI 包无后端加载、执行、订阅、后台任务的证据。显著视觉变化按 client-gui 做真实设备或模拟器截图审批。S4 Gate、生命周期和正式样包验收另行进行。
4. 最终交付需常规独立 Review 检查实际职责、依赖、最小性与兼容，另一全新错误专项通过后才提交托管 CI；核对适用作业、受保护合入、实际 main 验收和主目录安全同步。当前尚无 UI 候选的双审或 CI PASS。

# Forbidden

不改已发布的 v1、Registry 2.0、历史迁移、签名、既有 ACK 和权限语义。不把原型当作产品或以试验格式签发真实授权。不扩大 Web 存储、不放开宿主凭据、顶层导航、原生接口、任意网络或跨空间访问。基础 IM、生命周期及 S4 Gate 不在当前切片内。

# Minimality

沿用 Registry 的包签名、摘要、CSP 和既有声明式 View 语法，仅为不受七个旧插槽表达的会话区域准备新版本。原型使用同一呈现与撤回场景比较三端宿主隔离；不建立通用插件框架。

# Verification

在干净工作树运行 `tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` 和 `python -Xutf8 -B tools/verify_frozen_architecture.py`。领取变更在提交前以 Development 模式复核队列，原型完成后按实际路径运行 `python -Xutf8 -B ci/check_architecture.py --scope all --json`、`python -Xutf8 -B contracts/plugin-api/verify.py` 和 `node contracts/plugin-api/verify-registry.mjs` 及三端真实宿主验证。未运行项目单列。

# Evidence

[领取依据与用户原话](../../progress/evidence/LOOP1-PLUGIN-UI-001/intake.md)、[PR123 已同步收据](../../progress/evidence/LOOP1-PLUGIN-UI-001/pr123-main-audit.json)、[三端原型结果及复验入口](../../progress/evidence/LOOP1-PLUGIN-UI-001/prototype/report.md)和[待审契约建议](../../progress/evidence/LOOP1-PLUGIN-UI-001/prototype/contract-proposal.md)分别记录来源、实测范围和待决定的边界。

# Handoff

分支 `task/LOOP1-PLUGIN-UI-001`，分配根 `H:/.codex/worktrees/u/IM-platform`。最后已验收并同步的基线为 PR123 的 `1b90b9e058d802053f30bf642d9687873d3a5532`。领取记录归 /root/ui_intake_writer，原型归各端实验者，/root/evidence_author 汇总本切片，/root 负责双审及集成。无产品、公开契约、迁移或冻结规范改动。

提交本记录时，原型候选尚待两项独立审查和适用 CI。恢复时以精确候选 SHA 查阅本机 `C:/Users/21441/.codex/visualizations/2026/12/10/01a260e1-0433-72c3-a9c2-c94f5a730251/release/` 下的 `regular-<sha>.json`、`error-<sha>.json` 和 `integration-<sha>.json`，核对是否覆盖该提交及实际 main。实验或本地检查成功不代替上述验收。

# Next Action

对提交的准备切片安排独立常规审查，再由另一位独立审查人进行错误处理专项。两项通过后提交该 SHA 的托管 CI，并按受保护流程合入、核验实际 main 和安全同步。向 Human / Architect 提交三端测量和新版插槽、权限与兼容提案；只有对应决定与机器契约独立冻结后，才进入正式产品实现。S4 Gate 保持 OPEN。
