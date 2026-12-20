# LIFE 产品候选的本地验证

本轮以 PR135 合并提交 `86299ce958db84b3d31f5c95d71b23bde79b2c0a` 为基线。工作树 `H:/.codex/worktrees/u/IM-platform`，分支 `task/LOOP1-PLUGIN-LIFE-001`。前一轮的 [架构、数据库与契约验证](../freeze/verification.md) 和 [受保护集成](freeze-integration.md) 已接受。本轮没有改动公共契约、迁移或架构基线。以下是本地结果，尚不构成托管接受。

## 代码与职责

- `d5cf69bb` 的 Rust worker 与 Go、Java Plugin Host 在现有 token 领取和资源限制内实例化指定版本。健康检查使用独立的预检输入，不传事件，不开放桥接。原事件执行仍用原 ABI。
- `407ccf2d`、`93eb70dc` 的 Go 端和 `9cefc8ba`、`b983dc7a` 的 Java 端由 Gateway 沿用现有转发边界。Core 核查会话、有效群主、目标用途、同意、权限子集、签名和配对摘要，原请求的回执先于新操作检查。复用有序用户锁与群锁、群呈现修订和现有 Sync、Outbox。角色装配不持有业务状态。
- 仅对受管业务实例持久化调用领取。在操作受理与终态之间释放群和用户锁。提交暂停之前开始计时，5 秒内不能确认排空就不切版。排空后在同一存储上核对快照，不变换数据。选择版本和实例同事务切换。旧授权、旧实例、旧消息引用与既有 Action 身份均保留。
- 运维核对依赖 [受限启动指令](../../../../../tests/e2e/README.md)。旧调用终止与已发 Action 结果需有正面证据。没有自动清理、公开恢复入口或物理删除。只允许原操作及可核对的领取记录，操作结果不明时先按原身份查询，失败不覆盖后续提交。
- `2f09e7c5`、`7c5a9289`、`ae01526f`、`93eb70dc` 提供同组 HTTPS 向量、故障注入及测试路径分类。健康检查用启动陷阱和事件陷阱区分。新旧版本字节相同，按事件绑定版本发出不同的真实写入。切回后验证新版值、两个原回执、重启与卸载。逐成员核对通知。检查纯 UI 没有业务调用、授权撤销、已选版本、过期修订、原操作去重、停用期和初装前不补发。
- 真实旧调用的结果事务被临时触发器延迟。另用可确证未启动的持久领取验证超时、其他群的业务安装和并行 IM。这个夹具不证明真实进程已终止。另在审计提交阶段逐次拒绝受理、快照、切换和恢复，核对原子回退、暂停、撤销旧授权后恢复拒绝与再授权后的恢复。Go 的 PostgreSQL 协议测试还真实截断受理提交回复，验证 503 后原身份重查。双端 HTTP 测试放弃已提交响应后先读原回执再重发。

## 命令与结果

| 命令 | 观察 |
| --- | --- |
| `python -Xutf8 -B tools/verify_frozen_architecture.py` | 退出 0。规范哈希、PDF 来源与决定匹配。 |
| `python -Xutf8 -B -m unittest discover -s tests/contract/group` | 退出 0，47 项通过。 |
| `python -Xutf8 -B -m unittest discover -s tests/ci` | 退出 0，43 项中 39 项通过，Windows 符号链接权限受限的 4 项跳过。 |
| `python -Xutf8 -B tests/e2e/test_parity_failures.py` | 退出 0，4 项通过。 |
| `python -Xutf8 -B -m unittest discover -s tests/architecture` | 退出 0，104 项中 103 项通过。Windows 执行 junction 用例，跳过 POSIX symlink 用例。 |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 退出 0，零违规。 |
| `cargo test --offline --locked --target x86_64-unknown-linux-gnu -- --test-threads=1` 8 项通过 | 模块实例化、受限健康检查和事件隔离。32 次模拟 Core 与真实 worker 的宿主探测均符合预期，无桥接调用。 |
| `go -C backend/go test ./...`、`go -C backend/go vet ./...` | 退出 0。普通模式和 PostgreSQL 16、NATS 实测另记。 |
| `DB_TEST_ENABLE=1 go -C backend/go test -race -count=1 -json ./...` | 在 `93eb70dc` 使用 Windows CGO、PostgreSQL 16.14 与 NATS 2.10.29，94.5 秒退出 0。含子测试 351 项中 350 通过，4 个 LIFE 用例全部通过。TestJavaAuthProfileHost 仅在 Java 专用流程运行。 |
| `mvn -o -B -f backend/java/pom.xml -Dim.build.dir=<外部目录> package` | 5 项通过，打包成功。内存输入探针 37 项通过，不计作鉴权验证。 |
| `python -Xutf8 -B tools/verify_java_im.py --build-dir <外部构建目录>` | 在 `b983dc7a` 上退出 0，69.09 秒。Java、Go 各 35 组交互及 8 项事务向量，两次消息验证、双向同库切换和 Java 未确认重试通过。 |
| `python -Xutf8 -B tests/e2e/parity.py` | `b983dc7a` 完整重跑退出 0。两端 LIFE、旧 Wasm、Registry、呈现、渲染、历史、同一 WebClient 与 IM 通过。Go 备份在 Java 核验 16 个版本、两项独立故障，项目资源已清理。Web 产物均为 `a5cf1f0d5f54d835331c55ac3071892982751173be9a3f2cf482558b8197c0bc`。 |

## 故障及边界

- Go 初次隔离容器无 C 编译器，数据库竞态验证改用 Windows CGO 与同版本独立数据库。一次共享故障注入的 PostgreSQL 函数定界符拼写错误已修正。原失败保留，仍按原断言从头重跑。首次只验证切回后旧数据，补测新版实际写入和真实旧调用排空后才计入产品证据。
- 实施期只读复核发现延迟提交回复可能重开排空预算、旧版授权撤回可能影响 Core、资格与冲突检查顺序不符及会话失效后无法记录暂停。双端均已收紧并保留失败原因。确认拒绝保持暂停，未知异常继续传播。Go 本地隔离环境加测时 24 次原有并行 ACK 与投递样本的 P95 为 485 毫秒，仅作本机观察。
- 并行两套 Compose 时 Java renderer 与另一次 Go Registry 连接在 TLS 握手超时，保留失败并改为串行。首次串行对照在 Java 成员拒绝响应的统一文案处失败，LIFE 权限拒绝改用既有 Registry 错误，原断言未放宽。 一次串行重测在最初的可信网关 HTTPS 健康探针发生 TLS EOF。保留失败，按原验证流程重跑，未扩大可重试范围。Java 本地 JDK 25.0.2，托管使用 JDK 21。
- ADR-0004 延后的好友拒绝用例不计通过。未执行永久删除、转换迁移、正式样包验收或 S4 Gate。Java 只读诊断曾遇 Recorder 写锁，等在途命令完成后重试并校验 124 条事件。外部研究轨迹与产品接受证据分开保存，早期记录中断见 [冻结集成](freeze-integration.md)。

## 审查与集成

外部目录 `C:/Users/21441/.codex/visualizations/2026/12/19/01a28dcd-157d-7123-be97-5095fd26053a/`。实施输出 `host-results.json`、`go-results.json`、`java-results.json`、`im-results.json`，摘要与版本见各自收据。Go 竞态与 Java 双向切换外部运行 `R-LIFE-1220-im-probe-01a28dcd` 已校验 58 个事件。协调运行 `R-LIFE-1220-resume-01a28dcd`。以本次 review 最终 40 位提交号查找 `regular-<sha>.json`、`error-<sha>.json` 与 `integration-<sha>.json`。常规审查通过才启动独立错误专项，两份同提交收据齐全才可向 GitHub 提交。主线验收及安全同步前不结项。

## 常规独立审查 ed8194b1 与修复

/root/regular_ed8194b1 审查 `86299ce958db84b3d31f5c95d71b23bde79b2c0a..ed8194b1d148096374d893f4892359d5eda9f68e`，覆盖 38 个路径，结果 FAIL，未执行专项或推送。外部收据 `regular-ed8194b1d148096374d893f4892359d5eda9f68e.json` 的 SHA-256 为 `927b47d7b6f58f5cf0fba217cb174554e7855569ebe474ac15d026745e226406`。记录器已校验 98 条事件。

审查确认四项问题。Go 的会话撤销可能被二次恢复错误覆盖，Java 的查询未受排空剩余预算约束，长小数形式的整数修订解析存在差异，双端缺少不同请求同修订竞争、失效会话、超出制品权限及跨类型换版等反例。

全新修复人 /root/fix_ed8194b1 在原工作树交接。Go 修复提交 `096442e20112d6c0e0fe64140d37911058931f16`。外部 `im_probe.py go-race` 核对已提交 Go 树，PostgreSQL 16.14 七次迁移与 NATS 2.10.29 启用，`go -C backend/go test -race -count=1 -json ./...` 91.33 秒退出 0。含子测试 350 通过，1 个 Java 专用宿主留给双向切换流程，4 项 LIFE 通过。原输出 SHA-256 `38e5cd311cccde0cb430ec3330ee9d29e9c3d8d23b92a89fc7a8cf3107c43819`。前置检查曾因 Go 未提交停止，另一次 NATS 初始 INFO 未收到。两次均未开始测试，新隔离容器重测后已清理。

Java 修复 `5962825a` 以剩余预算限制同一只读 JDBC 轮询，包括建立连接。只使用既有 JDK，虚拟线程用于中止阻塞读取。原探针剩 200 毫秒的 1.4 秒查询在 200 毫秒结束，补测 400 毫秒预算的阻塞握手确认关闭。其他内部异常原样传播。LIFE 数字词法限制对齐 16 KiB 请求边界，保留原 Presentation 拼写和重复字段拒绝。

共用测试提交 `bc475e7ab663b9a5f9e9e078fc35ee4c9342e165`。排空期间真实 Desktop 会话退出，验证两端 401、原请求的 AUTHORITY_LOST 审计、拒写和原值不变。另覆盖同插件跨类型拒绝、超出制品声明的业务权限、并发修订冲突、长小数和指数形式的整数重放及非整数拒绝。修复运行 `R-LIFE-fix-ed8194b1` 的 69 个事件已校验，外部目录 `fix-ed8194b1-research`。

- `python -Xutf8 -B tests/e2e/parity.py` 首次 29.485 秒在初始 TLS 探针收到 TLSV1_ALERT_INTERNAL_ERROR，退出 1。清理后同命令完整重跑 886.234 秒退出 0，原 Web、IM 与 16 版本恢复及全部 LIFE 向量均通过，ADR-0004 仍延期。原输出 SHA-256 `04fc5a44d0da940ac79645421774426f42b4b2f7f6bd11fa8f91a5a8419e0d6d`。
- 原双端失败处理 4 项通过。全架构检查零违规，架构 103 项通过，跳过 1 项平台用例。提交后 `im_probe.py im` 在 `bc475e7a` 复跑 Maven verify 5 项均通过，`tools/verify_java_im.py` 67.94 秒退出 0，组交互 86 项、消息验证 2 项、同库切换 2 项、未确认重试 1 项。原输出 SHA-256 `99e7b1d5b6527eb55c511860e51bae8b8b32f0139993d997e538cbdef168953f`。

## 候选 ef0f5577 的两审与专项修复

同一范围 `86299ce958db84b3d31f5c95d71b23bde79b2c0a..ef0f557718d11bf8bd073eb08805778bcf94b6bc`。常规独立审查 /root/regular_ef0f5577 通过并复核 R1–R4。错误处理专项 /root/error_ef0f5577 对 38 个路径分别检查，保留 172 条处理记录，结论 FAIL。该候选未推送。收据及 SHA-256 如下。

- `regular-ef0f557718d11bf8bd073eb08805778bcf94b6bc.json` 为 `c994f37ccea14c1f21b7ac057c96216a122f3b95722da70d24dcb072a3c1b541`。
- `error-ef0f557718d11bf8bd073eb08805778bcf94b6bc.json` 为 `1462c1b4754fb83c517988277d1379de90cafa9207e26ff2a99bf9cb2ab343d6`。

专项指出两处问题。预检汇总丢失具体宿主结果，旧包在健康检查与最终核验之间受损时 Go 未写恢复失败的审计。全新修复人 /root/fix_ef0f 负责两端处理和相应回归，未改公开契约。

Go 提交 `907776d8540d3e2813bb6448dcebd9413201cde9` 与 Java 及共用测试提交 `8600f4ac44aab5f7ae53fa626ee755ce69af49cc` 仅保留已知的预检类别，分别记录目标和旧版原因。拒绝、损坏与会话失效按确认的类别处理。复核发现旧包损坏时在原操作下审计并保持暂停，保留内部未知错误与审计失败。修复运行 `R-LIFE-1220-fix-ef0f-01a28dcd` 已校验 72 个事件，首次 PowerShell 转发失败后改用同一记录器的 Python 入口。

- `go -C backend/go test -count=1 ./...`、`go -C backend/go vet ./...` 和实际 PostgreSQL 16.14 的 5 项 LIFE 全过。外部 `im_probe.py go-race` 重跑全量数据库竞态，89.61 秒退出 0，352 项中 351 通过，Java 专用用例单独运行。旧包在健康检查后丢失由 Go 实库与模拟宿主复现。原输出 SHA-256 `68321b3c87eedf7e29e9cf3b93b42566c522031a945c37229027249756b29c79`。
- Java 原因探针分别核实宿主各结果、拒绝、401、403 和损坏，未知结果抛出异常。外部 `im_probe.py im` 在 `8600f4ac` 复跑 Maven verify 5 项通过，`tools/verify_java_im.py` 66.52 秒退出 0，双向切换与未确认重试通过。4 项双端失败控制通过。架构检查零违规，103 项通过，1 项平台跳过。
- 在 `8600f4ac` 运行 `python -Xutf8 -B tests/e2e/parity.py`，902.656 秒退出 0，协调记录第 461 项，命令 `C-7a546101-891d-46dc-8570-5400f1e6e1cf`。同组双端验证现有 ABI 不兼容、启动陷阱、撤销旧授权对应的不同诊断，以及真实撤权、修订竞争、跨类拒绝、原 IM 与 16 个版本备份恢复。两套 Web 哈希均与初测相同，ADR-0004 仍延期，两个专有环境已清理。
