---
task_id: LOOP1-PLUGIN-UI-001
title: 三端插件 UI 宿主与受限群会话呈现
status: active
owner: /root
stage: S4
gate: S4
---

# Goal

Web、Desktop 和 Android 宿主应能在授权区域呈现声明式 UI 和获准的自定义 Render Bundle。本轮按已接受的 ADR-0020 接入 Go 和 Java 的历史文本连续页、确定消息只读查询、Web 逐次授权与逐文件受限读取。以双后端的真实 HTTPS 验证和实际浏览器交付作为本阶段证据。三端 Chat 接入及界面审批仍需在同一任务完成。

# Inputs

通过 `spec/architecture/README.md`、`spec/architecture/baseline.md` 校验单一规范正文及历史 PDF。适用 §2.1–2.3、§3、§6.1、§6.5、§8.1–8.2、§10 SRC-01 至 SRC-07、§11、§12 和 §20。已接受的 ADR-0005、0006、0009、0011、0012、0015 和 0016 界定客户端技术、界面、设备能力、偏好和插件制品责任。

业务依据为 `spec/domain/sync-plugin.md`、`spec/invariants/sync-plugin.md`、`spec/acceptance/s0-sync-plugin.md` 和 `spec/acceptance/client-gui.md`。执行 `spec/governance/minimality.md`、`spec/governance/execution-boundaries.md`、`spec/governance/independent-review.md`、`spec/governance/technology-selection.md` 与 `spec/governance/error-handling.md`。

当前接入须读取 `contracts/plugin-api/registry-v2.1.schema.json`、`contracts/plugin-api/registry-policy-v2.1.json`、`contracts/fixtures/registry/surface-v2.1.json`，以及 `contracts/database/migrations/0005_registry_2_1.up.sql` 和配套回退脚本。既有契约为 `contracts/plugin-api/v1.schema.json`、`contracts/plugin-api/policy-v1.json`、`contracts/plugin-api/registry-v2.schema.json`、`contracts/plugin-api/registry-policy-v2.json`、`contracts/http/registry.openapi.json`、`contracts/fixtures/registry/golden.json`、`contracts/fixtures/sync-plugin/golden.json` 和 `contracts/database/migrations/0003_plugin_registry.up.sql`。人工决定及设计书来源见[领取记录](../../progress/evidence/LOOP1-PLUGIN-UI-001/intake.md)。当前冻结依据为[Human 批准](../../progress/evidence/LOOP1-PLUGIN-UI-001/freeze/human-approval.md)和 [ADR-0019](../../architecture/decisions/ADR-0019-conversation-surface.md)。

当前输入还包括 [Human 决定与范围](../../progress/evidence/LOOP1-PLUGIN-UI-001/presentation/approval.md)、[草案](../../progress/evidence/LOOP1-PLUGIN-UI-001/registry21/presentation-contract-draft.md)、`contracts/http/group.openapi.json`、`contracts/errors/http-errors.schema.json`、`contracts/plugin-api/instance-grants-v2.schema.json`、`contracts/websocket/sync-v1.schema.json`、`contracts/database/README.md` 及当前有序迁移 0001 至 0006。产品权威为 `contracts/http/presentation.openapi.json`、`contracts/fixtures/group/presentation.json`、`contracts/database/migrations/0006_group_presentation.up.sql` 及配套回退脚本。群会话呈现遵循 §8.1、§8.2 及 ADR-0019。

补充输入为 [PR130 实测和三项问题](../../progress/evidence/LOOP1-PLUGIN-UI-001/host/preflight.md)、§4.3、§9.4、§11.5、ADR-0008、`contracts/http/sync.openapi.json` 以及 `contracts/http/verify-group.py`。以 PR130 为兼容基线，不从端侧代码推导公共协议。

[PR131 三项批准](../../progress/evidence/LOOP1-PLUGIN-UI-001/host-freeze/human-approval.md)和 [ADR-0020](../../architecture/decisions/ADR-0020-surface-delivery-and-history.md) 的规范已独立接受。按 `contracts/http/plugin-history.openapi.json`、`contracts/http/render.openapi.json`、`contracts/fixtures/sync-plugin/history.json`、`contracts/fixtures/registry/render.json`、[修正后的可行性验证](../../progress/evidence/LOOP1-PLUGIN-UI-001/host-freeze/probe/fix.md) 验收。平台和传输仍遵守已接受的 ADR-0013、ADR-0014 与 §3.1。无需扩展公共契约。

# Technology Authorization

client_language: TypeScript

§3、§6.1、§8.2、§10、§11 和 ADR-0020。沿用两端既有栈、标准库、PostgreSQL、现有 TLS 反代与 Web TypeScript。固定引导逻辑限 Web 受控来源，不引入新的服务、依赖、存储、WSS 类型或宿主接口。

# Dependencies

PR127 实际 main `8c07061f7a073aa7418f9a4f9705e1c63ac7593f` 已通过独立双审、托管 CI、受保护合入和安全同步。[主线收据](../../progress/evidence/LOOP1-PLUGIN-UI-001/presentation-core/pr127-main-audit.json)

PR128 已完成[双后端产品验收与同步](../../progress/evidence/LOOP1-PLUGIN-UI-001/presentation-core/pr128-main-audit.json)，本轮在相同 HTTPS 入口验证。

[PR129 制品与同修订撤权验收](../../progress/evidence/LOOP1-PLUGIN-UI-001/host/pr129-main-audit.json)确认已安全同步至 `597759fc13589aa32964ab6731b5073dd7987f38`。

[PR130 双审、主线验收与同步](../../progress/evidence/LOOP1-PLUGIN-UI-001/host-freeze/pr130-main-audit.json)确认 `5a4ade7b23806b43134b8e212b7425e1194706a4` 已同步。

[PR131 双审、主线验收与同步](../../progress/evidence/LOOP1-PLUGIN-UI-001/delivery/pr131-main-audit.json)确认 `a242a1d6b890f9d45751ee554a3c84ba2d733dd4` 已同步，三项前置生效。

# Allowed Paths

- spec/tasks/active/LOOP1-PLUGIN-UI-001.md
- spec/progress/current.md
- spec/progress/checkpoints/2026-12-19-ui-delivery-core.md
- spec/progress/evidence/LOOP1-PLUGIN-UI-001/delivery/**
- backend/go/core/http.go
- backend/go/core/sync.go
- backend/go/core/plugin_history.go
- backend/go/core/presentation.go
- backend/go/core/registry.go
- backend/go/core/render.go
- backend/go/gateway/http.go
- backend/java/core/auth/CoreAuth.java
- backend/java/core/im/Sync.java
- backend/java/core/im/PluginHistory.java
- backend/java/core/im/Presentation.java
- backend/java/core/im/SurfaceDelivery.java
- backend/java/core/registry/Registry.java
- backend/java/gateway/auth/Gateway.java
- deploy/Caddyfile
- deploy/compose.yaml
- clients/web/src/plugin/bootstrap.ts
- tests/e2e/go_tls_messaging.py
- tests/e2e/plugin_history_tls.py
- tests/e2e/render_tls.py
- tests/e2e/registry_sign.mjs

本轮 `allowed_paths` 限定可改动的文件，仍须遵守 SRC-01 至 SRC-07。Core 负责历史行、会话、成员和实例授权、受限读取状态及原始内容验证。Gateway 只负责路由和必要请求响应头。TLS 反代负责独立站点分流与拒绝非许可路径。Web 仅负责固定框架启动逻辑，交付给双后端同一份不可变脚本。测试只使用隔离环境和受控数据。本阶段不改变 Chat 的视觉表现，不把测试工具作为实际客户端。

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

12. Go 与 Java 分别经 TLS 验证私聊、群聊混合历史、旧版本与不透明历史值、撤权、跨会话、分页与坏行拒绝。验证独立站点隔离、固定引导、真实 Registry 2.1 原字节、授权和撤销、并发消费、同修订失权、过期、账户切换、错来源及内容损坏。真实浏览器验证原 CSP、独立临时证明、已签名经典脚本与资源、宿主隔离和拒绝重放。保持现有发送、WSS、ACK、Wasm 查询、Sync 与纯 UI 零后台执行边界。

# Forbidden

不改已发布的 v1、Registry 2.0、历史迁移、签名、既有 ACK 和权限语义。不把原型当作产品或以试验格式签发真实授权。不扩大 Web 存储、不放开宿主凭据、顶层导航、原生接口、任意网络或跨空间访问。基础 IM、生命周期及 S4 Gate 不在当前切片内。

# Minimality

每群一份配置，按操作者、群和请求保留原始回执。配置中的用途来自实例实际授权。事件复用 Sync v1。现有七个插槽及 Web 仅内存选择遵守原边界。

# Verification

运行 `python -Xutf8 -B tests/e2e/parity.py`、`python -Xutf8 -B tools/verify_sync_transport.py`、`python -Xutf8 -B contracts/websocket/verify.py`、`python -Xutf8 -B tests/clients/web/verify.py`、`python -Xutf8 -B tools/verify_frozen_architecture.py`、`python -Xutf8 -B ci/check_architecture.py --scope all --json`、`python -Xutf8 -B -m unittest discover -s tests/architecture`、`node contracts/plugin-api/verify-registry.mjs`、`python -Xutf8 -B contracts/http/verify-group.py`、`python -Xutf8 -B -m unittest discover -s tests/contract/group`、`tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`。

# Evidence

[原型](../../progress/evidence/LOOP1-PLUGIN-UI-001/prototype/report.md) · [Registry 2.1 冻结](../../progress/evidence/LOOP1-PLUGIN-UI-001/freeze/verification.md) · [双后端接入](../../progress/evidence/LOOP1-PLUGIN-UI-001/registry21/acceptance.md) · [本轮批准](../../progress/evidence/LOOP1-PLUGIN-UI-001/presentation/approval.md)

[三项批准与本地验收](../../progress/evidence/LOOP1-PLUGIN-UI-001/host-freeze/verification.md) · [ADR-0020](../../architecture/decisions/ADR-0020-surface-delivery-and-history.md)

[双端真实 HTTPS、Edge 159 与失败复查](../../progress/evidence/LOOP1-PLUGIN-UI-001/delivery/verification.md)

# Handoff

分支 `task/LOOP1-PLUGIN-UI-001`，工作树 `H:/.codex/worktrees/u/IM-platform`。PR131 候选 `9b0502e8839e7c5ee410bb1cbcdd5af6cea77eab` 修复首次专项发现的问题，/root/delivery_regular 和 /root/delivery_error 已按最终提交分别审查通过。托管 push 第 2 次、PR 第 1 次、实际 main 第 2 次均通过，主目录安全同步到 `a242a1d6b890f9d45751ee554a3c84ba2d733dd4`，保留 782 个本地路径与原有索引。上次 PR130 的原 APK 在 Android 37 模拟器四次验签通过，图形服务启动时仍有故障记录。产品尚待接入，本任务 active，S4 OPEN。/root 协调整合，主目录未提交工作归原所有者。

本轮本地产品 `87492c50427fd942879e7abba21ea6d6389fe89c` 在同一工作树完成。首次架构卡片标记和拒绝文案差异已修复，双端 parity、实际 Edge、全量架构和恢复检查通过，运行命令、耗时、跳过与风险见验证记录。当前切片候选的常规审查和独立错误专项以同一最终提交的外部收据为准，缺失即未通过，合入前禁止据本地结果推送。三端 Chat、端侧隔离、同修订实时撤回、真实界面及独立 Architect 验收均待完成。

首次常规独立审查 4193da9e FAIL，未推送。/root/reads_fix 在 `bc2151306decb898dffe5735c560dbcdde3e035d` 修复 R1 畸形查询和 R2 非规范路由，双端 TLS 和 Edge 全部重跑。沿用已同步的 PR131 恢复点。新提交须重新取得独立常规与错误专项 PASS。

第二轮常规独立审查 2c1382af FAIL，未推送。/root/reads_transport_fix 在 `dd378f822eb78d08ab04dedfaa7d991b214e871e` 修复 R3 和 R4 的两层断链缓存问题，双端 TLS 和 Edge 全部重跑。沿用已同步的 PR131 恢复点。新提交须重新取得独立常规与错误专项 PASS。

第三轮 dded5657 常规 PASS，错误专项 FAIL，未推送。旧 Edge 记录不能证明重放返回 403 或排除晚到异常。/root/edge_fix 在 `586246c01c52dd3ec9353f9ab4b35a287bf5d5db` 修复 E1 至 E3 并复验。最终候选须重新双审。运行和证据更正详见验证记录。

# Next Action

按本阶段最终 SHA 在 `C:/Users/21441/.codex/visualizations/2026/12/18/01a286e8-2ed9-7971-9103-2a5f9a259615/delivery/release/` 核验 regular-<sha>.json、error-<sha>.json 和 integration-<sha>.json。先常规独立审查，再由另一新审查人完成错误专项。两项通过后才可推送。核实候选 push、PR、受保护合入、实际 main 的适用作业与步骤及主目录安全同步。缺失时先完成缺失环节。

完成本阶段收据链后继续同一任务。按 ADR-0019 和 ADR-0020 在任务卡列明客户端入口、SDK、原生实现、测试和 GUI 证据路径，再接入 Web、Desktop、Android Chat 和截图审批。
