# Go 参考实现与本地验证

2026-12-21。单一写入者 /root/go_reference。在已附加工作树 `H:/.codex/worktrees/u/IM-platform` 核实 Git 根与分支 `task/LOOP1-PLUGIN-FIX-001`，起点 `b9df464ae768fabf11a93da3ace74bbf5db11d95`。本次 Go 产品提交 `1fba3655f375b27762d13a6c11f8bd1f611f194a`。最后已验收并同步主线 `9bf6e7b2302c030b6bb7c77d72ac22abba92525e`，见[冻结集成](freeze-integration.md)。产品未推送、未同步、未接受，S4 OPEN。后续工作仍归本任务，原主仓库改动未触碰。

## 接入

- 复用现有服务、库、迁移至 0008、制品卷与签名清单。Gateway 只代理，Core 负责会话、资格、签名、实例、存储事务、授权与审计。Plugin Host 只在 Core 派发时选择受限邮箱，并校验事件与回包。无新增服务、依赖或公共契约。
- `IM_REGISTRY_22_WRITES` 在 Core 默认 false，显式 true 才允许新登记。关闭后保留原登记重试与资格读取。受管理 2.2 只接受格式 3，按授权逐项启用。撤回时先按生命周期停用目标实例并核对未决调用，保留历史。不得仅关闭登记开关后回退数据。
- 保留旧版 TEXT 发送与来源。2.2 只允许群成员原始 TEXT 事件创建 PLUGIN。插件输出不能创建投票。单一 Outbox 与原回退文本沿用现有 WSS、Sync 及历史逻辑。客户端用同一请求号提交 TEXT 时核对持久类型。业务会话与消息授权相互独立，每个加载和 UI 文件请求复核同版签名内容。受限来源不交付后端模块。
- 真实投票使用群锁和实例锁，按成员、群和请求身份先查原票，再核对每人每条最多一票。受理、空载荷私有事件、原始成员绑定和审计同事务。Wasm 只能用事件 ID 确认原选票，使用已有配额和实例锁写入私有键、回执和审计。汇总只查成功收据。停用、订阅关闭或换版后旧票不再派发。
- 未知异常返回操作失败。只把可识别的提交回包丢失投影成 POLL_UNCONFIRMED，调用方原身份重试。数据库延迟拒绝不当成成功或 503。Wasm 未确认提交继续保留原声明，沿用现有运维核对机制。测试以真实 PostgreSQL 截断 CommandComplete，核对另一连接下已提交结果与原身份重放。

## 命令与观察

以下仅作本地证据。命令从工作树根执行，除非另有说明。Recorder 运行 `R-FIX-GO-01a29629` 的父记录为 `R-FIX-01a29629`。首次注册把研究路径放在子命令前导致参数解析失败，已纠正并成功注册后启动。未编辑研究记录。

| 范围 | 命令 | 退出与观察 |
| --- | --- | --- |
| 基线与恢复 | `python -Xutf8 -B tools/verify_frozen_architecture.py`、`pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 0，核实正文和 PDF，起点和 Go 产品提交均干净。修改中另以 Development 退出 0 |
| 架构 | `python -Xutf8 -B ci/check_architecture.py --scope all --json`、`python -Xutf8 -B -m unittest discover -s tests/architecture` | 0，零边界违规。104 项中 Windows 跳过 1 个 Linux/POSIX 符号链接用例，不计通过 |
| Go | 在 backend/go 执行 `go vet ./...`、`go test ./...` 和 `go test -count=1 ./...` | 0，Windows Go 1.26.6，未启用数据库的项目另行验证 |
| 新旧 Core 集成 | 在 backend/go 设 GOOS=linux、GOARCH=amd64、CGO_ENABLED=0，执行 `go test -c -o $out ./core`。使用无网络一次性 PostgreSQL 16 容器，DB_TEST_ENABLE=1，在 backend/go/core 的等价相对目录执行 `/fixgo.test -test.v -test.run 'TestPoll\|TestWasm\|TestLifecycle\|TestRegistry' -test.timeout=180s` | 0，真实事务、跨版拒绝、消息投影、重放、四个并发提交、审计失败回滚、提交回复丢失、撤权、伪造、隔离、配额、保留和重启。宿主预检响应为测试桩 |
| 迁移 | 同型隔离数据库内，DB_TEST_ENABLE=1，`python3 -Xutf8 -B -m unittest discover -s tests/database -v` | 0，23 项 |
| 契约 | `python -Xutf8 -B -m unittest discover -s tests/contract/group -v`、`node contracts/plugin-api/verify-registry.mjs`、`pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` | 0，55 项群测试、2.0 至 2.2 注册向量和 HTTP 基线 |
| 部署 | `docker compose -f deploy/compose.yaml --profile go config --quiet`，以 UPSTREAM=gateway-go:8080 挂载 deploy/Caddyfile 到 caddy:2-alpine，执行 `caddy validate --config /etc/caddy/Caddyfile` | 0，配置有效 |

隔离数据库容器沿用本机 im-db-review-runtime，镜像 ID `sha256:41edbe436dfd3d31b4e894b124a287d7c47ec3a9c49230824ee6a6e7ab11b961`。只读挂载契约、测试程序或数据库测试，postgres 用户在 /tmp/fixture 内初始化独立数据库。未扫描、改写或清理其他服务。首次 Go 集成测试误用 2.0.0 调用 2.0.1 样包，授权拒绝符合预期，保留为反例。随后修正测试的字段数断言，现直接比对金样字段集合。最终两次测试均通过。

## 待验收

接入真实 Echo、Poll 签名样包并扩展 TLS 回归，在 Go profile 运行 `python -Xutf8 -B tests/e2e/go_tls_messaging.py --profile go`。测试服务启用 `IM_REGISTRY_22_WRITES=true`，旧开关独立。随后做三端实测、Java 等价验证和双后端回归。产品未经两项全新独立审查与托管验收，禁止推送。 使用真正 Wasmtime、用户确认、隔离加载及现有回归复验。三端截图、Architect 判定、最终 SHA 常规审查和独立错误专项均未完成。托管 CI、受保护集成、实际主线和安全同步均待执行。
