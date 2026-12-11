---
task_id: LOOP1-PLUGIN-UI-001
title: 三端插件 UI 宿主与受限群会话呈现
status: active
owner: /root
stage: S4
gate: S4
---

# Goal

Web、Desktop 和 Android 宿主应能在授权区域内呈现声明式 UI 和已审查的自定义 Render Bundle。当前切片正式冻结群会话插槽、配对权限、兼容格式与宿主隔离边界。产品接入取决于架构与机器契约两项验收。

# Inputs

通过 `spec/architecture/README.md`、`spec/architecture/baseline.md` 校验单一规范正文及历史 PDF。适用 §2.1–2.3、§3、§6.1、§6.5、§8.1–8.2、§10 SRC-01 至 SRC-07、§11、§12 和 §20。已接受的 ADR-0005、0006、0009、0011、0012、0015 和 0016 界定客户端技术、界面、设备能力、偏好和插件制品责任。

业务依据为 `spec/domain/sync-plugin.md`、`spec/invariants/sync-plugin.md`、`spec/acceptance/s0-sync-plugin.md` 和 `spec/acceptance/client-gui.md`。执行 `spec/governance/minimality.md`、`spec/governance/execution-boundaries.md`、`spec/governance/independent-review.md`、`spec/governance/technology-selection.md` 与 `spec/governance/error-handling.md`。

既有契约为 `contracts/plugin-api/v1.schema.json`、`contracts/plugin-api/policy-v1.json`、`contracts/plugin-api/registry-v2.schema.json`、`contracts/plugin-api/registry-policy-v2.json`、`contracts/http/registry.openapi.json`、`contracts/fixtures/registry/golden.json`、`contracts/fixtures/sync-plugin/golden.json` 和 `contracts/database/migrations/0003_plugin_registry.up.sql`。人工决定及设计书来源见[领取记录](../../progress/evidence/LOOP1-PLUGIN-UI-001/intake.md)。当前冻结依据为[Human 批准](../../progress/evidence/LOOP1-PLUGIN-UI-001/freeze/human-approval.md)和 [ADR-0019](../../architecture/decisions/ADR-0019-conversation-surface.md)。

# Technology Authorization

Human 批准 §6.1、§8.1–8.2 的 ADR-0019 修订候选。Windows 的 Tauri/TypeScript 宿主使用独立 WebView2 控件执行自定义呈现。Android 的 Kotlin/Compose 宿主使用受限系统 WebView。Web 采用独立来源的 sandbox iframe，插件选择仅驻内存。技术边界与原型观测见[决定](../../architecture/decisions/ADR-0019-conversation-surface.md)。

# Dependencies

Registry、WASM 与三端客户端宿主已验收。PR124 实际 main `6ccfc4259d50b675119969c671aff9917605b813` 通过独立验收并安全同步。架构裁决与版本兼容依据见[用户批准](../../progress/evidence/LOOP1-PLUGIN-UI-001/freeze/human-approval.md)和[独立集成收据](../../progress/evidence/LOOP1-PLUGIN-UI-001/freeze/pr124-main-audit.json)。

# Allowed Paths

- spec/tasks/active/LOOP1-PLUGIN-UI-001.md
- spec/progress/current.md
- spec/progress/checkpoints/2026-12-12-ui-surface.md
- spec/progress/evidence/LOOP1-PLUGIN-UI-001/freeze/human-approval.md
- spec/progress/evidence/LOOP1-PLUGIN-UI-001/freeze/pr124-main-audit.json
- spec/progress/evidence/LOOP1-PLUGIN-UI-001/freeze/verification.md
- spec/architecture/README.md
- spec/architecture/baseline.md
- spec/architecture/frozen-architecture.md
- spec/architecture/decisions/ADR-0019-conversation-surface.md
- contracts/plugin-api/registry-v2.1.schema.json
- contracts/plugin-api/registry-policy-v2.1.json
- contracts/plugin-api/instance-grants-v2.schema.json
- contracts/plugin-api/verify-registry.mjs
- contracts/fixtures/registry/surface-v2.1.json
- contracts/http/registry.openapi.json
- contracts/database/migrations/0005_registry_2_1.up.sql
- contracts/database/migrations/0005_registry_2_1.down.sql
- contracts/database/README.md
- spec/progress/evidence/LOOP1-PLUGIN-UI-001/freeze/pg16-migration.json
- contracts/database/migrate.py
- tests/database/test_migrations.py
- tools/verify_frozen_architecture.py
- tests/architecture/test_frozen_architecture.py
- tests/e2e/go_tls_messaging.py
- tests/infrastructure/smoke.ps1
- tests/contract/group/test_verification_failures.py

本次授权以 PR124 完成时的主线为基线。ADR、规范正文和索引记录获批决定。契约目录承载新版格式、兼容样例与增量迁移。架构校验核对批准来源的字节摘要。数据库与既有验收测试覆盖迁移语义和完整迁移清单。

# Error Handling Review

声明式或自定义包的已知拒绝须记录实际原因。仅在旧版本仍获授权且与当前配置兼容时才恢复它；否则回到默认界面，历史消息保留 fallback TEXT。内部错误和原型测试失败须显式失败。每个保留的捕获或回退应说明故障、依据和实际恢复。最终候选先由未参与实现或修复的常规审查人检查，再由另一位全新审查人逐文件做错误处理专项；两份报告均绑定同一 SHA。

# Acceptance

1. PR124 准备切片给出新版群会话插槽和对应权限的最小契约建议及兼容向量。区分注册声明、审核、用户同意和逐次实际授权。旧包、旧签名和七个旧插槽保持原义，旧宿主能保持默认呈现。明确需要的增量存储变更、保留旧引用和回退条件。
2. 在真实浏览器、Windows 桌面宿主及 Android Studio 模拟器分别以原生测试手段验证同一场景：授权呈现，撤回后回到宿主默认界面或文本回退。各自记录来源身份、授权调用、拒绝非授权来源或空间、撤权以及隔离宿主敏感接口的实测证据。记下具体版本、命令、结果与未执行项。Web 的插件选择只驻内存。不可用某一端成功推定另一端结果。
3. 产品阶段需要来自 Registry 已准入的实际制品、端侧复验、同区域单个呈现、显式默认优先、同群修订与本机结果分别记录、撤权与历史回退，以及纯 UI 包无后端加载、执行、订阅、后台任务的证据。显著视觉变化按 client-gui 做真实设备或模拟器截图审批。S4 Gate、生命周期和正式样包验收另行进行。
4. 本切片独立核验 §6.1 与 §8.1–8.2 的获批边界和 ADR-0019 来源，单独验证 Registry 2.1 的有效与拒绝样例、实例授权、既有两个 HTTPS 操作的分派、新旧签名及读写兼容。用 PostgreSQL 16 实际验证升级、旧行保留、有新格式引用时拒绝回退及无新行时恢复旧约束。
5. 最终交付需常规独立 Review 检查实际职责、依赖、最小性与兼容，另一全新错误专项通过后才提交托管 CI；核对适用作业、受保护合入、实际 main 验收和主目录安全同步。冻结候选的两项独立审查与托管验收须绑定同一最终提交。

# Forbidden

不改已发布的 v1、Registry 2.0、历史迁移、签名、既有 ACK 和权限语义。不把原型当作产品或以试验格式签发真实授权。不扩大 Web 存储、不放开宿主凭据、顶层导航、原生接口、任意网络或跨空间访问。基础 IM、生命周期及 S4 Gate 不在当前切片内。

# Minimality

新版沿用原有签名、获取资格、声明式组件和两个 HTTPS 操作。0005 只扩展制品格式约束。七个原插槽照旧执行。

# Verification

运行 `tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`、`python -Xutf8 -B tools/verify_frozen_architecture.py`、`python -Xutf8 -B ci/check_architecture.py --scope all --json`、`python -Xutf8 -B contracts/plugin-api/verify.py`、`node contracts/plugin-api/verify-registry.mjs` 及真实 PostgreSQL 16 上启用 DB_TEST_ENABLE 的 `python -Xutf8 -B -m unittest discover -s tests/database -v`。结果按架构与契约分别记录。

# Evidence

[领取依据与用户原话](../../progress/evidence/LOOP1-PLUGIN-UI-001/intake.md)、[PR123 已同步收据](../../progress/evidence/LOOP1-PLUGIN-UI-001/pr123-main-audit.json)、[三端原型结果及复验入口](../../progress/evidence/LOOP1-PLUGIN-UI-001/prototype/report.md)和[待审契约建议](../../progress/evidence/LOOP1-PLUGIN-UI-001/prototype/contract-proposal.md)分别记录来源、实测范围和待决定的边界。

[正式冻结验证](../../progress/evidence/LOOP1-PLUGIN-UI-001/freeze/verification.md)区分架构、机读契约与数据库的实测结果。

# Handoff

分支 `task/LOOP1-PLUGIN-UI-001`，分配根 `H:/.codex/worktrees/u/IM-platform`。PR124 的准备候选、实际 main 和同步已接受。[PR124 独立收据](../../progress/evidence/LOOP1-PLUGIN-UI-001/freeze/pr124-main-audit.json)。本次正式冻结由 /root/freeze_author 汇集，/root 负责独立审查、托管 CI、受保护合入和实际 main 验收与安全同步。首次常规审查对 `537527ada41af73add40cbb4a788c6520181eeb6` 判定架构 PASS、机器契约 FAIL。/root/fix_registry_reader 修正读取验证器，并以两种格式的普通成员授权和发布者绑定撤销向量复验。原始收据与复现见[冻结核验记录](../../progress/evidence/LOOP1-PLUGIN-UI-001/freeze/verification.md)。修复候选的全新常规及错误专项均待执行。最后已知良好提交为 `6ccfc4259d50b675119969c671aff9917605b813`。

# Next Action

在干净的最终冻结候选上依次做全新的常规与错误处理专项审查。两项通过后核验候选、PR、实际 main 的托管 CI 和受保护集成及同步。恢复时在本机 `C:/Users/21441/.codex/visualizations/2026/12/10/01a260e1-0433-72c3-a9c2-c94f5a730251/release/` 按冻结候选 SHA 查阅 `regular-<sha>.json`、`error-<sha>.json` 与 `integration-<sha>.json`。S4 Gate 保持 OPEN。
