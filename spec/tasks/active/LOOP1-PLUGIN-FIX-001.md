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

本轮从 PR138 已接受的实际主线开始。以上 allowed_paths 限 Go 参考链路和 Echo、Poll、两种纯 UI 共用实测输入。mailbox.wat 只供两个样包处理受限邮箱。声明式与自定义样包各保留一个三端共用入口。启动页面由隔离宿主提供。Gateway 只路由，Core 负责同版授权、投递、汇总、状态、审计和恢复。Plugin Host 仅检查和传送受限邮箱。部署限现有认证路由、Registry 新版写入开关和制品卷验证。夹具使用现有签名工具与 WABT。CI 分类仅允许为新测试补足触发，禁止改变判定、放宽 TLS 或跳过旧断言。客户端、Java 和截图路径在对应步骤开始前按已有职责登记。禁止改冻结正文与公共契约。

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

# Next Action

先在任务卡登记三端 Chat 切片的路径、真实运行矩阵与 GUI 证据。复用 tests/e2e/fixture_tls.py 的 packages、install、select 和 counts。客户端对同版业务包验签，单独授权消息呈现，在可信宿主确认投票与原身份重试，失权恢复原文。随后接入 Java 并执行双后端与三端验证。最终提交未经两项全新独立审查禁止推送。
