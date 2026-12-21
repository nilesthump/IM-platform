# Java 业务插件与双后端验证

工作树 `H:/.codex/worktrees/u/IM-platform`，分支 `task/LOOP1-PLUGIN-FIX-001`。/root/java_mapping 从干净的 `423714c48029bd500e36f8d47a85eb6c281fa163` 接手。产品提交 `a6d2feccde42564e0fe6a7a846a09423c6741df6`。Recorder `R-FIX-JAVA-01a29629`，父记录 `R-FIX-01a29629`。此前只读核对单列为 `R-FIX-MAP-JAVA-01a29629`，其启动读取早于记录，按恢复模式标记。研究记录与产品验收分开。

## 范围和依据

按 §2.3、§3、§8、§9、§10、§11、§20 和 ADR-0014、0017–0022 延用已有 JDK、Spring JDBC、Jackson、PostgreSQL、签名卷与 Rust worker。无新增依赖、公共协议、部署角色或数据库变更。使用[现有样包与摘要](fixtures.md)，双后端运行同一 [TLS 脚本](../../../../../tests/e2e/fixture_tls.py)。

- Gateway 仅代理已定义的 Poll 和消息加载路径。CoreAuth 只做现有 Session 验证及职责派发。Registry 2.2 单独控制新写，原有格式保持。完整配对只验一次再按用途提取，UI 资源仍限签名清单内的允许文件。消息加载按原消息和实例修订逐文件重验，群呈现另按已选修订校验。
- Lifecycle 仅按已签名声明的显式子集建立格式 3 授权。切换版本时重建定向投票订阅边界。Poll 先锁群再核对原消息、发起人、成功回执和当前实例。逐次核对用途、成员、权限、摘要和制品。先查本人原请求，再判一人一票。受理、私有事件、来源及审计同事务，事件载荷为空，消息 Outbox 的发布器不会广播投票。
- WasmDispatch 从可信制品选择受限邮箱。WasmBridge 按原事件复核，WasmResult 复用事务、存储额度和收据。消息内部请求号与 Action 身份分离，PLUGIN 行和唯一 message.created 同事务，WSS 与既有 Sync v1 均投影回退 TEXT，保留旧端连续读取。仅成功计票收据参与汇总。键冲突不得覆盖。Plugin Host 仅监督进程并验证受限文档、精确数值与关联回复，无 Core 导入。
- 既有公开错误边界只把已确认失权或损坏记为拒绝，投票冲突与重放各有审计。审计写入、校验或未知内部错误导致操作明确失败。仅事务管理器确认提交阶段连接丢失（08006/08007 且无应用异常）返回 503，按原身份核对。延迟约束拒绝仍为 500。保留消息序列化失败的原始原因，宿主收到格式或身份错误的回包终止本次处理。

## 本地检查

在仓库根用 Windows PowerShell 和外部目录运行，Maven 3.9.15，JDK 25.0.2，编译目标 21。双后端运行时临时将外部 `wabt/node_modules/.bin` 加入进程 PATH。

- `python -Xutf8 -B tools/verify_frozen_architecture.py` 和 `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` 在干净起点退出 0，Java 产品提交后干净恢复同样退出 0。未提交阶段 `-Mode Development` 退出 0。
- `mvn -B -f backend/java/pom.xml "-Dim.build.dir=$rs/java-build" verify`，`$rs` 为本轮外部研究目录。首轮 5 项和增加测试后的两轮 12 项退出 0。7 项新增测试覆盖原金样、格式隔离、重复与近似选项、补充平面字符长度、失真身份、违规标志、修订与提交故障区别。另在 backend/go 执行 `go test ./...` 和 `go vet ./...` 均退出 0，测试使用本机缓存。
- `python -Xutf8 -B ci/check_architecture.py --scope all --json` 首次退出 1。SRC-04 指出 CoreAuth 的包通配符导入覆盖新增的 PollTest。改用显式生产类导入后同命令退出 0。未改变检查器。 `python -Xutf8 -B -m unittest discover -s tests/architecture` 退出 0，共 104 项，Windows 跳过 1 项 POSIX 测试，不算通过。
- `python -Xutf8 -B -m unittest discover -s tests/contract/group -v` 共 55 项，`node contracts/plugin-api/verify-registry.mjs` 和 `pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` 均退出 0。
- 专用无外网 PostgreSQL 16 容器及同网络命名空间内的迁移镜像，挂载只读契约和数据库测试目录。启用 DB_TEST_ENABLE=1 执行 `python3 -Xutf8 -B -m unittest discover -s tests/database -v` 退出 0，23 项通过。已停止并自动清理专属数据库。

## 双后端回归

`python -Xutf8 -B tests/e2e/parity.py` 首轮退出 1，约 485 秒。Go 全部样包通过，Java Dockerfile 第 12 行执行 Maven package 时远端结束 TLS 握手，下载 plexus-archiver 4.9.2 失败。构建日志 `z0492z9v3zxffk6uw6kmnlv68`。原网络与证书设置下 `docker compose --progress plain -f deploy/compose.yaml --profile java build core-java` 重新构建退出 0。

第二轮同命令退出 0。两次 Web 构建摘要均为 `5c1ba4d54e1456e981e073dde05d807dbfd01e52d4107dfb25ab2251215a706e`。在成功轮次中，同一制品依次连接 Go 与 Java，摘要保持不变。Go 群 `0637b4cb-abfc-499d-bf27-ba4c05cd86e1`，Java 群 `a7057a83-ebe7-4924-9a55-3f1e40aea9aa`。两套服务均从实际 HTTPS/WSS 入口完成签名登记、群授权、安装、启停与升级，群呈现修订 1、2、3，Poll 最终修订 6。五份摘要均与[样包记录](fixtures.md)逐项一致。

| 各后端实测 | 已登记后端数 | 订阅 | 观测时在途 | 执行结果 | 成功 Action | 私有键 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 声明式 | 0 | 0 | 0 | 0 | 0 | 0 |
| 自定义 | 0 | 0 | 0 | 0 | 0 | 0 |
| Echo | 1 | 1 | 0 | 3 | 1 | 0 |
| Poll 含升级版 | 2 | 2 | 0 | 4 | 3 | 2 |

两种纯 UI 不具备服务端模块，安装路径不预检 Wasm，扫描仅接收 BUSINESS。上表为实际数据库观测，不把某时刻无在途任务当作独立的载入计数器。Echo 只回一条，自己的非命令回复没有再产生 Action。Poll 原消息单独绑定，脚本一次性读取，拒绝后端模块。两成员各成功一票，各选项计一次。并发同键、改票、另键、跨群、伪身份、用途撤回、减权、延迟审计失败回滚、丢失响应后重试、旧消息换版失权和连续分页回退均通过。切换后从 Go 备份向 Java 恢复 16 个制品版本并验证两个故障。并行 IM 的 24 个独立 WSS ACK 与送达样本各自 P95 为 Go 479.22 ms、Java 515.61 ms，限本次功能环境。两个专用 Compose 项目均完成清理。ADR-0004 原有 friend-add-authorization-denied 仍延期，不算通过。尚无三端真实 GUI 验收结论。

## 交接

仅本地提交。未推送、未同步，产品常规及独立错误专项均待最终提交，S4 OPEN。已验收并同步的主线仍为 `9bf6e7b2302c030b6bb7c77d72ac22abba92525e`。未改动主目录个人工作。下一步由 /root 接管写权，组织两个实际 profile 的三端 Chat 测试、原始截图和独立 Architect 验收。
