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
