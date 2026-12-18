---
task_id: LOOP1-PLUGIN-UI-001
title: 三端插件 UI 宿主与受限群会话呈现
status: active
owner: /root
stage: S4
gate: S4
---

# Goal

Web、Desktop 和 Android 宿主应能在授权区域呈现声明式 UI 和获准的自定义 Render Bundle。本轮落实 PR130 后获批的三项决定。先冻结 Windows 直接依赖边界、Web 独立来源受限读取及历史 PLUGIN 兼容投影，独立验收后再接入各端产品。

# Inputs

通过 `spec/architecture/README.md`、`spec/architecture/baseline.md` 校验单一规范正文及历史 PDF。适用 §2.1–2.3、§3、§6.1、§6.5、§8.1–8.2、§10 SRC-01 至 SRC-07、§11、§12 和 §20。已接受的 ADR-0005、0006、0009、0011、0012、0015 和 0016 界定客户端技术、界面、设备能力、偏好和插件制品责任。

业务依据为 `spec/domain/sync-plugin.md`、`spec/invariants/sync-plugin.md`、`spec/acceptance/s0-sync-plugin.md` 和 `spec/acceptance/client-gui.md`。执行 `spec/governance/minimality.md`、`spec/governance/execution-boundaries.md`、`spec/governance/independent-review.md`、`spec/governance/technology-selection.md` 与 `spec/governance/error-handling.md`。

当前接入须读取 `contracts/plugin-api/registry-v2.1.schema.json`、`contracts/plugin-api/registry-policy-v2.1.json`、`contracts/fixtures/registry/surface-v2.1.json`，以及 `contracts/database/migrations/0005_registry_2_1.up.sql` 和配套回退脚本。既有契约为 `contracts/plugin-api/v1.schema.json`、`contracts/plugin-api/policy-v1.json`、`contracts/plugin-api/registry-v2.schema.json`、`contracts/plugin-api/registry-policy-v2.json`、`contracts/http/registry.openapi.json`、`contracts/fixtures/registry/golden.json`、`contracts/fixtures/sync-plugin/golden.json` 和 `contracts/database/migrations/0003_plugin_registry.up.sql`。人工决定及设计书来源见[领取记录](../../progress/evidence/LOOP1-PLUGIN-UI-001/intake.md)。当前冻结依据为[Human 批准](../../progress/evidence/LOOP1-PLUGIN-UI-001/freeze/human-approval.md)和 [ADR-0019](../../architecture/decisions/ADR-0019-conversation-surface.md)。

当前输入还包括 [Human 决定与范围](../../progress/evidence/LOOP1-PLUGIN-UI-001/presentation/approval.md)、[草案](../../progress/evidence/LOOP1-PLUGIN-UI-001/registry21/presentation-contract-draft.md)、`contracts/http/group.openapi.json`、`contracts/errors/http-errors.schema.json`、`contracts/plugin-api/instance-grants-v2.schema.json`、`contracts/websocket/sync-v1.schema.json`、`contracts/database/README.md` 及当前有序迁移 0001 至 0006。产品权威为 `contracts/http/presentation.openapi.json`、`contracts/fixtures/group/presentation.json`、`contracts/database/migrations/0006_group_presentation.up.sql` 及配套回退脚本。群会话呈现遵循 §8.1、§8.2 及 ADR-0019。

补充输入为 [PR130 实测和三项问题](../../progress/evidence/LOOP1-PLUGIN-UI-001/host/preflight.md)、§4.3、§9.4、§11.5、ADR-0008、`contracts/http/sync.openapi.json` 以及 `contracts/http/verify-group.py`。以 PR130 为兼容基线，不从端侧代码推导公共协议。

# Technology Authorization

本阶段仅冻结已批准的独立 WebView2 直接绑定范围并更新守卫，未启用新依赖。先通过独立验收，再按 §6.1、§8.2、§10 和 ADR-0019 接入实际设备。

# Dependencies

PR127 实际 main `8c07061f7a073aa7418f9a4f9705e1c63ac7593f` 已通过独立双审、托管 CI、受保护合入和安全同步。[主线收据](../../progress/evidence/LOOP1-PLUGIN-UI-001/presentation-core/pr127-main-audit.json)

PR128 已完成[双后端产品验收与同步](../../progress/evidence/LOOP1-PLUGIN-UI-001/presentation-core/pr128-main-audit.json)，本轮在相同 HTTPS 入口验证。

[PR129 制品与同修订撤权验收](../../progress/evidence/LOOP1-PLUGIN-UI-001/host/pr129-main-audit.json)确认已安全同步至 `597759fc13589aa32964ab6731b5073dd7987f38`。

[PR130 双审、主线验收与同步](../../progress/evidence/LOOP1-PLUGIN-UI-001/host-freeze/pr130-main-audit.json)确认 `5a4ade7b23806b43134b8e212b7425e1194706a4` 已同步。

# Allowed Paths

- spec/tasks/active/LOOP1-PLUGIN-UI-001.md
- spec/progress/current.md
- spec/progress/checkpoints/2026-12-18-ui-delivery.md
- spec/progress/evidence/LOOP1-PLUGIN-UI-001/host-freeze/**
- spec/architecture/README.md
- spec/architecture/baseline.md
- spec/architecture/frozen-architecture.md
- spec/architecture/decisions/ADR-0020-surface-delivery-and-history.md
- tools/verify_frozen_architecture.py
- ci/check_architecture.py
- tests/architecture/test_client_technology.py
- tests/architecture/test_frozen_architecture.py
- contracts/http/plugin-history.openapi.json
- contracts/http/render.openapi.json
- contracts/fixtures/sync-plugin/history.json
- contracts/fixtures/registry/render.json
- tests/contract/group/test_plugin_history.py
- tests/contract/group/test_render.py

本轮变更限于 Human 批准的三项前置决定、机读契约、兼容向量、相关守卫和验收证据。旧版本契约和迁移保持原样，产品接入须在冻结验收后另列实际路径。

# GUI 验收矩阵

本阶段不改界面。后续界面接入需在修改前列明入口文件。Web 在真实浏览器、Desktop 在 Windows Tauri、Mobile 在 Android Studio 模拟器，从 Chat 打开受控群。逐端截图记录默认、已授权、撤权、显式默认、重连和异常，覆盖 Cold AI、Warm Creative、受影响的极值布局。保留历史消息与发送栏，脚本须独立验证隔离和释放。原始截图、SHA/构建和重现清单、Architect 决定在 `spec/progress/evidence/LOOP1-PLUGIN-UI-001/host/gui/<平台>/<候选>/`。不以本轮预检代替运行截图、独立审批或 S4 验收。

# Error Handling Review

声明式或自定义包的已知拒绝须记录实际原因。仅在旧版本仍获授权且与当前配置兼容时才恢复它；否则回到默认界面，历史消息保留 fallback TEXT。内部错误和原型测试失败须显式失败。每个保留的捕获或回退应说明故障、依据和实际恢复。最终候选先由未参与实现或修复的常规审查人检查，再由另一位全新审查人逐文件做错误处理专项；两份报告均绑定同一 SHA。

# Acceptance

1. PR124 准备切片给出新版群会话插槽和对应权限的最小契约建议及兼容向量。区分注册声明、审核、用户同意和逐次实际授权。旧包、旧签名和七个旧插槽保持原义，旧宿主能保持默认呈现。明确需要的增量存储变更、保留旧引用和回退条件。
2. 在真实浏览器、Windows 桌面宿主及 Android Studio 模拟器分别以原生测试手段验证同一场景：授权呈现，撤回后回到宿主默认界面或文本回退。各自记录来源身份、授权调用、拒绝非授权来源或空间、撤权以及隔离宿主敏感接口的实测证据。记下具体版本、命令、结果与未执行项。Web 的插件选择只驻内存。不可用某一端成功推定另一端结果。
3. 产品阶段需要来自 Registry 已准入的实际制品、端侧复验、同区域单个呈现、显式默认优先、同群修订与本机结果分别记录、撤权与历史回退，以及纯 UI 包无后端加载、执行、订阅、后台任务的证据。显著视觉变化按 client-gui 做真实设备或模拟器截图审批。S4 Gate、生命周期和正式样包验收另行进行。
4. PR125 冻结切片独立核验 §6.1 与 §8.1–8.2 的获批边界和 ADR-0019 来源，单独验证 Registry 2.1 的有效与拒绝样例、实例授权、既有两个 HTTPS 操作的分派、新旧签名及读写兼容。用 PostgreSQL 16 实际验证升级、旧行保留、有新格式引用时拒绝回退及无新行时恢复旧约束。
5. 最终交付需常规独立 Review 检查实际职责、依赖、最小性与兼容，另一全新错误专项通过后才提交托管 CI；核对适用作业、受保护合入、实际 main 验收和主目录安全同步。最终候选的两项独立审查与托管验收须绑定同一最终提交。
6. 在 Go 和 Java 的实际 HTTPS 入口检验三类 2.1 包、签名与回执、不可变版本冲突、成员资格和用途、原始内容读取、停写后的重放与 2.0 新登记，验证混合版本备份恢复。PR126 记录了两项操作的草案。
7. 新操作只接受群主选择已安装的确定版本或恢复默认。校验会话、群角色、当前成员与实际授权、最小投影、权限撤销、过时修订、同输入回执、异输入冲突、无变化重试和通知收件人。验证 0005 有数据时升级、清空选择后修订保留、旧行不变、回执不可变、存在配置或回执时拒绝有损回退。真实双后端并发、提交故障与通知验收属于冻结后的产品接入。
8. 在两端真实 HTTPS 入口验证版本和用途绑定、同修订撤权、资格隔离、角色与会话、并发更新及回执重放、事务故障与全部有效成员的 Sync 和 Outbox。
9. 逐一选择声明式、自定义包。按当前群快照的版本、用途和摘要获取已登记的签名包。撤销一名成员的取包资格后，原 URL 应返回 403，同修订只向该成员返回空呈现。单独撤回实例呈现权后，已有取包资格不能使呈现生效。

10. 读取同一契约向量。按本端资格复核确定包哈希、签名、文件及资源、清单、API、插槽、权限、CSP 和入口。声明式只输出有界文字结构。自定义只校验，不在宿主执行。测试空选择、篡改、同修订撤权、旧结果和缺少系统验签能力时的实际拒绝。

11. 核对两项 Windows 直接依赖的版本、平台、职责和绕过拒绝。验证 Web 按次、按原始资源摘要读取与撤权，禁止宿主凭据、公开 URL 授权及 CSP 放宽。验证历史 PLUGIN 文本兼容、原始引用和真实读取资格，覆盖旧端连续分页、无权限、无效数据与旧签名。不开放 WSS PLUGIN 投递或业务调用。

# Forbidden

不改已发布的 v1、Registry 2.0、历史迁移、签名、既有 ACK 和权限语义。不把原型当作产品或以试验格式签发真实授权。不扩大 Web 存储、不放开宿主凭据、顶层导航、原生接口、任意网络或跨空间访问。基础 IM、生命周期及 S4 Gate 不在当前切片内。

# Minimality

每群一份配置，按操作者、群和请求保留原始回执。配置中的用途来自实例实际授权。事件复用 Sync v1。现有七个插槽及 Web 仅内存选择遵守原边界。

# Verification

运行 `python -Xutf8 -B tools/verify_frozen_architecture.py`、`python -Xutf8 -B ci/check_architecture.py --scope all --json`、`python -Xutf8 -B -m unittest discover -s tests/architecture`、`node contracts/plugin-api/verify-registry.mjs`、`python -Xutf8 -B contracts/http/verify-group.py`、`python -Xutf8 -B -m unittest discover -s tests/contract/group`、`tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`。

# Evidence

[原型](../../progress/evidence/LOOP1-PLUGIN-UI-001/prototype/report.md) · [Registry 2.1 冻结](../../progress/evidence/LOOP1-PLUGIN-UI-001/freeze/verification.md) · [双后端接入](../../progress/evidence/LOOP1-PLUGIN-UI-001/registry21/acceptance.md) · [本轮批准](../../progress/evidence/LOOP1-PLUGIN-UI-001/presentation/approval.md)

[三项批准与本地验收](../../progress/evidence/LOOP1-PLUGIN-UI-001/host-freeze/verification.md) · [ADR-0020](../../architecture/decisions/ADR-0020-surface-delivery-and-history.md)

# Handoff

分支 `task/LOOP1-PLUGIN-UI-001`，工作树 `H:/.codex/worktrees/u/IM-platform`。上个稳定点为已接受的 PR130 实际 main `5a4ade7b23806b43134b8e212b7425e1194706a4`。/root 协调整合，主目录原有变动保持原所有权。PR130 常规与错误专项均通过，双后端 HTTPS 各 20 项通过，Android 37 仅完成 DEX，未完成整机 APK，随后独立补验见下方记录。任务 active，S4 OPEN。

候选 `2c5685c8` 未推送。首次常规审查通过，错误处理专项复现了架构守卫错误分类与浏览器探针误判。/root/delivery_fix 在 `9538394c02926b696883819398083dcc09258583` 修复。修复后架构 103 项通过、1 项平台跳过，契约 42 项与 Sync 单测 4 项通过。最终提交须重新双审。

另行复验 PR130 原 APK。新建两台 Android 37 模拟器并使用三键导航，每台两次应用内验签均通过。启动早期有图形进程崩溃记录，运行中稳定。尚无真实三端界面验收。

# Next Action

按本阶段最终 SHA 在 `C:/Users/21441/.codex/visualizations/2026/12/18/01a286e8-2ed9-7971-9103-2a5f9a259615/freeze/release/` 核验 regular-<sha>.json、error-<sha>.json 和 integration-<sha>.json。先常规独立审查，再由另一新审查人完成错误专项。两项通过后才可推送。核实候选 push、PR、受保护合入、实际 main 的适用作业与步骤及主目录安全同步。缺失时先完成缺失环节。

继续同一任务。冻结正式接受后，在任务中逐项列出双后端和三端接入路径，再实施历史读取、受限资源交付、实际界面及隔离验证。产品接入、三端截图审批与 S4 验收尚未完成。
