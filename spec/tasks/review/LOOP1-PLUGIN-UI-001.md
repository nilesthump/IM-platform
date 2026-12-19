---
task_id: LOOP1-PLUGIN-UI-001
title: 三端插件 UI 宿主与受限群会话呈现
status: review
owner: /root
stage: S4
gate: S4
---

# Goal

Web、Desktop 和 Android 宿主应能在授权区域呈现声明式 UI 和获准的自定义 Render Bundle。本轮在三端真实 Chat 接入已接受的 ADR-0019、ADR-0020 和双后端服务，按当前会话和账号授权隔离展示、复核与释放，保留原有消息、历史与发送行为。三端分别进行界面与隔离验收。

# Inputs

通过 `spec/architecture/README.md`、`spec/architecture/baseline.md` 校验单一规范正文及历史 PDF。适用 §2.1–2.3、§3、§6.1、§6.5、§8.1–8.2、§10 SRC-01 至 SRC-07、§11、§12 和 §20。已接受的 ADR-0005、0006、0009、0011、0012、0015 和 0016 界定客户端技术、界面、设备能力、偏好和插件制品责任。

业务依据为 `spec/domain/sync-plugin.md`、`spec/invariants/sync-plugin.md`、`spec/acceptance/s0-sync-plugin.md` 和 `spec/acceptance/client-gui.md`。执行 `spec/governance/minimality.md`、`spec/governance/execution-boundaries.md`、`spec/governance/independent-review.md`、`spec/governance/technology-selection.md` 与 `spec/governance/error-handling.md`。

当前接入须读取 `contracts/plugin-api/registry-v2.1.schema.json`、`contracts/plugin-api/registry-policy-v2.1.json`、`contracts/fixtures/registry/surface-v2.1.json`，以及 `contracts/database/migrations/0005_registry_2_1.up.sql` 和配套回退脚本。既有契约为 `contracts/plugin-api/v1.schema.json`、`contracts/plugin-api/policy-v1.json`、`contracts/plugin-api/registry-v2.schema.json`、`contracts/plugin-api/registry-policy-v2.json`、`contracts/http/registry.openapi.json`、`contracts/fixtures/registry/golden.json`、`contracts/fixtures/sync-plugin/golden.json` 和 `contracts/database/migrations/0003_plugin_registry.up.sql`。人工决定及设计书来源见[领取记录](../../progress/evidence/LOOP1-PLUGIN-UI-001/intake.md)。当前冻结依据为[Human 批准](../../progress/evidence/LOOP1-PLUGIN-UI-001/freeze/human-approval.md)和 [ADR-0019](../../architecture/decisions/ADR-0019-conversation-surface.md)。

当前输入还包括 [Human 决定与范围](../../progress/evidence/LOOP1-PLUGIN-UI-001/presentation/approval.md)、[草案](../../progress/evidence/LOOP1-PLUGIN-UI-001/registry21/presentation-contract-draft.md)、`contracts/http/group.openapi.json`、`contracts/errors/http-errors.schema.json`、`contracts/plugin-api/instance-grants-v2.schema.json`、`contracts/websocket/sync-v1.schema.json`、`contracts/database/README.md` 及当前有序迁移 0001 至 0006。产品权威为 `contracts/http/presentation.openapi.json`、`contracts/fixtures/group/presentation.json`、`contracts/database/migrations/0006_group_presentation.up.sql` 及配套回退脚本。群会话呈现遵循 §8.1、§8.2 及 ADR-0019。

补充输入为 [PR130 实测和三项问题](../../progress/evidence/LOOP1-PLUGIN-UI-001/host/preflight.md)、§4.3、§9.4、§11.5、ADR-0008、`contracts/http/sync.openapi.json` 以及 `contracts/http/verify-group.py`。以 PR130 为兼容基线，不从端侧代码推导公共协议。

[PR131 三项批准](../../progress/evidence/LOOP1-PLUGIN-UI-001/host-freeze/human-approval.md)和 [ADR-0020](../../architecture/decisions/ADR-0020-surface-delivery-and-history.md) 的规范已独立接受。按 `contracts/http/plugin-history.openapi.json`、`contracts/http/render.openapi.json`、`contracts/fixtures/sync-plugin/history.json`、`contracts/fixtures/registry/render.json`、[修正后的可行性验证](../../progress/evidence/LOOP1-PLUGIN-UI-001/host-freeze/probe/fix.md) 验收。平台和传输仍遵守已接受的 ADR-0013、ADR-0014 与 §3.1。无需扩展公共契约。

补充输入为 `spec/acceptance/group.md`、`spec/acceptance/client-supplement.md`、`spec/architecture/decisions/ADR-0007-client-mvp-task-planning.md` 对应的客户端 MVP 验收决定以及 [双后端实测](../../progress/evidence/LOOP1-PLUGIN-UI-001/delivery/verification.md)。沿用群聊、客户端和本地化治理及其既有视觉基线。

# Technology Authorization

client_language: TypeScript
client_language: Rust
client_language: Kotlin
client_framework: React
client_framework: Tauri
client_framework: Jetpack Compose
client_runtime: Tauri
client_runtime: Android
client_dependency: webview2-com
client_dependency: windows

§2.3、§3、§6.1、§8.2、§10、§11、ADR-0019 和 ADR-0020。Windows 的 `[target.'cfg(windows)'.dependencies]` 只直接声明 `webview2-com = "=0.39.1"` 和 `windows = "=0.62.2"`，特性限已批准的必要子集，职责限独立 WebView2 的创建、隔离、资源拦截和释放。宿主授权和会话仍在 TypeScript。Android 使用现有 Kotlin、Compose 和受限的系统 WebView。Web 和 Desktop 仍为 TypeScript 与 React。测试脚本沿用既有工具。不得引入新的桥、持久化、分发服务、协议、权限或 SDK。

# Dependencies

PR127 实际 main `8c07061f7a073aa7418f9a4f9705e1c63ac7593f` 已通过独立双审、托管 CI、受保护合入和安全同步。[主线收据](../../progress/evidence/LOOP1-PLUGIN-UI-001/presentation-core/pr127-main-audit.json)

PR128 已完成[双后端产品验收与同步](../../progress/evidence/LOOP1-PLUGIN-UI-001/presentation-core/pr128-main-audit.json)，本轮在相同 HTTPS 入口验证。

[PR129 制品与同修订撤权验收](../../progress/evidence/LOOP1-PLUGIN-UI-001/host/pr129-main-audit.json)确认已安全同步至 `597759fc13589aa32964ab6731b5073dd7987f38`。

[PR130 双审、主线验收与同步](../../progress/evidence/LOOP1-PLUGIN-UI-001/host-freeze/pr130-main-audit.json)确认 `5a4ade7b23806b43134b8e212b7425e1194706a4` 已同步。

[PR131 双审、主线验收与同步](../../progress/evidence/LOOP1-PLUGIN-UI-001/delivery/pr131-main-audit.json)确认 `a242a1d6b890f9d45751ee554a3c84ba2d733dd4` 已同步，三项前置生效。

[PR132 双审、主线验收与同步](../../progress/evidence/LOOP1-PLUGIN-UI-001/host/gui/pr132-main-audit.json)确认 `7cf5d32b08cf98c8a4bf899d8df3c8c1a8c9dd5c` 已同步。三端入口可使用已验收的双端读取与历史兼容投影。

# Allowed Paths

- clients/desktop/src-tauri/Cargo.lock
- clients/desktop/src-tauri/Cargo.toml
- clients/desktop/src-tauri/src/desktop_capabilities.rs
- clients/desktop/src-tauri/src/lib.rs
- clients/desktop/src-tauri/src/surface.rs
- clients/desktop/src/application/sync/application.ts
- clients/desktop/src/application/ui/native.ts
- clients/desktop/src/application/ui/surface.ts
- clients/desktop/src/application/ui/workspace.ts
- clients/desktop/src/ui/components/Messages.tsx
- clients/desktop/src/ui/components/Shell.tsx
- clients/desktop/src/ui/components/Surface.tsx
- clients/desktop/src/ui/i18n/en.ts
- clients/desktop/src/ui/i18n/ja-JP.ts
- clients/desktop/src/ui/i18n/zh-CN.ts
- clients/desktop/src/ui/style.css
- clients/mobile/app/src/androidTest/kotlin/im/platform/client/plugin/SurfaceChecks.kt
- clients/mobile/app/src/androidTest/kotlin/im/platform/client/plugin/SurfaceRuntimeInstrumentation.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/plugin/History.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/plugin/Preflight.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/plugin/Surface.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/send/Wire.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/sync/SyncViewModel.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/Auth.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/Workspace.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/WorkspaceViewModel.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/components/Chat.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/components/Messages.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/components/Shell.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/components/Surface.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/components/SurfaceWebView.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/i18n/en.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/i18n/jaJP.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/i18n/zhCN.kt
- clients/shared/plugin-sdk/src/history.ts
- clients/shared/plugin-sdk/src/host.ts
- clients/shared/plugin-sdk/src/preflight.ts
- clients/shared/plugin-sdk/src/surface.ts
- clients/web/src/application/client.ts
- clients/web/src/application/http.ts
- clients/web/src/application/surface.ts
- clients/web/src/plugin/bootstrap.ts
- clients/web/src/plugin/frame.ts
- clients/web/src/ui/components/Messages.tsx
- clients/web/src/ui/components/Shell.tsx
- clients/web/src/ui/components/Surface.tsx
- clients/web/src/ui/i18n/en.ts
- clients/web/src/ui/i18n/ja-JP.ts
- clients/web/src/ui/i18n/zh-CN.ts
- clients/web/src/ui/index.html
- clients/web/src/ui/style.css
- spec/progress/checkpoints/2026-12-19-ui-chat.md
- spec/progress/current.md
- spec/progress/evidence/LOOP1-PLUGIN-UI-001/host/gui/**
- spec/tasks/active/LOOP1-PLUGIN-UI-001.md
- spec/tasks/review/LOOP1-PLUGIN-UI-001.md
- spec/tasks/done/LOOP1-PLUGIN-UI-001.md
- tests/clients/group/desktop.cjs
- tests/clients/group/host.cjs
- tests/clients/group/surface.cjs
- tests/clients/group/surface_fixture.mjs
- tests/clients/group/surface_runtime.py
- tests/clients/group/verify.py
- tests/clients/i18n/verify.mjs
- tests/clients/web/behavior.mjs
- tests/clients/web/surface_browser.mjs
- tests/clients/web/surface_tls.py

Android 的 `send/Wire.kt` 只为历史详情提供有界、严格且可达 Long 上限的序号读取，继续保持呈现投影 16 位上限及已有 WSS 解析、ACK 语义。

三端实现后按 AGENTS.md 必经同一任务的 review 与 done 队列，队列路径只允许原任务卡随状态迁移。

本轮 `allowed_paths` 限活动群的授权区域和已显示消息的只读详情。共享 TypeScript 代码只承担获准的宿主预检、绑定、选择和协议校验。Web、Desktop 分别持有连接、资格刷新、受限容器及界面。移动端以 Kotlin 实现等价行为。复用会话、传输和偏好入口，跨端文案保持词条一致。测试只用临时隔离环境和受控账号。证据中不得保留令牌、口令、用户私有数据或访问凭据。

# GUI 验收矩阵

本轮限定 Chat 及其消息详情。未改变的登录、设置、朋友、托盘、发送重试与其他全客户端画面沿用既有验收，禁止计作本轮新证据。按 `spec/acceptance/client-gui.md` 先于修改声明以下范围。原始截图、清单和决定保存到 `spec/progress/evidence/LOOP1-PLUGIN-UI-001/host/gui/<平台>/<候选>/`。

| 平台 | 真实入口 | 运行环境 |
| --- | --- | --- |
| Web | `clients/web/src/ui/components/Shell.tsx` 的 Chat | 锁定构建、Edge、独立 HTTPS 渲染站点 |
| Desktop | `clients/desktop/src/ui/components/Shell.tsx` 的 Chat | Windows Tauri 正式主窗口及独立 WebView2 |
| Mobile | `clients/mobile/app/src/main/kotlin/im/platform/client/ui/components/Chat.kt` | Android Studio 模拟器真实 APK 和系统 WebView |

三端均从会话列表打开受控群。覆盖默认空选择、加载、声明式、自定义、同修订撤权、显式默认、断线重连和失败。保留消息和发送区。Web 只用本页已有的实时消息；原历史投影通过 Native 的已提交历史行验证。覆盖 Cold AI、Warm Creative、受影响的字号和间距极值。记录任务、候选及构建哈希、版本、设备与窗口、账号夹具标识、复现步骤及原始截图哈希。独立 Architect 审查信息层级、导航、可读性、主题、配置与边界。未通过时在原范围修复并重新取证，保留旧图和决定。批准后实施独立双审、候选及主线精确提交 CI 和安全同步。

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

12. Go 与 Java 分别经 TLS 验证私聊、群聊混合历史、旧版本与不透明历史值、撤权、跨会话、分页与坏行拒绝。验证独立站点隔离、固定引导、真实 Registry 2.1 原字节、授权和撤销、并发消费、同修订失权、过期、账户切换、错来源及内容损坏。真实浏览器验证原 CSP、独立临时证明、已签名经典脚本与资源、宿主隔离和拒绝重放。保持现有发送、WSS、ACK、Wasm 查询、Sync 与纯 UI 零后台执行边界。

13. 三端实际从 Chat 的已授权群读取当前投影，验证声明式、经典入口自定义和拒绝样包。每个区域最多一个活动呈现。只在当前用户、群、用途、版本、摘要和授权均有效时展示。不得向来宾传递宿主凭据、业务状态、通用通信或原生命令。按允许的样式和位图复验原字节，保留原 CSP。Web 使用独立站点、临时证明和一次性端口，Windows 使用独立数据目录的 WebView2，Android 使用受限 WebView。三端独立记录实际隔离和释放。

14. 打开、重连、适用的用户同步提示均复核，无新修订时也要定期复核。显式默认优先。发现撤权、取消、退出、换号、导航、失联、错误和超时均先停调用，释放视图与通道并撤销尚存的读取权。不得由过期请求重开。记录群修订与本机展示结果和原因，保持消息身份、状态、发送及 ACK 与原有历史 TEXT。仅从已显示的已提交消息按需读取原始引用并校验绑定，不依引用执行旧版。Web 不补历史或持久化。纯 UI 无后端加载、执行、订阅和后台任务。

15. 以本阶段三个实际宿主的独立运行和 GUI 矩阵验收。确认真实签名样包、当前资格校验、宿主来源与越界拒绝、撤权与默认恢复、历史连续性。既有群主操作可由受控群主请求驱动。七个旧插槽、安装和生命周期、正式样包、S4 Gate 仍按各自既有任务和权限验收。

16. 固定引导显式处理自身的异步操作，已确认的加载仅代表当前阶段。持续监听可见错误，撤销发生异常的视图。使用真实浏览器观察器独立检查未捕获错误。隔离页面无法观测的来宾内部拒绝须单列能力限制，不扩大宿主接口或声称异步业务成功。

# Forbidden

不改已发布的 v1、Registry 2.0、历史迁移、签名、既有 ACK 和权限语义。不把原型当作产品或以试验格式签发真实授权。不扩大 Web 存储、不放开宿主凭据、顶层导航、原生接口、任意网络或跨空间访问。基础 IM、生命周期及 S4 Gate 不在当前切片内。

# Minimality

每群一份配置，按操作者、群和请求保留原始回执。配置中的用途来自实例实际授权。事件复用 Sync v1。现有七个插槽及 Web 仅内存选择遵守原边界。

# Verification

运行 `python -Xutf8 -B tests/clients/group/verify.py`、`node tests/clients/i18n/verify.mjs`、`python -Xutf8 -B tests/clients/gui/native.py rust check --offline`、`python -Xutf8 -B tests/clients/gui/native.py gradle assembleDebug assembleDebugAndroidTest`、三端真实运行及上述截图矩阵、`python -Xutf8 -B tests/e2e/parity.py`、`python -Xutf8 -B tools/verify_sync_transport.py`、`python -Xutf8 -B contracts/websocket/verify.py`、`python -Xutf8 -B tests/clients/web/verify.py`、`python -Xutf8 -B tools/verify_frozen_architecture.py`、`python -Xutf8 -B ci/check_architecture.py --scope all --json`、`python -Xutf8 -B -m unittest discover -s tests/architecture`、`node contracts/plugin-api/verify-registry.mjs`、`python -Xutf8 -B contracts/http/verify-group.py`、`python -Xutf8 -B -m unittest discover -s tests/contract/group`、`tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`。

# Evidence

[原型](../../progress/evidence/LOOP1-PLUGIN-UI-001/prototype/report.md) · [Registry 2.1 冻结](../../progress/evidence/LOOP1-PLUGIN-UI-001/freeze/verification.md) · [双后端接入](../../progress/evidence/LOOP1-PLUGIN-UI-001/registry21/acceptance.md) · [本轮批准](../../progress/evidence/LOOP1-PLUGIN-UI-001/presentation/approval.md)

[三项批准与本地验收](../../progress/evidence/LOOP1-PLUGIN-UI-001/host-freeze/verification.md) · [ADR-0020](../../architecture/decisions/ADR-0020-surface-delivery-and-history.md)

[双端真实 HTTPS、Edge 159 与失败复查](../../progress/evidence/LOOP1-PLUGIN-UI-001/delivery/verification.md)

# Handoff

分支 `task/LOOP1-PLUGIN-UI-001`，工作树 `H:/.codex/worktrees/u/IM-platform`。PR132 候选 `a51a72e971f06244f040b6b0ac404e15733b7e21` 经 /root/reads_regular4 与 /root/reads_error2 独立双审通过。托管 push 第 2 次、PR 第 1 次及实际 main 第 2 次各 10 项作业、102 步骤均成功，主目录安全同步到 `7cf5d32b08cf98c8a4bf899d8df3c8c1a8c9dd5c`，原 782 个本地路径与索引保留。前两次常规及第三次专项审查的失败、修复和复测见双端实测。首轮 push Wasm 事件超时与实际 main 首轮 Java 网关打包失败均保留，根因未明。协调者运行 R-UI-DELIVERY-1219 因一项只读命令结束事件缺失记为 FAIL，复查命令成功，588 个事件结构验证通过。三端仍待最终验收，任务 review，S4 OPEN。/root 协调整合并分配唯一写权。主目录原有未提交工作归原所有者。

三端已接入当前群快照、独立验签、单区域展示、本机默认、同修订复核、撤权释放和可见消息详情。受控实测与审阅记录见[三端运行](../../progress/evidence/LOOP1-PLUGIN-UI-001/host/gui/verification.md)。Web 源 `5c0df683d3ce0b0e818fdb0d9b77a95030aeed33` 的 14 帧和 Windows 源 `bd76d9fd4066938c32d190db018a234576d3306e` 的 16 帧分别获独立视觉批准。Windows 首次正式包暴露 React 具名导出不兼容，改用原默认导出并重建。Android 源 `55937b58560f01718899fff048a549e0b42dcf7b` 的 15 帧经独立审批。应用和测试包均比对安装后 SHA-256。后续证据与任务状态提交沿用逐平台相同产品字节，见各端原图清单和限制。

本地核验按上表命令执行，原生构建、真实运行、协议、三端词条、双后端与全库架构扫描通过。控制验收及独立双审、托管 CI、实际 main 验证与主目录安全同步待执行。未确认的离线释放和不可见异步错误见证据。

# Next Action

在干净候选上执行控制验收，按最终 SHA 在 `C:/Users/21441/.codex/visualizations/2026/12/18/01a286e8-2ed9-7971-9103-2a5f9a259615/chat/release/` 核对 regular-<sha>.json、error-<sha>.json 和 integration-<sha>.json。先独立常规、后不同新审查人错误专项，同一 SHA 两项通过才推送。核实 push、PR、受保护集成、实际 main 及主目录安全同步。最后按任务队列执行结项，S4 Gate 另行验收。
