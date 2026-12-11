---
task_id: LOOP1-PLUGIN-UI-001
title: 三端插件 UI 宿主与受限群会话呈现
status: active
owner: /root
stage: S4
gate: S4
---

# Goal

Web、Desktop 和 Android 宿主应能在授权区域呈现声明式 UI 和获准的自定义 Render Bundle。当前切片在两种 Core profile 实现 Registry 2.1 登记、回执与按资格读取，准备群会话呈现快照及管理员按修订更新共享配置的两项公开操作。

# Inputs

通过 `spec/architecture/README.md`、`spec/architecture/baseline.md` 校验单一规范正文及历史 PDF。适用 §2.1–2.3、§3、§6.1、§6.5、§8.1–8.2、§10 SRC-01 至 SRC-07、§11、§12 和 §20。已接受的 ADR-0005、0006、0009、0011、0012、0015 和 0016 界定客户端技术、界面、设备能力、偏好和插件制品责任。

业务依据为 `spec/domain/sync-plugin.md`、`spec/invariants/sync-plugin.md`、`spec/acceptance/s0-sync-plugin.md` 和 `spec/acceptance/client-gui.md`。执行 `spec/governance/minimality.md`、`spec/governance/execution-boundaries.md`、`spec/governance/independent-review.md`、`spec/governance/technology-selection.md` 与 `spec/governance/error-handling.md`。

当前接入须读取 `contracts/plugin-api/registry-v2.1.schema.json`、`contracts/plugin-api/registry-policy-v2.1.json`、`contracts/fixtures/registry/surface-v2.1.json`，以及 `contracts/database/migrations/0005_registry_2_1.up.sql` 和配套回退脚本。既有契约为 `contracts/plugin-api/v1.schema.json`、`contracts/plugin-api/policy-v1.json`、`contracts/plugin-api/registry-v2.schema.json`、`contracts/plugin-api/registry-policy-v2.json`、`contracts/http/registry.openapi.json`、`contracts/fixtures/registry/golden.json`、`contracts/fixtures/sync-plugin/golden.json` 和 `contracts/database/migrations/0003_plugin_registry.up.sql`。人工决定及设计书来源见[领取记录](../../progress/evidence/LOOP1-PLUGIN-UI-001/intake.md)。当前冻结依据为[Human 批准](../../progress/evidence/LOOP1-PLUGIN-UI-001/freeze/human-approval.md)和 [ADR-0019](../../architecture/decisions/ADR-0019-conversation-surface.md)。

# Technology Authorization

Go 与 Java Core 沿用已接受的 PostgreSQL、文件卷、签名库和各自的 Schema 校验。Windows 的 Tauri/TypeScript 宿主使用独立 WebView2 控件，Android 的 Kotlin/Compose 宿主使用受限系统 WebView，Web 使用独立来源的 sandbox iframe 且插件选择仅驻内存，依据为 ADR-0019。

# Dependencies

PR125 的实际 main `4a282a3f61aa29586bc597e61c1e5c62c72d3f6e` 已通过托管 CI 并同步。ADR-0019、Registry 2.1、宿主 API 1.1 与增量迁移 0005 均已接受。见[主线收据](../../progress/evidence/LOOP1-PLUGIN-UI-001/registry21/pr125-main-audit.json)。

# Allowed Paths

- spec/tasks/active/LOOP1-PLUGIN-UI-001.md
- spec/progress/current.md
- spec/progress/checkpoints/2026-12-12-ui-registry21.md
- spec/progress/evidence/LOOP1-PLUGIN-UI-001/registry21/**
- backend/go/core/registry.go
- backend/go/core/registry_package.go
- backend/go/core/registry_test.go
- backend/java/core/registry/Registry.java
- backend/java/core/registry/RegistryPackage.java
- deploy/compose.yaml
- deploy/README.md
- tests/e2e/go_tls_messaging.py
- tests/e2e/registry_tls.py
- tests/e2e/registry_sign.mjs

上述 `allowed_paths` 按 SRC-01 至 SRC-07 限定源文件归属和依赖方向。本次工作覆盖 Core 既有 Registry 入口、Compose 版本写入开关及双后端验收。会话呈现快照和按预期修订更新的接口草案保存在任务证据目录。

# Error Handling Review

声明式或自定义包的已知拒绝须记录实际原因。仅在旧版本仍获授权且与当前配置兼容时才恢复它；否则回到默认界面，历史消息保留 fallback TEXT。内部错误和原型测试失败须显式失败。每个保留的捕获或回退应说明故障、依据和实际恢复。最终候选先由未参与实现或修复的常规审查人检查，再由另一位全新审查人逐文件做错误处理专项；两份报告均绑定同一 SHA。

# Acceptance

1. PR124 准备切片给出新版群会话插槽和对应权限的最小契约建议及兼容向量。区分注册声明、审核、用户同意和逐次实际授权。旧包、旧签名和七个旧插槽保持原义，旧宿主能保持默认呈现。明确需要的增量存储变更、保留旧引用和回退条件。
2. 在真实浏览器、Windows 桌面宿主及 Android Studio 模拟器分别以原生测试手段验证同一场景：授权呈现，撤回后回到宿主默认界面或文本回退。各自记录来源身份、授权调用、拒绝非授权来源或空间、撤权以及隔离宿主敏感接口的实测证据。记下具体版本、命令、结果与未执行项。Web 的插件选择只驻内存。不可用某一端成功推定另一端结果。
3. 产品阶段需要来自 Registry 已准入的实际制品、端侧复验、同区域单个呈现、显式默认优先、同群修订与本机结果分别记录、撤权与历史回退，以及纯 UI 包无后端加载、执行、订阅、后台任务的证据。显著视觉变化按 client-gui 做真实设备或模拟器截图审批。S4 Gate、生命周期和正式样包验收另行进行。
4. PR125 冻结切片独立核验 §6.1 与 §8.1–8.2 的获批边界和 ADR-0019 来源，单独验证 Registry 2.1 的有效与拒绝样例、实例授权、既有两个 HTTPS 操作的分派、新旧签名及读写兼容。用 PostgreSQL 16 实际验证升级、旧行保留、有新格式引用时拒绝回退及无新行时恢复旧约束。
5. 最终交付需常规独立 Review 检查实际职责、依赖、最小性与兼容，另一全新错误专项通过后才提交托管 CI；核对适用作业、受保护合入、实际 main 验收和主目录安全同步。产品候选的两项独立审查与托管验收须绑定同一最终提交。
6. 在 Go 和 Java 的实际 HTTPS 入口检验三类 2.1 包、签名与回执、不可变版本冲突、成员资格和用途、原始内容读取、停写后的重放与 2.0 新登记，验证混合版本备份恢复。两项拟议操作的输入、授权、并发及失败恢复以草案保存。

# Forbidden

不改已发布的 v1、Registry 2.0、历史迁移、签名、既有 ACK 和权限语义。不把原型当作产品或以试验格式签发真实授权。不扩大 Web 存储、不放开宿主凭据、顶层导航、原生接口、任意网络或跨空间访问。基础 IM、生命周期及 S4 Gate 不在当前切片内。

# Minimality

两种格式读取对应已冻结的 Schema，共用签名与制品规则、登记事务与资格判断。每个格式使用独立的写入配置。

# Verification

运行 `tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`、`python -Xutf8 -B tools/verify_frozen_architecture.py`、`python -Xutf8 -B ci/check_architecture.py --scope all --json`、`python -Xutf8 -B contracts/plugin-api/verify.py`、`node contracts/plugin-api/verify-registry.mjs` 及真实 PostgreSQL 16 上启用 DB_TEST_ENABLE 的 `python -Xutf8 -B -m unittest discover -s tests/database -v`。另行执行 `go -C backend/go test ./...` 和 `python -Xutf8 -B tests/e2e/parity.py`。后者包括 PostgreSQL 和 A01 跨端恢复。证据见[本切片实测记录](../../progress/evidence/LOOP1-PLUGIN-UI-001/registry21/acceptance.md)。

# Evidence

[领取依据与用户原话](../../progress/evidence/LOOP1-PLUGIN-UI-001/intake.md)、[PR123 已同步收据](../../progress/evidence/LOOP1-PLUGIN-UI-001/pr123-main-audit.json)、[三端原型结果及复验入口](../../progress/evidence/LOOP1-PLUGIN-UI-001/prototype/report.md)和[待审契约建议](../../progress/evidence/LOOP1-PLUGIN-UI-001/prototype/contract-proposal.md)分别记录来源、实测范围和待决定的边界。

[正式冻结验证](../../progress/evidence/LOOP1-PLUGIN-UI-001/freeze/verification.md)区分架构、机读契约与数据库的实测结果。

# Handoff

PR125 已验收并同步，最近已知通过的主线为 `4a282a3f61aa29586bc597e61c1e5c62c72d3f6e`。任务分支 `task/LOOP1-PLUGIN-UI-001`，工作树 `H:/.codex/worktrees/u/IM-platform`，产品与双端黑盒测试提交 `cb5d5e8a03544387c0293ce99f9272531e7ba9f2`。[本切片验收](../../progress/evidence/LOOP1-PLUGIN-UI-001/registry21/acceptance.md)记录实测与两项待裁决操作。[恢复点](../../progress/checkpoints/2026-12-12-ui-registry21.md)给出最终 SHA 与外部审查、集成收据的查找方式。候选 `35f24cb8` 的常规审查发现，恢复脚本未能识别 current.md 中的验证命令、结果、证据路径和最新检查点。修复由 /root/fix_product_handoff 负责。以修复后的 SHA 查询新的两项独立审查及集成收据，/root 协调整合，S4 OPEN。[原候选审查收据](C:/Users/21441/.codex/visualizations/2026/12/10/01a260e1-0433-72c3-a9c2-c94f5a730251/release/regular-35f24cb8e194123f909a683f450c1030fa0d3b7a.json)。

# Next Action

对包含证据的最终候选依次安排独立常规 Review、另一位全新审查者的错误专项、适用托管 CI、受保护合入、实际 main 核验及主目录安全同步。随后裁决两项拟议操作，再继续三端产品与 S4 验收。
