---
task_id: LOOP1-PLUGIN-FIX-001
title: Echo、Poll 和两种纯 UI 插件的真实宿主验收
status: active
owner: /root
stage: S4
gate: S4
---

# Goal

按 §9.4、§20 交付 Echo、Poll 和两种纯 UI 样包。冻结已独立验收。先跑通 Go、真实签名样包与协议测试，再接入三端，最后完成 Java 等价行为和双后端验收。S4 Gate 另行判定。

# Inputs

- 先解析 spec/architecture/README.md 与 spec/architecture/baseline.md 并核验正文、历史 PDF。读 §2、§3、§4.3–5、§6.1、§8–14、§20、附录 A/B，ADR-0015 至 ADR-0021 及[本轮批准](../../progress/evidence/LOOP1-PLUGIN-FIX-001/freeze/human-approval.md)。ADR-0022 已由 PR138 接受。
- spec/governance/ 下的 minimality.md、execution-boundaries.md、independent-review.md、technology-selection.md、error-handling.md。核对 §10 SRC-01 到 SRC-07 的真实职责和依赖。
- spec/domain/sync-plugin.md、spec/invariants/sync-plugin.md、spec/acceptance/s0-sync-plugin.md 与 spec/acceptance/client-gui.md。
- contracts/ 下的 plugin-api/ 现行策略与 Schema、database/README.md、迁移 0001–0008 与回退、http/ 下 Registry、群、呈现、资源、历史、生命周期、Poll 和 Sync OpenAPI、errors/http-errors.schema.json、websocket/ 信封和 Sync v1、fixtures/ 下对应的 Registry、群、Sync 与 Wasm 金样。

# Technology Authorization

沿用 §3、§6.1、§8、ADR-0017 至 ADR-0022 的 Go、现有 PostgreSQL 16、消息与受限 Wasm 宿主。真实测试沿用 Python、Node 与既有 CI 的 WABT。签名仅用已有测试键。无新增运行时、通用桥接或产品依赖。

同时沿用 §6.5–6.6、§8、ADR-0005、0006、0009、0011、0012、0015、0016、0019、0020、0022 约束的 TypeScript 和 React、Tauri WebView2、Android Kotlin 和 Jetpack Compose、Android WebView。无新技术选型。读取既有三端宿主、客户端补充验收、三语配置、历史引用和受限制加载契约。

Java 采用 §2.3、§3、§10、§11 中已批准的现有技术和职责，保持同一冻结契约和 fixture，既有 Go 布局不作为 Java 授权依据。新增测试沿用本模块 JUnit。Java 需验证 `mvn -B -f backend/java/pom.xml verify`（构建目录在工作树外）和 `python -Xutf8 -B tests/e2e/parity.py`。

# GUI Matrix

在 Go 和 Java 两个 profile 分别用相同四个签名样包和可复现实验账号，入口为 Chat 群聊会话区和已提交消息的详情。使用实际 Edge 浏览器、Windows Tauri 独立 WebView2、Android Studio 模拟器 API 37 的真实 APK。按 client-gui.md 记录界面、信息层次、主题、字体、间距、语言、视口、运行版本、构建来源、修订、摘要、加载及计数。覆盖 Echo、Poll 接收与投票确认及汇总、纯声明式与纯自定义加载、失权、失败、切换与文本恢复。覆盖 Cold AI 与 Warm Creative、布局受影响处支持的字体与间距极值。未变页面仅引用已批准原图、哈希及理由。留存原始截图、清单、复现步骤及独立 Architect 结论于 spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/，保留失败迭代。

# Dependencies

[LOOP1-PLUGIN-LIFE-001](../done/LOOP1-PLUGIN-LIFE-001.md) 已完成且 PR137 收尾已同步。WASM、UI 和 Registry 已验收。三项决策和机读契约均已独立验收，详情见[冻结集成](../../progress/evidence/LOOP1-PLUGIN-FIX-001/product/freeze-integration.md)。

# Allowed Paths

- spec/tasks/active/LOOP1-PLUGIN-FIX-001.md
- spec/progress/current.md
- spec/progress/checkpoints/2026-12-21-fix-freeze.md
- spec/progress/evidence/LOOP1-PLUGIN-FIX-001/product/freeze-integration.md
- spec/progress/evidence/LOOP1-PLUGIN-FIX-001/product/go.md
- spec/progress/evidence/LOOP1-PLUGIN-FIX-001/product/fixtures.md
- backend/go/gateway/http.go
- backend/go/core/http.go
- backend/go/core/registry.go
- backend/go/core/registry_package.go
- backend/go/core/registry_test.go
- backend/go/core/lifecycle_http.go
- backend/go/core/lifecycle.go
- backend/go/core/lifecycle_recovery.go
- backend/go/core/lifecycle_test.go
- backend/go/core/presentation.go
- backend/go/core/render.go
- backend/go/core/message.go
- backend/go/core/message_test.go
- backend/go/core/outbox.go
- backend/go/core/wasm_bridge.go
- backend/go/core/wasm_dispatch.go
- backend/go/core/wasm_result.go
- backend/go/core/wasm_test.go
- backend/go/core/poll.go
- backend/go/core/poll_http.go
- backend/go/core/poll_test.go
- backend/go/plugin-host/worker.go
- backend/go/plugin-host/worker_test.go
- deploy/compose.yaml
- deploy/Caddyfile
- deploy/verify_registry_volume.py
- plugins/fixtures/echo/echo.wat
- plugins/fixtures/poll/poll.wat
- plugins/fixtures/mailbox.wat
- plugins/fixtures/custom/main.js
- plugins/fixtures/declarative/view.json
- plugins/fixtures/echo/main.js
- plugins/fixtures/poll/main.js
- plugins/fixtures/README.md
- tests/e2e/registry_sign.mjs
- tests/e2e/go_tls_messaging.py
- tests/e2e/fixture_tls.py
- tests/e2e/README.md
- ci/classify.py
- tests/ci/test_classify.py
- clients/desktop/src/application/ui/native.ts
- clients/desktop/src/application/ui/surface.ts
- clients/desktop/src/application/ui/workspace.ts
- clients/desktop/src/ui/components/Messages.tsx
- clients/desktop/src/ui/components/Poll.tsx
- clients/desktop/src/ui/components/Shell.tsx
- clients/desktop/src/ui/components/Surface.tsx
- clients/desktop/src/ui/i18n/en.ts
- clients/desktop/src/ui/i18n/ja-JP.ts
- clients/desktop/src/ui/i18n/zh-CN.ts
- clients/desktop/src/ui/style.css
- clients/mobile/app/build.gradle.kts
- clients/mobile/app/src/androidTest/kotlin/im/platform/client/plugin/SurfaceChecks.kt
- clients/mobile/app/src/androidTest/kotlin/im/platform/client/plugin/SurfaceRuntimeInstrumentation.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/plugin/Poll.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/plugin/Preflight.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/plugin/Surface.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/send/Wire.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/Auth.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/WorkspaceViewModel.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/components/Messages.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/components/Poll.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/components/Shell.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/components/Surface.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/i18n/en.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/i18n/jaJP.kt
- clients/mobile/app/src/main/kotlin/im/platform/client/ui/i18n/zhCN.kt
- clients/shared/plugin-sdk/src/host.ts
- clients/shared/plugin-sdk/src/poll.ts
- clients/shared/plugin-sdk/src/preflight.ts
- clients/shared/plugin-sdk/src/surface.ts
- clients/web/src/application/http.ts
- clients/web/src/application/surface.ts
- clients/web/src/ui/components/Messages.tsx
- clients/web/src/ui/components/Poll.tsx
- clients/web/src/ui/components/Shell.tsx
- clients/web/src/ui/components/Surface.tsx
- clients/web/src/ui/i18n/en.ts
- clients/web/src/ui/i18n/ja-JP.ts
- clients/web/src/ui/i18n/zh-CN.ts
- clients/web/src/ui/style.css
- spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/**
- spec/progress/evidence/LOOP1-PLUGIN-FIX-001/product/clients.md
- tests/clients/group/host.cjs
- tests/clients/group/surface.cjs
- backend/java/gateway/auth/Gateway.java
- backend/java/core/auth/CoreAuth.java
- backend/java/core/registry/Registry.java
- backend/java/core/registry/RegistryPackage.java
- backend/java/core/im/Lifecycle.java
- backend/java/core/im/LifecycleHttp.java
- backend/java/core/im/Presentation.java
- backend/java/core/im/SurfaceDelivery.java
- backend/java/core/im/Messages.java
- backend/java/core/im/WasmBridge.java
- backend/java/core/im/WasmDispatch.java
- backend/java/core/im/WasmResult.java
- backend/java/core/im/Poll.java
- backend/java/core/im/PollHttp.java
- backend/java/plugin-host/WasmWorker.java
- backend/java/tests/im/PollTest.java
- backend/java/tests/im/PollWorkerTest.java
- spec/progress/evidence/LOOP1-PLUGIN-FIX-001/product/java.md
- tests/clients/group/poll_runtime.py
- tests/clients/web/poll_tls.py
- tests/clients/web/poll_browser.mjs
- spec/progress/evidence/LOOP1-PLUGIN-FIX-001/product/gui-verification.md
- spec/tasks/review/LOOP1-PLUGIN-FIX-001.md
- spec/progress/evidence/LOOP1-PLUGIN-FIX-001/product/verification.md

本轮从 PR138 已接受的实际主线开始。以上 allowed_paths 覆盖 Go 参考链路和 Echo、Poll、两种纯 UI 共用实测输入。mailbox.wat 只供两个样包处理受限邮箱。声明式与自定义样包各保留一个三端共用入口。启动页面由隔离宿主提供。Gateway 只路由，Core 负责同版授权、投递、汇总、状态、审计和恢复。Plugin Host 仅检查和传送受限邮箱。部署限现有认证路由、Registry 新版写入开关和制品卷验证。夹具使用现有签名工具与 WABT。CI 分类仅允许为新测试补足触发，禁止改变判定、放宽 TLS 或跳过旧断言。禁止改冻结正文与公共契约。

客户端限于既有 Chat 在线群聊的会话内容区与已提交消息详情。共享层提供 TypeScript 验签、授权绑定、投票和宿主状态逻辑，不导入具体客户端。Web 与 Desktop 的组件、受信传输及三语言文案各在自身模块。Android 自行以 Kotlin 实现同等行为，Wire 仅增加 Poll 文档必需的解析，Gradle 仅纳入测试资产。Desktop workspace.ts 仅在同端点、用户、Session 与 epoch 的令牌刷新时传递内存中待核实的投票身份。只用已批准的隔离、资源释放和逐次授权，不把 UI 授权转为投票授权，不给来宾任何宿主数据通道。仅更新与新版本有关的宿主测试，旧授权、伪造业务包和缺少配对均继续拒绝。

Java 接入限既有受信入口和角色。Gateway 只核对并代理已定义路由，CoreAuth 复核会话并派发给 Core 对应职责。Registry 与群生命周期管理已验证清单和原版本，IM 域完成消息、投票、派发及收据。Plugin Host 只传递已核实的受限事件，不持有投票权威。使用既有 JDK、JDBC、JSON 和 Wasm worker，复用同一签名样包与公共测试，不添加平台特例。

真实验收运行器只在隔离项目创建临时账号、装载本任务样包并记录授权和计数。共用测试只分阶段安装，保留原协议回归的完整行为。Windows 和模拟器脚本及真实图片、清单、批准与失败迭代限本轮 gui/ 对应子目录。不得修改前次证据、用 SQL 伪造消息、安装或投票，不得向仓库写入登录信息、临时密钥或私有日志。每次采集关联产品源提交、运行版本、步骤、主题、字号间距、群与实例修订、签名包摘要、执行结果和截图哈希。

三端截图已采集。只追加本任务视觉决定、历史图索引和产品核验记录。复核最终实现后将本卡从 active 移至 review，保留两端路径以核对真实差异。产品通过双审、精确候选 CI、受保护合入、实际主线验收及安全同步前不得收尾。

# Error Handling Review

每个捕获或回退说明故障、依据和真实处置。未知故障或不变量破坏须失败，审计失败撤销同笔写入，提交未知按原身份核对。每次修复换全新修复人，最终提交由两位不同的全新审查人先后审查常规内容与错误处理。记录独立性、完整 SHA、分支、范围、干净检出、逐文件摘要与职责、发现、命令、时长、退出码和保留理由。两项同提交 PASS 前禁止触发 CI。

# Acceptance

1. 核实 PR137 双审、作业、合入及主线安全同步。核对三次明确批准及前序基线。独立验收冻结切片，验证新旧签名、用途、逐项授权和数据迁移边界。真实 PostgreSQL 验证一人一票、并发、重复、异内容、审计、提交失败及拒绝有损回退。
2. 检查业务消息的发起身份、同版配对、消息与 Outbox 原子提交、WSS 与 Sync v1 同一回退文本、原引用、旧端连续读取及撤权。投票仅由真实用户确认，逐次复核、定向派发、幂等，受限汇总。越权、跨群、重复、失效、回放和伪造输入均须有反例。
3. 产品切片在 Go 与 Java profile 分别经 HTTPS/WSS、真实 Registry、生命周期、受限 worker 验证 Echo 一次回复无回环、Poll 的 PLUGIN、私有状态及真实投票。Web 浏览器、Windows Tauri、Android Studio 模拟器各验证两套后端同一输入，记录群修订、各端版本和加载结果、服务器执行次数。两类纯 UI 的加载、执行、订阅、调度计数均为零，含权限、升级、隔离、失败和恢复负例。
4. 三端 Chat 的呈现、投票、失权与回退真实截图归本任务证据下 gui/，按 client-gui.md 关联构建、环境、主题、步骤、哈希与 Architect 决定。Go 测试不能替代 GUI 实测。各切片复核职责、导入、最小性，完成双审、托管精确提交、受保护合入、实际主线和同步后方可结项。

# Forbidden

不得扩展批准范围、修改旧迁移、改变客户端 TEXT 写入、ACK 或同步游标、重解释旧权限、开放任意来宾通道、以金样或本地结果替代真实验收。

# Minimality

复用现有消息、历史、实例、Wasm 限额、收据、审计和三端隔离。版本化权限用于防止给旧授权增加能力。持久投票身份用于并发和重试去重。无新服务或通用插件读写接口。

# Verification

恢复入口为 `tools/verify-loop1-ctrl-002.ps1`。最低基线为 `python -Xutf8 -B tools/verify_frozen_architecture.py` 与 `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`。未提交时用 Development。执行 `python -Xutf8 -B ci/check_architecture.py --scope all --json`、`python -Xutf8 -B -m unittest discover -s tests/architecture`、`python -Xutf8 -B -m unittest discover -s tests/contract/group -v`、`node contracts/plugin-api/verify-registry.mjs`、`pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` 与隔离 PostgreSQL 16 下 DB_TEST_ENABLE=1 的 `python3 -Xutf8 -B -m unittest discover -s tests/database -v`。平台或环境跳过不计通过。Go 参考链路另须在 backend/go 执行 `go test ./...`，仓库根执行 `python -Xutf8 -B tests/e2e/go_tls_messaging.py --profile go`，须包含真实样包。产品另须 `python -Xutf8 -B tests/e2e/parity.py` 和三端实测。

# Evidence

[领取记录](../../progress/evidence/LOOP1-PLUGIN-FIX-001/intake.md) · [批准原文](../../progress/evidence/LOOP1-PLUGIN-FIX-001/freeze/human-approval.md)

[冻结本地验证](../../progress/evidence/LOOP1-PLUGIN-FIX-001/freeze/verification.md) 记录迁移 0008、复测 55 项群契约、23 项数据库测试、架构检查和一次平台跳过。冻结已同步。

# Handoff

分支 `task/LOOP1-PLUGIN-FIX-001`，已附加工作树 `H:/.codex/worktrees/u/IM-platform`。冻结提交 `62724cba192590756f1b72f896ee5af4947edb93` 同提交常规与错误处理专项均 PASS。PR138 合入后实际主线 `9bf6e7b2302c030b6bb7c77d72ac22abba92525e` 已验收并同步到 H:/IM-platform，保留原分支和 783 个本地路径。 /root 协调本轮产品，主目录既有改动属于原所有者。当前任务 active，S4 OPEN。

Go 产品代码 `1fba3655f375b27762d13a6c11f8bd1f611f194a` 已由 /root/go_reference 本地提交，写权交回 /root。详见 [Go 证据](../../progress/evidence/LOOP1-PLUGIN-FIX-001/product/go.md)。在 backend/go 执行 `go test ./...` 与 `go vet ./...` 退出 0。另在 PostgreSQL 16 验证真实事务及丢失回包，架构检查与恢复退出 0，Windows 有 1 个 POSIX 跳过。Go 代码提交当时尚未实跑真实签名样包和三端，常规审查及独立错误专项均待最终 SHA，产品未推送或同步。

样包提交 `824b8b950502b1097255d5939158ba22faf6172f` 已在 Go 真实 Registry、受限 worker 和 HTTPS/WSS 中验证。[样包证据](../../progress/evidence/LOOP1-PLUGIN-FIX-001/product/fixtures.md)记录签名摘要和调用次数。`python -Xutf8 -B tests/e2e/go_tls_messaging.py --profile go` 退出 0。群契约 55 项、数据库 23 项、CI 分类 21 项通过，Windows 架构测试跳过 1 项。/root/fixture_plan 已本地提交并交回写权。最后已验收同步主线仍为 `9bf6e7b2302c030b6bb7c77d72ac22abba92525e`。三端、Java 和最终候选双审、托管 CI、受保护集成与同步均未完成。

共享 TypeScript、Web、Windows Desktop 和三端九份文案已提交到 `c3e502b1e337deb83db1fb2ce138b7512dc5ff1b`。[客户端记录](../../progress/evidence/LOOP1-PLUGIN-FIX-001/product/clients.md)列出签名样包、故障重试、宿主边界和 GUI 入口。群宿主、Web、i18n、Desktop 原生构建与受控回归、架构和干净恢复均退出 0，Windows 跳过 1 项 POSIX 架构测试。/root/client_mapping 本地提交后写权归 /root。实际主线仍为上述 PR138 同步点，Android 产品、Java、真实 GUI、独立双审及托管集成与同步待办。

Android 业务配对验签、原消息授权、受限视图、宿主确认和原请求重试已提交到 `843698fd6b1ab41eb3c13ac09edf9815ed2770e4`。[客户端记录](../../progress/evidence/LOOP1-PLUGIN-FIX-001/product/clients.md)含 APK 哈希与命令。Gradle assembleDebug、assembleDebugAndroidTest，API 37 的 verifier 与 samples fix、宿主及 i18n、群契约与架构、干净恢复均退出 0。Windows 跳过 1 项架构测试。首轮临时日志清理失败已归档并复测。五份真实样包预检通过，受控投票响应不能替代正式双后端真实 GUI。/root/android_mapping 提交后写权归 /root。最后同步主线仍为 PR138，产品双审、托管验证和同步待办。

Java 产品提交 `a6d2feccde42564e0fe6a7a846a09423c6741df6` 在两个真实 profile 运行 `python -Xutf8 -B tests/e2e/parity.py` 的同一构建与样包，重试后退出 0。Maven verify 共 12 项，群 55 项、隔离 PostgreSQL 23 项、Registry、HTTP、Go 测试与架构、干净恢复通过。Windows 跳过 1 项 POSIX 测试。首次 SRC-04 和 Maven 依赖 TLS 握手失败已保留，见[Java 与双后端记录](../../progress/evidence/LOOP1-PLUGIN-FIX-001/product/java.md)。/root/java_mapping 本地提交后写权归 /root。最后同步主线仍为 PR138，产品最终常规与错误专项均待新候选，未推送、未同步。

[Web 与三端共用运行器](../../progress/evidence/LOOP1-PLUGIN-FIX-001/product/gui-verification.md) 由 /root/host_readiness 提交至 `8d4033ba2c68f3086aeabec230823dd3071280bc`，第一轮 Go 17 帧通过，Java 在 WSS 来源端口不一致时断开。仅修正测试临时配置后，干净提交 `e96265406030888003de08a3f263d436c2278ed2` 上 `python -Xutf8 -B tests/clients/web/poll_tls.py <新目录>` 退出 0，Go 与 Java 各 17 帧，验证实际投票、撤权、升级和纯 UI 零后端。4 项 parity 故障测试通过，架构零违规，Windows 跳过 1 项。证据提交后写权归 /root。主线仍为 PR138，产品尚未推送、同步或完成独立接受。

[Windows Tauri 实测](../../progress/evidence/LOOP1-PLUGIN-FIX-001/product/gui-verification.md) 由 /root/desktop_driver 负责。干净 `0921af560126631e0d2a2b1c108fa45365c21b64` 构建同一 EXE，`37491d112e48659b942cd435b4dbeeca0dbd418a` 执行 `python -Xutf8 -B spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/desktop/driver/poll_desktop.py <go 或 java> <构建目录> <新输出目录>`，两端各 17 帧退出 0。保留草稿读取、首次 TLS 探测和 Java 计数超时三轮失败。Java 在相同条件复跑通过，首轮逐实例结果缺失，原因未确认。架构无违规，Windows 跳过 1 项。提交后写权归 /root。最后同步主线仍为 PR138，Android、独立 Architect 审批及最终双审、托管与集成同步未完成。

[Android 实测](../../progress/evidence/LOOP1-PLUGIN-FIX-001/product/gui-verification.md#android) 由 /root/android_mapping 负责。干净 `cc1704fe6d77f5e079739259879efafa293d528d` 构建 APK。首批收据中设备描述覆盖后端名，保留全部原件。修正驱动后在 `433c406c429760e20717a29a24cb67fcce05d350` 用同一 APK 执行 `python -Xutf8 -B spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/mobile/driver/mobile_capture.py <go 或 java> <构建目录> <新输出目录>`，API 37 两端各 19 张原图、17 个状态，退出 0。首次 Java 模拟器空间不足已换专属临时目录恢复。两次触控之间无票，确认后只计一票，撤权、升级保留原文和旧引用。架构无违规，Windows 跳过 1 项。提交后写权归 /root。最后同步主线仍为 PR138，独立 Architect、最终双审、托管与集成同步待办。

# Next Action

核对三端独立视觉决定、最终双后端实测、架构和来源哈希，完成证据归档后移入 review。产品常规独立审查及错误专项均待新提交。
