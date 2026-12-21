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

## 常规审查 R2 与发布并发复测

候选 `38e2d2317ea8e8619d841db7143ccba893b80f47` 常规独立审查 **FAIL**，未进入错误专项或推送。原件为下述目录的 `regular-38e2d2317ea8e8619d841db7143ccba893b80f47.json`，SHA-256 `006b744c7f02dcbca30cab9f472c1279ecade926dfbf7367d3823f20863fbd26`。R1 修复的是投票 POST。R2 在新投票消息发布、同一成员读取旧投票与同一 WEB 槽位替换登录同时发生时复现。发布持有群锁，写入消息时因 `messages.sender_id` 外键等待用户。读取持有 Session 并等待群，登录持有用户并等待 Session。

/root/publication_fix 在干净的上述工作树提交 `eda330a6941df90724550a78aaae1584dcac0e3b`。Go 的 `backend/go/core/wasm_bridge.go` 和 Java 的 `backend/java/core/im/WasmBridge.java` 仅对 `send_message` 和 `send_plugin_message` 在同一事务里先按受信事件绑定的成员取 `users FOR KEY SHARE`，再按原序锁群和实例。查询失败沿原调用链传播并回滚。普通客户端发送、成员与授权检查、原子写入、回执、审计、重试、ACK 和公共契约均未修改。未增加依赖、服务和锁重试。

在 `backend/go/core/poll_test.go` 的 `TestPollLifecycleAndVotes` 复用真实安装、已提交命令和领取流程。测试事务临时持有消息表 SHARE 锁，在新消息 INSERT 前暂停发布。确认原成员的 GET 等待发布后才启动同槽登录。用 `pg_blocking_pids` 确认两个请求都等待发布，再释放测试锁。验证操作已提交、GET 200、替换成功，且同一来源和发送者对应一份回执、一条 PLUGIN 和一条 message.created Outbox 事件。测试不依赖数据库选中哪笔事务回滚。三笔事务的受控交错在 Go Core 和 PostgreSQL 上执行，Java 核对同一取锁顺序并执行 Maven 与真实双后端测试。与前轮一样，Go 集成测试仅为安装预检使用监督器桩，真实 worker 在 TLS 链路验证。

| 范围与命令 | 秒 | 退出与结果 |
| --- | ---: | --- |
| 旧实现加测试，`/publish.test -test.v -test.run TestPollLifecycleAndVotes -test.count=1 -test.timeout=180s` | 7.23 | 1，等待对象错误，GET 500，PostgreSQL `40P01`，发布和登录成功。命令 `C-729ca808-5c92-4ebb-a4f3-b9ea2210b25a` |
| 修复后按本用例连接名筛选等待者，同测 `-test.count=5` | 9.21 | 0，五次通过。命令 `C-23ec3935-8531-4ea2-8440-90f7ab9ed5a6` |
| 同一程序 `-test.run 'TestPoll\|TestWasm\|TestLifecycle\|TestRegistry' -test.count=1` | 8.70 | 0，14 项通过，含 R1 与 R2 |
| `backend/go` 下 `go vet ./...`、`go test ./...`、`go test -count=1 ./...` | 15.90 | 0，Go 1.26.6，真实数据库单列 |
| `mvn -B -f backend/java/pom.xml "-Dim.build.dir=$ext/pub02-java-build" verify` | 6.50 | 0，12 项通过，无跳过 |
| `python3 -Xutf8 -B -m unittest discover -s tests/database -v` | 44.96 | 0，23 项通过 |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json`、`python -Xutf8 -B -m unittest discover -s tests/architecture` 和 `-s tests/ci` | 1.99 / 23.60 / 4.75 | 0，零违规。Windows 两套分别运行 104、43 项，跳过 1、4 项，不计通过 |
| `python -Xutf8 -B -m unittest discover -s tests/contract/group -v`、`node contracts/plugin-api/verify-registry.mjs`、`pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` | 71.83 / 0.43 / 7.16 | 0，55 项群契约、三版 Registry 和双后端 HTTP |
| `python -Xutf8 -B tests/e2e/test_parity_failures.py`、`pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 0.37 / 25.06 | 0，4 项负例和干净产品提交恢复 |

Go 真实数据库用例均在 `backend/go` 设 `GOOS=linux GOARCH=amd64 CGO_ENABLED=0` 后执行 `go test -c -o $out ./core`。以上容器时间包含构建或初始化。沿用[Go 验证](go.md)同一镜像和隔离参数，每次无网络临时 PostgreSQL 16.14，`DB_TEST_ENABLE=1`，只读挂载契约和测试程序或数据库测试。外部 `$ext` 为下述收据目录的父目录。首次研究注册将研究根置于子命令前，参数解析退出 2，纠正后注册成功。记录 `R-FIX-01a29629-PUB02` 关联 `R-FIX-01a29629`。

### 真实双后端与三端原图

原样使用外部 WABT 和 `python -Xutf8 -B tests/e2e/parity.py`。干净产品提交首次 584.20 秒退出 1，Go 完成样包与清理，Java 启动时在 `go_tls_messaging.py` 的 `check_health` 收到 TLS 握手 EOF 并清理。根因未确定，命令 `C-bf148740-ae63-4a2f-9190-057c316123dc`。同一提交原样重跑 872.68 秒退出 0，命令 `C-c2bdf638-46b7-43ca-95db-f788c745871c`，标准输出 SHA-256 `7172e55eed22038e638c6157c72fbf45b16e82311f8e3985c473a6c42b4cc5f7`。本轮 Go TLS 由 parity 调用同一 `go_tls_messaging.run_profile`，此前单独执行记录见[样包](fixtures.md)。Go 群 `3fb9fc3d-3b01-4071-a3dc-6f0ecc1553e1` 和 Java 群 `6c741ad8-c577-4e16-898d-55b869afb040` 均为群呈现修订 3、Poll 修订 6，Web SHA-256 均为 `5c1ba4d54e1456e981e073dde05d807dbfd01e52d4107dfb25ab2251215a706e`。两类纯 UI 后台六项为零。Echo 各执行 3 次、输出 1 条，Poll 各执行 4 次、3 个 Action、两份私有记录，无在途领取。真实 TLS、WSS、Sync、替换登录、原请求重放和事务回滚、跨后端恢复 16 个版本与两项故障、清理均通过。ADR-0004 既有延期未计通过。

对照 `4af9abf4`，客户端、签名样包、部署、公共契约和共用测试未变，相关目录仅多 R1 与 R2 的两端锁顺序及 Go 回归差异。原 11 步在稳定 Session 中执行，未交错重新登录。投票、加载、撤权、消息内容和回退呈现的既有断言仍适用。命令 `C-91f9ba33-efe0-41fd-828d-c93d93abdf0f` 对照六份正式清单逐张核验 106 份原图摘要，六份样包和步骤摘要仍为上文 `74161efd…`。本次沿用三份独立视觉审批，未重拍。原图不覆盖本次新增并发场景。

保持 review，最终提交须重新进行常规独立审查和不同审查人的错误处理专项。产品未推送、未集成或同步。已验收主线仍为 PR138，S4 Gate 开放。

## E1 · 已提交投票结果不明时的三端提示

候选 `2d82ac4cca7dacd35e22a9dcf0135174ed1efb77` 常规独立审查 PASS（/root/regular_2d82ac4c），随后独立错误处理专项 FAIL（/root/error_2d82ac4c）。唯一阻断 E1 指出，投票已经发出时遇到损坏回执、连接中断或超时，部分路径显示“互动视图加载失败”。下文外部目录按完整候选 SHA 命名的两份原件，regular SHA-256 为 `82395d2986ba34f9c95f52fb1cc1063cc2b35cc52abcd6ec9a28d340a17524cd`，error SHA-256 为 `5ad19d04ffd690640374c1f93c9f2b3a1f38969bcd3bfc555d9b52ff983f519b`。旧候选未推送。

/root/fix_receipt 在已附加工作树 `H:/.codex/worktrees/u/IM-platform`、分支 `task/LOOP1-PLUGIN-FIX-001` 从该干净候选提交 `a11717377e131d82e8052943eb7d92eb22b4233f`。依据 `contracts/http/poll.openapi.json` 的 `x-poll-binding.vote` 和 `host`，以发前授权复核通过并发起 POST 为界，到进度已核实或发现 409 为止。仅依赖已有待核实请求会把重开加载或原票重试前的超时误标为已发，因此增加本次提交的阶段标志。没有增加依赖或改变契约、消息、ACK、重试身份及授权规则。

- Web 与 Desktop 的共享 Poll 和 SurfaceHost 保留原始失败码，独立返回显示键。两端各自的适配器传递该结果，消息详情继续展示原引用和回退文本。发出投票请求后的受控断线、确认超时、503、损坏回执、回执不匹配或受理后进度仍为 NONE 使用已有的 `poll.unconfirmed`。例如 200 空对象保留 `data-reason="wire"`。
- Android 的 Polls 在投票前清除上一尝试的阶段标记，发起 POST 时标记，明确拒绝或成功核实后清除。WorkspaceViewModel 在销毁绑定前保存故障和阶段，MessagePoll 根据两者选择原有语言资源。200 空对象保留 `schema`。设备网络适配器与异常传播边界未改。
- 三端重开后仍按原身份和选择核对，NONE 不证明写入已回滚。初始及发前复核失败保持加载错误，403 保留不可用提示，409 仍查原进度并阻止换票。未知程序错误继续原样传播。沿用撤销绑定、关闭来宾和保留原文的处置，未加捕获或自动重试。

以下为本轮本地命令。计时取自研究运行 `R-FIX-E1-01a29629`，父运行 `R-FIX-01a29629`。Windows 设置 PYTHONDONTWRITEBYTECODE=1、PYTHONUTF8=1。首次注册把 research-root 放在子命令之前，解析失败，调整为先传子命令后注册成功。工作树沙箱进程创建返回 CreateProcessWithLogonW 3，使用已分配根执行获准命令。读取正文、审查原件和输入核对等另在控制台执行，研究记录只用于追溯。

| 命令 | 秒 | 退出与结果 |
| --- | ---: | --- |
| `python -Xutf8 -B tools/verify_frozen_architecture.py` 与 `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 0.14 / 27.99 | 0，冻结及历史 PDF 摘要、干净起点和 review 唯一队列正确 |
| `python -Xutf8 -B tests/clients/group/verify.py` | 9.38 | 0，编译 Web、Desktop、共享层。真实宿主逻辑配受控传输与时钟，核对三类超时、503、断线、空对象、错误身份、NONE、400、403、409、未知错误、中文文案、撤销与原票重试 |
| `python -Xutf8 -B tests/clients/web/verify.py` | 15.83 | 0，锁定依赖构建、客户端职责和行为回归 |
| `python -Xutf8 -B tests/clients/i18n/verify.py` | 1.56 | 0，三端键、占位符、回退负例与适配器验证 |
| `python -Xutf8 -B tests/clients/gui/native.py gradle -PimSendInstrumentation=im.platform.client.plugin.SurfaceRuntimeInstrumentation assembleDebug assembleDebugAndroidTest --offline` | 51.69 | 0，63 个任务，沿用 [Android 隔离构建](clients.md) 和三份契约资产比对。保留既有 StorageInstrumentation 与 ReadOriginChecks 警告 |
| `am instrument -w -e mode verifier -e samples fix im.platform.client.test/im.platform.client.plugin.SurfaceRuntimeInstrumentation` | 124.87 | 0，含启动、安装、取回 APK 核对、五份签名样包、仪器及关闭设备。API 37，WebView 145.0.7632.218，result=PASS、ed25519=verified、仪器码 -1 |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` 和 `python -Xutf8 -B -m unittest discover -s tests/architecture` | 2.05 / 24.37 | 0，零违规，104 项中 Windows 跳过 1 项，保留既有 maxsplit 弃用警告 |
| `git diff --check`、`git diff --cached --check`、恢复脚本 Development 与产品提交后 Acceptance | 0.08 / 0.05 / 23.72 / 23.43 | 0，产品提交检出干净，任务仍在 review |

Android 仪器命令见 `C-2721c2d1-f21e-4816-a7ce-937c5b0ee47d`，沿用 UI 的临时设备驱动和 fixture_tls.packages()。在上述外部 product 目录的同级 `android-build-e1/` 保存 `inputs.txt`（SHA-256 `d29b454c510eee1d5b0a39aabc7b60cedbc4b9f0d7b41d994aa1624e49ef7ec0`）及 `verifier/result.json`（`1bca1ec407fe71e6d7f6a9880a524e18f82031aabc208a0cfe8e7807f70c5a60`）。复核各输入与产品提交相同。应用及测试 APK SHA-256 分别为 `c9e4d8460e16dd1737b0a7478c1ba4fe66a9054167604ed472e6eb73f9e9bb66` 和 `8a0f1279b125199c9cf7d6d2e5c0007d06f6c9d0670faa213a5f521128f699cc`。安装前有 surfaceflinger 和 nexuslauncher 崩溃记录，实测期间无新增记录且相关进程号稳定。Android 验证用受控响应检查状态、异常原对象、中文资源与原请求重试，超时用提交前后阶段及相应文案断言，未在此仪器中等待真实网络超时。

交接文档首次 Development 检查退出 1，因 current.md 把多条命令合并到同一行。按恢复脚本要求独立列出完整命令并复测。

原 106 张正式截图未覆盖该故障。/root 接续重跑双后端 parity、三端真实故障采集及独立 Architect 审批，然后对最终提交重做两项独立审查。尚未推送、验收或同步。最新已验收主线仍为 PR138 的 `9bf6e7b2302c030b6bb7c77d72ac22abba92525e`，S4 OPEN。

### E1 修复后的新正式集

[复现命令、原件、环境与失败轮次](gui-verification.md)。受控代理仅在当前测试群对一次真实投票的成功响应清空回执字段。业务服务已接收原请求并实际计票。客户端仍显示原文和原版引用，提示结果未确认，释放投票视图。关闭后重开同一条详情，显示本人已计票，面条 1 票。独立用户读到 [0, 1] 和本人 NONE，全部收据都只有一次 accepted。没有再次投票。

| 客户端 | 采集源提交 | Go / Java | 独立新决定 |
| --- | --- | --- | --- |
| Edge | `78b648d5d4360a316613c8f9f1580f1f7ca1cd25` | 18 / 18 | [Web](../gui/architect-web-e1.md) |
| Windows Tauri | `ea62dc21f8955efb6ecf60054ceaeb38729d817f` | 18 / 18 | [Desktop](../gui/architect-desktop-e1.md) |
| Android API 37 | `43d3702480e95b4160353700c197e66bc482eefc` | 20 / 20 | [Mobile](../gui/architect-mobile-e1.md) |

/root 在 `855a6ad674aa5c818b1ae085d7dd37e59d5dc972` 从 Git 核对每端运行源至本次复测的相应客户端产品、共用层、后端、部署、样包、公共契约及共用测试没有差异。核实六份 `verified.json` 的来源、后端、专用群、唯一受理和结果，逐张复算最新 112 张原图 SHA-256，按上文相同方式计算的六份样包和步骤摘要均为 `74161efd515b1707fb63be831a5e11b88cff2ef32032acfa697f99e4ab82e4d5`。此前正式集与失败轮次仍保留。新审批仅覆盖实际画面。超时及断网由受控程序验证，没有单独实拍。

### Java 中未确认的 Echo 执行

新 Windows 和 Android 实测中 Java 各前两轮均在确认投票前未观察到预期的 5 次成功执行。Windows 第二轮和 Android 两轮均见 Echo 1 条动作、1 条在途领取、0 条执行结果，未发起投票。Android 第二轮白名单采样定位到 Core `WasmDispatch.java` 第 282 行。已收到 HTTP 200，但解析结果未通过仅含一个文本 outcome 字段的对象检查。没有保存响应正文，无法判定具体异常内容。这个内部调用直达 Plugin Host。测试代理只处理随后面向客户端的投票请求。

核对 PR138 基线及当前实现，Host 在 `WasmWorker.java` 的正常返回仍是单项 outcome，Core 继续拒绝未核实的执行结果。保留既有领取，防止在副作用已提交时重复派发。未清除领取或放宽断言。两端各第三轮使用同版构建与时限完成。现有证据不能说明该间歇问题已消除。研究记录 `R-FIX-JAVA-E1-DIAG-01a29629` 仅为只读核对。

### 最终本地回归

干净 `855a6ad674aa5c818b1ae085d7dd37e59d5dc972` 复跑上表架构、CI、群契约、parity 故障、Registry 和 HTTP 校验均退出 0。架构测试 104 项中 1 项在 Windows 跳过，CI 测试 43 项含 4 个跳过。群契约 55 项和 4 项故障测试均通过。桌面构建临时产物及暂存变更曾导致并行恢复检查失败，移走自有生成物后在干净提交复验。Android 执行期间一次进度读取遇到研究记录锁，后续恢复并校验。

`python -Xutf8 -B tests/e2e/parity.py` 在上述干净提交首次运行 905.39 秒，退出 0。Go 群 `4176de3a-e741-4275-8a76-cedf9919145f` 和 Java 群 `f935b63d-9469-4863-b070-6913211fe926` 均为群修订 3、Poll 修订 6。两端同一 Web 构建 SHA-256 `833c2b8290cdb0df84d92085d489d012b697df0287cd9c0750af6c7becce3641` 与 E1 实测一致。Echo 各执行 3 次、输出 1 条，Poll 各执行 4 次、3 个 Action、两名成员各计一票，纯 UI 后台六项为零。验证真实 TLS、WSS、Sync、授权撤回、事务回滚、16 版本跨实现恢复和隔离项目释放。沿用 ADR-0004 的好友添加拒绝延期，未计入通过。研究命令 `C-c5dfdb63-516e-4a2f-b0f8-de4571da2b06`，标准输出 SHA-256 `dca746fb6c80b41ba560921f21eed7a69ade9b1acb7f14b869e7517cb33d788b`。

研究记录限制另列。R2 初次修复准备被平台中断，`R-SENDER-01a29629` 按 BLOCKED 关闭并校验 43 个事件，未改仓库。副本记录完整契约文本的请求被自动审批拒绝后，前次常规审查改为本地查阅并记录结构与摘要。旧候选的审查结论仍保留。

## E2 · 网关没有交回投票结果

`a51b04229117beba13dc6ff5cc6b7ed6b667846b` 由 /root/regular_a51b0422 常规独立审查 PASS，随后 /root/error_a51b0422 错误处理专项 FAIL。该候选未推送。下方外部目录按完整提交号保存两份原件，regular SHA-256 为 `2e59008bfb68e0b6328deab0b43397420448bd80dde6a77eb5aede0d359b2a79`，error SHA-256 为 `5a0785676541863762b35dcc840b61c23b17852fad6cf3acc21f36f0dd224658`。

独立修复人 /root/fix_gateway_result 在本页所列工作树和分支，从干净的上述候选提交 `d83db345b7c3f17e1dd6716b1b1e60a9cb150354`。只改 Web 与 Desktop 共用的投票逻辑、Android Polls 及展示键选择和两端测试。未增加依赖、捕获、重试或传输能力。契约、ACK、权限及后台不变。

### 故障与恢复

- Go 的 `gateway/http.go` 和 Java 的 `gateway/auth/Gateway.java` 在等待 Core 回包时断线可返回带 no-store 的空 502，Java 还对这条路由设 10 秒上限。Caddy 透传网关响应，自己的代理失败沿用其错误状态。客户端不能据此认定 Core 回滚。依据 `contracts/http/poll.openapi.json` 的 `x-poll-binding.vote` 与 `host`，提交后保留原票直到有权核实。Web 与 Desktop 保留 `http-502`，Android 保留 `vote HTTP 502` 或进度读取的 `poll HTTP 502`。
- 仅已发起 POST 且仍待核实时，将意外 HTTP 回复、损坏回执或无法检查的进度映射到 `poll.unconfirmed`。初次读取和提交前复核仍为加载失败。POST 的 400、401、403、409、500 保持原有明确失败处理。403 不可用，409 按原票查进度且不允许换票。500 沿用原有服务端失败处理，客户端没有新增错误体解析，不能细分制品损坏与一般内部错误。未知程序异常仍由原调用链抛出。
- 原宿主撤销视图并保留原文。重开后 NONE 只允许用户以同一请求号和选项重试，COUNTED 清除待查身份且不重投。过期或切换账号仍沿用现有隔离规则。

### 本地复测

计时来自 `R-FIX-E2-01a29629`，父运行 `R-FIX-01a29629`。PowerShell 使用 PYTHONDONTWRITEBYTECODE=1 与 PYTHONUTF8=1。最初查询 Recorder 帮助时将 research-root 放在子命令前，退出 2，纠正顺序后注册成功。启动恢复、部分源码与审查原件查阅采用本地只读检查。另一次查询事件时对结束事件读取空 argv 报错，随后单独按 command_finished 读取退出码和耗时。未修改研究数据。

| 命令 | 秒 | 退出与结果 |
| --- | ---: | --- |
| `python -Xutf8 -B tools/verify_frozen_architecture.py` 与 `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 0.12 / 27.18 | 0，正文与历史 PDF 哈希、分支、干净起点、唯一 review |
| `python -Xutf8 -B tests/clients/group/verify.py` | 5.09 / 5.51 | 原代码加测试退出 1，Web 在空 502 误报“互动视图加载失败”。修复后退出 0。真实 Http.resource 与 presentationReader 分别配受控 Fetch、Tauri 返回值，核对宿主文案、撤销、原文、提交前 502、发出后 502/504/204、进度 502 与非法计数、原身份重试和已计票不重投。既有 400/403/409、503、超时、未知异常等回归仍执行，补测 POST 500 |
| `python -Xutf8 -B tests/clients/i18n/verify.py` 与 `python -Xutf8 -B tests/clients/web/verify.py` | 1.99 / 15.29 | 0，三语、Web 锁定依赖构建及行为测试通过 |
| `python -Xutf8 -B tests/clients/gui/native.py gradle -PimSendInstrumentation=im.platform.client.plugin.SurfaceRuntimeInstrumentation assembleDebug assembleDebugAndroidTest --offline` | 54.60 | 0，沿用 [Android 隔离构建方法](clients.md)，执行 63 个任务，校验三份测试资产。保留既有打包和 Kotlin 警告 |
| `am instrument -w -e mode verifier -e samples fix im.platform.client.test/im.platform.client.plugin.SurfaceRuntimeInstrumentation` | 122.64 | 0，专用 API 37 模拟器，WebView 145.0.7632.218。安装 APK 字节一致，五个签名样包通过，仪器 PASS、ed25519=verified、结果码 -1。受控响应测试投票及进度，另覆盖 302、无效响应码 -1。安装前存在 surfaceflinger 与 nexuslauncher 崩溃记录，验证窗口无新增且系统进程号稳定，已关闭设备和专属 ADB |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` 和 `python -Xutf8 -B -m unittest discover -s tests/architecture` | 2.02 / 29.32 | 0，零违规，104 项中 Windows 跳过 1 项，保留 maxsplit 弃用警告 |
| `git diff --check`、`git diff --cached --check`、恢复脚本 Development 与产品提交后 Acceptance | 0.12 / 0.04 / 32.98 / 23.87 | 0，干净提交保持 review |

研究命令 `C-7c5525e4-e7b9-431e-8692-2d9cdfefb993` 和 `C-fd3c2c37-0dfc-4d23-9977-9df9cb0fc7fc` 对应修复前后群宿主回归，`C-117a3e2b-1616-40a3-b352-f96b71c38200` 和 `C-f08da6b0-3482-4d77-a8ff-d183b3b20d26` 对应 Android 构建和模拟器。外部 product 同级 `android-build-e2/inputs.txt` 哈希 `5a093a6ea52eadd8c46cc79bce801b0b3a1d9fdddca927eabbfb2a269a0a2274`，输入逐项与提交相符。应用及测试 APK SHA-256 为 `1e2131d95e127c5a2e55b51dff6727794643eddecdb2abe2caef13a314eed93c` 和 `caf58e0c99667fc4d7869282f19f9a6d42b4257b1ed5a3b7dbedb1671beb0df9`。`verifier/result.json` SHA-256 为 `d706036a310f2b6de35702f129ace5aa02610503155098955a9b65ee79cc7f50`。

### 界面证据范围

E1 真实代理交回空对象时，Web、Desktop 的原因仍是 wire，Android 仍是 schema。它们仍使用原确认阶段、原错误文本 `poll.unconfirmed` 和原详情的回退布局。三端组件布局、样式、翻译、来宾撤销及重新打开均未改变。E2 让网关错误进入同一显示状态。逐张复算 [Web](../gui/architect-web-e1.md)、[Desktop](../gui/architect-desktop-e1.md) 和 [Android](../gui/architect-mobile-e1.md) 两种后端的 `10b-unconfirmed.png` 与 `11-counted.png` 共 12 个 SHA-256，均与链接所列原始审批一致，命令 `C-2d168d0b-8bdc-424a-b132-e6d1f08c2cf9`。其余 100 张 E1 正式原图未触及本次输入分支。原审批仅用于这些未变的显示状态。本次是可执行受控故障验证，未注入真实网关断线或实拍 502。

修复后交回 /root 执行双后端 parity 并重做最终两项审查。未推送或同步，S4 OPEN，已验收主线保持 PR138。

### E2 后双后端复测和界面决定

干净提交 `ffc6a2b3bc0e6a9a50780a0544803552ffe29437`，保持外部 WABT 路径和 TLS 校验。`python -Xutf8 -B tests/e2e/parity.py` 首次运行 919.99 秒退出 0。Go 群 `0ed5a1a5-06db-49b8-931d-31a5729b5c92` 和 Java 群 `fa8befee-1594-4d2d-a7e6-89877f2e5747` 均为群修订 3、Poll 修订 6。两套后端的 Web 产物 SHA-256 同为 `5185b6b13c00675869e21090450cfc2a7e90fa9fde77848e06f3134f9a0047d6`，样包摘要与计数逐项相同。Echo 3 次执行产生 1 个动作，Poll 4 次执行、3 个动作、2 份存储，均无未清领取。两种纯 UI 的六项后台计数均为零。从 Go 备份恢复到 Java 后复核 16 个版本和两项独立故障。ADR-0004 延后项未计通过。研究命令 `C-e5b2be35-6115-454f-b6cf-6c86fcbc5239` 的标准输出 SHA-256 为 `6895960690f44ca79c4309e2c1816c510e5776067b3b5775cfe8955ba869f258`。

[E2 显示范围复核](../gui/architect-e2-impact.md) 由 /root/architect_edge 独立完成，收据 SHA-256 为 `dc92b7b7b33c5bb1f1348f7861510ebc9304b36289d0548f9f0283540f9229df`。在六份 11 步实测中，逐份核对原图清单与 Git 中的 112 张原始图像，直接复看未确认和重开后已计票两步的 12 张原图。E2 沿用这些状态与布局，按原审批范围引用。新产物的摘要用于这次双后端回归。既有截图对应各自标明的 E1 构建，未实拍 502 或超时。

## 独立验收恢复

外部收据目录为 `C:/Users/21441/.codex/visualizations/2026/12/21/01a29629-dc0a-78e0-a43a-40d967360b84/product/`，按完整候选 SHA 读取 `scope-<sha>.json`、`regular-<sha>.json`、`error-<sha>.json`、`integration-<sha>.json`。先由全新常规审查人检查候选，再由不同的全新专项人检查同一提交。任何修复后重做两审。通过后核对推送、PR 与受保护合入后的实际主线，验证同步与主目录原有工作未受影响后再收尾。研究记录单列，不替代上述过程。
