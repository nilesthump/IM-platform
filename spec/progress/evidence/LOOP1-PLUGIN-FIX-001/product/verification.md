# LOOP1-PLUGIN-FIX-001 产品核验

分支 `task/LOOP1-PLUGIN-FIX-001`，已附加 Git 根 `H:/.codex/worktrees/u/IM-platform`。产品基线为 [PR138](https://github.com/nilesthump/IM-platform/pull/138) 已独立接受并同步的 `9bf6e7b2302c030b6bb7c77d72ac22abba92525e`。[三项授权](../freeze/human-approval.md) 及[冻结验收](freeze-integration.md)约束本轮实现。S4 Gate 仍开放。

## 实现及限界

- [Go 参考实现](go.md) 和 [Java 等价实现](java.md) 由 Core 核对原消息、成员、同版本、用途和实例授权。客户端发送保持 TEXT。业务消息按旧客户端可读的同一条文本投影进入 WSS 与 Sync。点击详情时另核原引用和实时授权。失权或原实例换版时关闭消息呈现，保留原文。
- [签名样包](fixtures.md) 使用受控输入。使用 Registry 2.1 的 Echo 接收两条命令及自己回复的一条非命令 TEXT，三次执行只发送一条消息。使用 Registry 2.2 的 Poll 生成的 PLUGIN 消息不会再次触发业务订阅。Poll 演示固定的 `/poll 午餐` 及“米饭”和“面条”两个选项，票数来自真实用户确认和受限事件的成功收据。只公开汇总和本人的状态。每个用户每条消息最多一票。
- [客户端](clients.md) 将宿主控件与隔离来宾分开。来宾只获同版获准 UI，不接触业务 Wasm、认证材料或原生接口。投票超时要核实原请求，不能用新身份重投。Desktop 同会话续期时保留待核实身份，端点、用户、会话或 epoch 改变则失效，见 `tests/clients/group/host.cjs`。
- 使用已有受限 worker、版本化授权、审计和幂等收据。不增加通用消息接口、来宾桥接或额外服务。新登记、投票与过往历史的权限互不替代。

## 三端核对

[运行环境、逐步复现及失败迭代](gui-verification.md) · [未受影响页面的旧图和理由](../gui/gui-prior.md)

| 客户端 | 正式采集提交 | Go / Java 原图 | 独立视觉审批 |
| --- | --- | --- | --- |
| Web，Edge | `e96265406030888003de08a3f263d436c2278ed2` | 17 / 17 | [/root/architect_edge](../gui/architect-web-dbd54ccd.md) |
| Windows，Tauri | `37491d112e48659b942cd435b4dbeeca0dbd418a` | 17 / 17 | [/root/architect_tauri](../gui/architect-desktop-dbd54ccd.md) |
| Android，API 37 | `433c406c429760e20717a29a24cb67fcce05d350` | 19 / 19 | [/root/architect_mobile](../gui/architect-mobile-4af9abf4.md) |

三份独立决定绑定各自原始清单、图片、构建和审批范围。Edge 和 Windows 在 `dbd54ccd7cb25d4b9888ddfef9fcb4af288f16b6` 审查，之后客户端差异限 Android 测试。Android 对应 `4af9abf4cabc3554b1269d4a5f6a95dad5f636f7`。逐端用 Git 比对正式采集提交至 `4af9abf4` 的客户端产品、共享层、后端、签名样包、契约、部署和共用测试，内容一致。原图 176 张中正式集 106 张，其余为保留的早期迭代。旧图不重新标记为本轮实测。

核对六份 `verified.json` 的后端名、源提交、11 步顺序和截图数。SHA-256 输入为 Python `json.dumps([data['packages'], data['steps']], sort_keys=True, separators=(',', ':')).encode()`，六份均为 `74161efd515b1707fb63be831a5e11b88cff2ef32032acfa697f99e4ab82e4d5`。两种纯 UI 均无后台加载、执行、订阅或调度。每轮 Echo 执行 3 次，输出 1 条消息。Poll 执行 3 次，生成 1 条业务消息并确认 1 票。选择面条后、点击确认前尝试数为 0，确认后汇总为 [0, 1]。协议回归另用两名成员验证计票。

Web 和 Windows 在最大字号下需滚动查看历史，Windows 的 Java 第 04 帧为复验瞬态。Android 大字号时下方插件引用需滚动。投票等待、提交和异常重试等短暂状态未单独截图。程序回归验证原请求核实和失败处理，不据此声称已做视觉审查。Windows 的 Java 首轮在 20 秒内未观察到预期的五次成功执行，未留逐实例原因，同一程序和断言重跑通过，原因仍未确认。曾因原生构建临时输出使并行恢复检查失败，移走本轮自有生成物后干净复测通过。Android 修正测试收据中的设备与后端字段冲突后同 APK 复跑，保留首次收据。模拟器空间不足通过专用临时数据目录恢复。

## 首轮代码本地复核

在 `4af9abf4cabc3554b1269d4a5f6a95dad5f636f7` 的干净检出运行，命令时长取自本轮执行记录。先前真实 PostgreSQL 16 的 23 项、Go 测试与 vet、Maven 12 项、三端预检和 APK 验证见上方各专项记录。

| 命令 | 用时 | 退出码及结果 |
| --- | --- | --- |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 2.14 秒 | 0，零违规 |
| `python -Xutf8 -B -m unittest discover -s tests/architecture` | 24.75 秒 | 0，103 通过，Windows 未运行 1 项 |
| `python -Xutf8 -B -m unittest discover -s tests/ci` | 5.64 秒 | 0，43 项含 4 个符号链接跳过 |
| `python -Xutf8 -B -m unittest discover -s tests/contract/group` | 76.81 秒 | 0，55 项通过 |
| `python -Xutf8 -B tests/e2e/test_parity_failures.py` | 0.41 秒 | 0，4 项通过 |
| `node contracts/plugin-api/verify-registry.mjs` | 0.16 秒 | 0，Registry 2.0–2.2 |
| `pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` | 7.15 秒 | 0，双后端及变异回归通过 |
| `python -Xutf8 -B tools/verify_frozen_architecture.py` | 0.13 秒 | 0，现行冻结哈希与历史溯源通过 |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 34.73 秒 | 0，唯一 active，干净检出 |

Web 原始 `verified.json` 中有三份 Windows CRLF 文件，默认 `git diff --check` 报行尾警告，原件按实测摘要保留。`git -c core.whitespace=cr-at-eol diff --check 9bf6e7b2302c030b6bb7c77d72ac22abba92525e HEAD` 退出 0。早先一次架构输出被管道截断，研究命令 `C-32f80c6e-f8d0-417b-9857-16349eaa7db2` 仅有开始事件，未补写结果。完整重跑结果见表。跳过项、ADR-0004 既有延期以及研究记录均不充作产品验收。

### 完整双后端回归

WABT 沿用外部测试工具目录，命令 `python -Xutf8 -B tests/e2e/parity.py`。第一次 25.08 秒退出 1，`go_tls_messaging.py` 的 `check_health` 在 TLS 握手时收到 EOF，确认已清理自有项目，未判定根因。同一提交原样重跑 893.18 秒退出 0。两套后端使用相同 Web SHA-256 `5c1ba4d54e1456e981e073dde05d807dbfd01e52d4107dfb25ab2251215a706e`，验证可信证书和拒绝反例、实际 Registry、授权撤回、原身份和事务回滚、WSS / Sync、真实来宾、旧版回退、16 个版本跨实现恢复及项目释放。两端均保留好友添加拒绝用例 ADR-0004 延期。

- Go 群 `db612596-3465-4318-9d2f-14fcfe9df9d6` 与 Java 群 `33b9f251-fe2d-4154-a0af-44380ab90a77` 的群修订均为 3，Poll 实例修订均为 6。两类纯 UI 的后台制品、订阅、领取、执行、Action 和存储均为 0。Echo 各执行 3 次，仅 1 次输出。Poll 各执行 4 次，有 3 个 Action、2 份私有记录和 0 个在途领取。
- 两轮隔离测试分别可查研究命令 `C-96c566f9-4062-4cc8-b031-d99d2c86a081` 和 `C-e15f93d3-a068-4eef-b33f-fe8fc3ff36c9`。复测标准输出 SHA-256 为 `48eace01e01a35439a3ac13deba8e9b65aed4b8097e549594c2da89d5a23a9ff`。

## 常规审查 R1 与修复复测

2026-12-21，原候选 `b6a5cf683fad9c60f3080d0bad2d29edb92c7762` 常规独立审查 **FAIL**，该版未进入错误专项或推送。原件为下述收据目录的 `regular-b6a5cf683fad9c60f3080d0bad2d29edb92c7762.json`，SHA-256 `6e9e265df2fdb7269c920b118d5e2f70f300c9f79130e8738143eb7d41e9eb9c`。审查人已在 PostgreSQL 16.14 通过两笔 SQL 事务复现 `40P01`，对照顺序无死锁。另按观察 N1 核实 `tests/e2e/fixture_tls.py` 的调用与发送计数并澄清上文 Echo 行为。

全新修复人 `/root/fix_vote_order` 在上述干净工作树提交 `55001d64258d8cdc98ca9eb8b12c797701cef567`，只修改 Go Core 的 `poll_http.go` 与 `poll_test.go`。同端替换登录先锁用户再更新 Session。旧版 POST 先锁 Session，拒绝也会因迁移 0008 的审计外键再请求用户锁。现在仅投票 POST 在现有事务内、首次 `groupSession` 之前，对已认证用户取 `FOR KEY SHARE`，与 Java `PollHttp` 同序。锁查询出错按原调用链失败并回滚。保留两次 Session 复核、原子审计、拒绝、提交不确定和原身份重试。GET、消息加载、授权、契约和依赖均未改动。

`TestPollDeniedVoteAndSessionReplacement` 在隔离 schema 锁住审计表，向缺失目标提交已认证 POST，用 `pg_blocking_pids` 确认投票等待、同一 WEB 槽位的 `newSession` 等待投票，再释放。回归断言初次 403 且仅记录该成员该请求的一次 denied，替换成功且 Session ID 轮换、epoch 只加一，旧令牌原样重试 401，零选票、零投票事件。没有按时长猜测锁的顺序。

| 范围与命令 | 秒 | 退出与观察 |
| --- | ---: | --- |
| 旧版加测试，`/vote.test -test.v -test.run TestPollDeniedVoteAndSessionReplacement -test.count=1 -test.timeout=180s` | 8.74 | 1，1.83 秒复现替换登录 `40P01`，研究命令 `C-17f5c126-22a2-4de2-ae2b-4800e403a73c` |
| 修复后同测 `-test.count=5` | 6.88 | 0，五次通过，`C-3a9964d6-20bd-4646-8005-6424f158082c` |
| `backend/go` 下 `go vet ./...`、`go test ./...`、`go test -count=1 ./...` | 15.43 | 0，Go 1.26.6，数据库集成另测 |
| `/vote.test -test.v -test.run 'TestPoll\|TestWasm\|TestLifecycle\|TestRegistry' -test.count=1 -test.timeout=180s` | 7.56 | 0，含回滚、重复、并发、撤权及丢失提交响应 |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json`、`python -Xutf8 -B -m unittest discover -s tests/architecture` | 2.00 / 24.89 | 0，零违规。104 项中 Windows 跳过 1 项，不计通过 |
| `node contracts/plugin-api/verify-registry.mjs`、`pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` | 0.15 / 7.51 | 0，三个 Registry 版本及双后端 HTTP 通过 |
| `python -Xutf8 -B -m unittest discover -s tests/contract/group -v`、`python3 -Xutf8 -B -m unittest discover -s tests/database -v` | 37.86 / 48.63 | 0，群契约 55 项、数据库 23 项通过 |
| `python -Xutf8 -B tests/e2e/test_parity_failures.py`、`pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 0.41 / 25.11 | 0，4 项负例及干净 review 恢复通过 |

上述三轮真实 Go 数据库测试沿用 [Go 记录](go.md) 的无网络 PostgreSQL 16.14 镜像及 `DB_TEST_ENABLE=1`。每轮用 `GOOS=linux GOARCH=amd64 CGO_ENABLED=0 go test -c -o $out ./core` 单独构建，再只读挂载为 `/vote.test`，表中时长含构建和初始化。数据库套件另用同型隔离容器。最初用可选的镜像 User 字段探查报错，改查镜像 ID 并在容器内验证 postgres 用户和版本。研究记录 `R-FIX-VOTE-01a29629` 关联 `R-FIX-01a29629`。

在干净 `55001d64258d8cdc98ca9eb8b12c797701cef567` 用相同 WABT 运行 `python -Xutf8 -B tests/e2e/parity.py`，首次 884.73 秒退出 0。上轮 TLS EOF 保留在原记录。研究命令 `C-6a5c7cad-b852-4953-af45-31dec7b9716b`，标准输出 SHA-256 `4b637b2bbbd6a38a3f040dfe04e7807de9db5e6744bc2069ea16ce681f8d8a28`。Go 群 `3c1f6598-3d16-49d8-81b2-331209142a95`、Java 群 `ffe9b03b-eb2d-4df5-be3b-21818290847d` 均为群修订 3、Poll 修订 6。两类纯 UI 后台六项为零。Echo 执行 3 次发 1 条，Poll 执行 4 次、3 个 Action、两份私有记录，均无在途领取。两端 Web 摘要与上轮相同，TLS、WSS、Sync、替换登录和失效令牌、Go 到 Java 的 16 版本恢复与清理通过。ADR-0004 延期继续单列。

### 视觉证据适用范围

相对 `4af9abf4`，在 backend、clients、deploy、contracts、plugins 和 tests 中只有上述 Go 锁顺序和回归测试发生变化。原 11 步在稳定 Session 下各确认一票，未交错同槽替换登录。成功响应、确认前零尝试、汇总与失权状态的生成路径不变。没有改动三端构建输入、样包、呈现和交互。重新计算六套正式清单的全部 106 张原图哈希，与各清单逐张一致，六份包与步骤摘要仍为上文 `74161efd…`。核验命令 `C-cbd8cf3c-4f8d-4b41-8d6d-412f7e1f85ec`。继续引用[原清单、构建与运行收据](gui-verification.md)和上表三份独立审批。未重新拍摄，原图不证明新并发用例。

修复后保持 review，最终提交待全新常规独立审查及另一位全新错误处理专项审查。未推送，产品未集成或同步。最近已知良好主线仍为 PR138。

## 独立验收恢复

外部收据目录为 `C:/Users/21441/.codex/visualizations/2026/12/21/01a29629-dc0a-78e0-a43a-40d967360b84/product/`，按完整候选 SHA 读取 `scope-<sha>.json`、`regular-<sha>.json`、`error-<sha>.json`、`integration-<sha>.json`。先由全新常规审查人检查候选，再由不同的全新专项人检查同一提交。任何修复后重做两审。通过后核对推送、PR 与受保护合入后的实际主线，验证同步与主目录原有工作未受影响后再收尾。研究记录单列，不替代上述过程。
