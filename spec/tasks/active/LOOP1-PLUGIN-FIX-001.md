---
task_id: LOOP1-PLUGIN-FIX-001
title: Echo、Poll 和两种纯 UI 插件的真实宿主验收
status: active
owner: /root
stage: S4
gate: S4
---

# Goal

按 §9.4、§20 交付 Echo、Poll 和两种纯 UI 样包。当前切片只冻结三项获批决定及其公共契约，独立验收后接入产品。S4 Gate 另行判定。

# Inputs

- 先解析 spec/architecture/README.md 与 spec/architecture/baseline.md 并核验正文、历史 PDF。读 §2、§3、§4.3–5、§6.1、§8–14、§20、附录 A/B，ADR-0015 至 ADR-0021 及[本轮批准](../../progress/evidence/LOOP1-PLUGIN-FIX-001/freeze/human-approval.md)。ADR-0022 随本次冻结验收。
- spec/governance/ 下的 minimality.md、execution-boundaries.md、independent-review.md、technology-selection.md、error-handling.md。核对 §10 SRC-01 到 SRC-07 的真实职责和依赖。
- spec/domain/sync-plugin.md、spec/invariants/sync-plugin.md、spec/acceptance/s0-sync-plugin.md 与 spec/acceptance/client-gui.md。
- contracts/ 下的 plugin-api/ 现行策略与 Schema、database/README.md、迁移 0001–0007 与回退、http/ 下 Registry、群、呈现、资源、历史、生命周期和 Sync OpenAPI、errors/http-errors.schema.json、websocket/ 信封和 Sync v1、fixtures/ 下对应的 Registry、群、Sync 与 Wasm 金样。

# Technology Authorization

沿用 §3、§6.1、§8、ADR-0017–0021 的服务与宿主。冻结只用既有 Python 3、Node、PowerShell、PostgreSQL 16 及 SQL。无新增运行时或产品依赖。

# Dependencies

[LOOP1-PLUGIN-LIFE-001](../done/LOOP1-PLUGIN-LIFE-001.md) 已完成且 PR137 收尾已同步。WASM、UI 和 Registry 已验收。三项决策在本次会话获批准。

# Allowed Paths

- spec/tasks/active/LOOP1-PLUGIN-FIX-001.md
- spec/progress/current.md
- spec/progress/evidence/LOOP1-PLUGIN-FIX-001/intake.md
- spec/progress/evidence/LOOP1-PLUGIN-FIX-001/freeze/human-approval.md
- spec/progress/evidence/LOOP1-PLUGIN-FIX-001/freeze/verification.md
- spec/architecture/README.md
- spec/architecture/baseline.md
- spec/architecture/frozen-architecture.md
- spec/architecture/decisions/ADR-0022-plugin-messages-and-polls.md
- tools/verify_frozen_architecture.py
- tests/architecture/test_frozen_architecture.py
- contracts/plugin-api/registry-v2.2.schema.json
- contracts/plugin-api/registry-policy-v2.2.json
- contracts/plugin-api/instance-grants-v3.schema.json
- contracts/plugin-api/wasm-guest-v1.1.schema.json
- contracts/plugin-api/README.md
- contracts/plugin-api/verify-registry.mjs
- contracts/http/registry.openapi.json
- contracts/http/lifecycle.openapi.json
- contracts/http/render.openapi.json
- contracts/http/presentation.openapi.json
- contracts/http/poll.openapi.json
- contracts/http/verify-auth-user-friend.ps1
- contracts/errors/http-errors.schema.json
- contracts/fixtures/group/poll.json
- contracts/fixtures/registry/poll-v2.2.json
- contracts/database/README.md
- contracts/database/migrate.py
- contracts/database/migrations/0008_plugin_polls.up.sql
- contracts/database/migrations/0008_plugin_polls.down.sql
- tests/database/test_migrations.py
- tests/contract/group/test_presentation.py
- tests/contract/group/test_poll.py
- tests/contract/group/test_verification_failures.py
- tests/infrastructure/smoke.ps1
- tests/e2e/go_tls_messaging.py

最后三处限于追加迁移的精确枚举、拒绝旧前缀及错误目录计数。不得改动产品。

# Error Handling Review

每个捕获或回退说明故障、依据和真实处置。未知故障或不变量破坏须失败，审计失败撤销同笔写入，提交未知按原身份核对。每次修复换全新修复人，最终提交由两位不同的全新审查人先后审查常规内容与错误处理。记录独立性、完整 SHA、分支、范围、干净检出、逐文件摘要与职责、发现、命令、时长、退出码和保留理由。两项同提交 PASS 前禁止触发 CI。

# Acceptance

1. 核实 PR137 双审、作业、合入及主线安全同步。核对三次明确批准及前序基线。独立验收冻结切片，验证新旧签名、用途、逐项授权和数据迁移边界。真实 PostgreSQL 验证一人一票、并发、重复、异内容、审计、提交失败及拒绝有损回退。
2. 检查业务消息的发起身份、同版配对、消息与 Outbox 原子提交、WSS 与 Sync v1 同一回退文本、原引用、旧端连续读取及撤权。投票仅由真实用户确认，逐次复核、定向派发、幂等，受限汇总。越权、跨群、重复、失效、回放和伪造输入均须有反例。
3. 产品切片在 Go 与 Java profile 分别经 HTTPS/WSS、真实 Registry、生命周期、受限 worker 验证 Echo 一次回复无回环、Poll 的 PLUGIN、私有状态及真实投票。Web 浏览器、Windows Tauri、Android Studio 模拟器各验证两套后端同一输入，记录群修订、各端版本和加载结果、服务器执行次数。两类纯 UI 的加载、执行、订阅、调度计数均为零，含权限、升级、隔离、失败和恢复负例。
4. 三端 Chat 的呈现、投票、失权与回退真实截图归本任务证据下 gui/，按 client-gui.md 关联构建、环境、主题、步骤、哈希与 Architect 决定。当前冻结不包含 GUI 实现或截图。各切片复核职责、导入、最小性，完成双审、托管精确提交、受保护合入、实际主线和同步后方可结项。

# Forbidden

不得扩展批准范围、修改旧迁移、改变客户端 TEXT 写入、ACK 或同步游标、重解释旧权限、开放任意来宾通道、以金样或本地结果替代真实验收。

# Minimality

复用现有消息、历史、实例、Wasm 限额、收据、审计和三端隔离。版本化权限用于防止给旧授权增加能力。持久投票身份用于并发和重试去重。无新服务或通用插件读写接口。

# Verification

恢复入口为 `tools/verify-loop1-ctrl-002.ps1`。最低基线为 `python -Xutf8 -B tools/verify_frozen_architecture.py` 与 `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`。未提交时用 Development。执行 `python -Xutf8 -B ci/check_architecture.py --scope all --json`、`python -Xutf8 -B -m unittest discover -s tests/architecture`、`python -Xutf8 -B -m unittest discover -s tests/contract/group -v`、`node contracts/plugin-api/verify-registry.mjs`、`pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` 与隔离 PostgreSQL 16 下 DB_TEST_ENABLE=1 的 `python3 -Xutf8 -B -m unittest discover -s tests/database -v`。平台或环境跳过不计通过。产品另须 `python -Xutf8 -B tests/e2e/parity.py` 和三端实测。

# Evidence

[领取记录](../../progress/evidence/LOOP1-PLUGIN-FIX-001/intake.md) · [批准原文](../../progress/evidence/LOOP1-PLUGIN-FIX-001/freeze/human-approval.md)

[冻结本地验证](../../progress/evidence/LOOP1-PLUGIN-FIX-001/freeze/verification.md) 记录迁移 0008、复测 55 项群契约、23 项数据库测试、架构检查和一次平台跳过。当前仅提交冻结，产品未接入。

# Handoff

分支 `task/LOOP1-PLUGIN-FIX-001`，Codex 附加工作树 `H:/.codex/worktrees/u/IM-platform`。最近良好提交为 PR137 实际主线 `1c1ee47f083f7e40ff5dca978a9f15800be193cf`。 /root 负责本次冻结。首轮冻结 `d9f43c64447fd86ee0ba40cb2188cc5fb325d9bc` 常规独立审查 FAIL，未做错误专项，未推送。/root/fix_d9f43c64 已修复群呈现签名与授权格式配对、投票拒绝及撤权后重放反例。修复提交必须重新依次完成两项独立审查。主目录既有改动属于原所有者。S4 OPEN，当前切片的双审、CI 与同步均待执行。

# Next Action

以本分支冻结候选的完整 SHA 在会话目录 `C:/Users/21441/.codex/visualizations/2026/12/21/01a29629-dc0a-78e0-a43a-40d967360b84/` 核对 regular-<sha>.json、error-<sha>.json 和 integration-<sha>.json。从首项未完成步骤继续。先由全新独立审查人做常规审查，再由另一位全新审查人做错误专项。两项同提交通过后，核对推送、PR、受保护合入、实际主线托管验收和主目录安全同步。冻结接受后才划定产品路径。
