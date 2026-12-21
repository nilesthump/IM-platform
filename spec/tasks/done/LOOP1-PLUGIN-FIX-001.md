---
task_id: LOOP1-PLUGIN-FIX-001
title: Echo、Poll 和两种纯 UI 插件的真实宿主验收
status: done
owner: /root
stage: S4
gate: S4
---

# Goal

按 §9.4、§20 交付 Echo、Poll、声明式和自定义 UI 四个签名样包。两套后端与三端真实呈现、失权回退和宿主投票已独立验收并同步。S4 Gate 另行判定。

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

- spec/tasks/review/LOOP1-PLUGIN-FIX-001.md
- spec/tasks/done/LOOP1-PLUGIN-FIX-001.md
- spec/progress/current.md
- spec/progress/evidence/LOOP1-PLUGIN-FIX-001/product/acceptance.md
- spec/progress/checkpoints/2026-12-21-fix-product.md

仅用于已验收并同步后的管理收尾。历史产品切片的完整授权见 `6f5200b8fc8025a6ce845517259092574a667dab:spec/tasks/review/LOOP1-PLUGIN-FIX-001.md`。不得改动产品、契约、架构或既有验收记录。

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

[产品核验与三端独立视觉审批](../../progress/evidence/LOOP1-PLUGIN-FIX-001/product/verification.md) · [三端复现与原始证据](../../progress/evidence/LOOP1-PLUGIN-FIX-001/product/gui-verification.md)

# Handoff

[产品验收及同步](../../progress/evidence/LOOP1-PLUGIN-FIX-001/product/acceptance.md) · [修复与实测](../../progress/evidence/LOOP1-PLUGIN-FIX-001/product/verification.md) · [三端实拍](../../progress/evidence/LOOP1-PLUGIN-FIX-001/product/gui-verification.md) · [恢复点](../../progress/checkpoints/2026-12-21-fix-product.md)

分支 `task/LOOP1-PLUGIN-FIX-001`，工作树 `H:/.codex/worktrees/u/IM-platform`。[PR139](https://github.com/nilesthump/IM-platform/pull/139) 产品提交 `6f5200b8fc8025a6ce845517259092574a667dab` 通过独立常规和错误处理专项审查。受保护合入的实际主线 `74c7632f3f1c84298a92f4887d876c9591b9fbba` 已验收并安全同步至 H:/IM-platform，原分支、暂存状态和 783 个本地路径保持不变。

最近稳定提交为上述实际主线。任务 done，S4 OPEN。/root 持有管理收尾，主目录既有工作归原所有者。Poll 演示使用固定午餐选项和真实计票。超时和空 502 仅经受控测试，未另实拍。Java 在早前原生实测中偶发 Echo 动作已提交但执行结果未确认，保留在途领取防止重发。回包异常与早前 TLS 握手错误的根因仍未确定。同版复跑通过。ADR-0004 的好友授权拒绝场景仍延后，Windows 本地跳过的 1 项架构和 4 项符号链接测试未计通过。

# Next Action

先核实 [PR139](https://github.com/nilesthump/IM-platform/pull/139) 之后的管理收尾提交。按 40 位收尾候选 SHA 核对外部目录 `C:/Users/21441/.codex/visualizations/2026/12/21/01a29629-dc0a-78e0-a43a-40d967360b84/closure/` 的 `regular-<sha>.json`、`error-<sha>.json` 和 `integration-<sha>.json`。若不齐，从同提交常规独立审查、不同审查人的错误专项、推送与 PR 验收、受保护合入、实际主线验收、安全同步及独立集成核验中第一项未完成处继续。仅在收尾同步核实后按 §20 另行判定 S4 Gate。未通过前不进入 S5。
