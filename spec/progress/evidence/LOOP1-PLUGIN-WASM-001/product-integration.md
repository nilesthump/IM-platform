# Wasm 产品接入及本地验证

最终本地产品提交为 `89c75bc266e6fbec5ea0614300b5586a0d48ac6d`。在相同制品、完整 Web 客户端、两套真实部署和 PostgreSQL 备份切换下，`python -Xutf8 -B tests/e2e/parity.py` 完整退出 0。本次两个 profile 都通过了精确额度与历史超额恢复。各 24 条并行消息确认、送达和落库，P95 为 Go 485 ms、Java 531 ms。可用命令 `C-3432e2e5-d85f-43a9-96e6-7bb10930eed3` 核对[原始 stdout](product-parity.txt)，SHA-256 为 `6241f42f75ca15a49b1e80a3ed40d2ee61a070b77ff19ba0bb2086288f756b0b`。本记录交给独立审查，以受保护集成和实际 main 验收结果确认任务状态。

任务分支为 `task/LOOP1-PLUGIN-WASM-001`，主目录已独立验收并同步至 `05870afe28269ed5cfa2a40e535a27df515c09d8`。以下为工作树中的产品开发记录。

| 提交 | 交付 |
| --- | --- |
| `9042ac79ec947e08ea3502b7d9cf132f0f02e03e` | Rust worker、执行计量、来宾 ABI 和六项子进程测试 |
| `7444be6f5cd65c42272e9266239ee5d3df6dcc8d` | 两种 Plugin Host 的生产镜像及 CI 路径选择 |
| `ac4b8db02809d1b9d9cc20401c490b0c2becdd2c` | Go 事件绑定、逐次鉴权、动作事务、审计、结果与监督 |
| `c2816247217dfde46be6ae44b7d3f41edf21cd7f` | Java 事件绑定、逐次鉴权、动作事务、审计、结果与监督 |
| `55723ec9aaf4d341988eeb050b7891a5698fd894` | 真实 Registry 与 HTTPS/WSS 的 Wasm 回调场景及并行 IM 探针 |

两个实际 Plugin Host 镜像中的 `/usr/local/bin/im-wasm-worker` SHA-256 同为 `86a3cca1082f216a5fb4f4e693789d12555cae4c2275f41d45ca5f5603fb6e61`。两个镜像分别执行冻结的 callback.wasm，各完成一次成员 Query 和一次发送消息 Action 的协议往返。此处响应由测试宿主提供。

PostgreSQL 16.14 UTF8 禁网容器执行 `DB_TEST_ENABLE=1 python3 -Xutf8 -B -m unittest discover -s tests/database -v`，16 项全部通过，耗时 23.833 秒。Plugin v1、Registry、实例授权和 Wasm ABI 的 Python/Node 校验均通过。Go 接入后的旧版实际消息场景通过 TLS、消息 ACK、Outbox、接收方送达、回滚、撤权与 Registry 检查。Java 离线 Maven test 编译 22 个生产源文件、14 个测试源文件，执行 5 项测试全部通过。

Go 的真实数据库测试执行了旧授权、PUBLIC 撤权、存储参数、逐次审计、分页、幂等与三次违规后的停用和 Owner 通知断言。旧群测试清理阶段的 DELETE 触发 0004 的不可变来源外键（23503），该命令整体失败。Go 测试运行 `R-GO-DEC03-2228` 中命令 `C-f74a8a10-b6bd-41ff-b4fd-a7cc1c892999` 的输出 SHA-256 为 `c3122986054bdd37f8f7ba11804f7052be44fa2b1a892fae6134f7de100d5d70`。Human 于 2026-12-03 批准只在三个列入 Task Spec 的旧 Go 测试文件内调整测试数据清理。保留全部业务断言和生产来源绑定。

当前候选待双端完整端到端回归、精确 SHA 双审、CI 与受保护同步。研究运行 `R-WASM-CONTINUE-03` 位于本机临时研究根 `wasm-coordinator-1203-2228`。

## 第一次双端业务验证

`448e410bc3c734a482a2f2a608c76295b5c440f6` 将获准的三个旧夹具改为各自的临时 schema。每个 schema 运行正常迁移，测试结束核实回收。PostgreSQL 16.14、NATS 2.10、Go 1.25.14 下 `DB_TEST_ENABLE=1 go test -count=1 ./...` 全部通过，结束时没有遗留测试 schema。记录为 `R-FIXTURE-GO-2228/C-0c03cee7-6e3b-4b05-bda0-0986dd2000e5`。

`fcfed4c9a15aed0d62a5a8aee217d40e7e9010e7` 将并行消息移至独立 DIRECT，按真实接收者核对插件发送的 TEXT 和 Outbox，并检查每行重放审计的事件、操作、身份及请求键。`4047342f58fe2ca05f730c7d6ce74afbc5a40d04` 在 Go 对实例加锁后检查是否已有执行结果，以免扫描过时导致来宾再次进入。真实数据库回归 `R-FIXTURE-GO-2228/C-a6878cb2-bcd1-468b-9c74-1ad3f2349fb1` 通过。

`python -Xutf8 -B tests/e2e/go_tls_messaging.py --profile <go|java>` 在本机 Docker Desktop 中分别执行。两端从正常 Registry 加载同一签名包 `80a0010ba02591a7f9cc31d20834500ec5fddee2e43dd715a0a1e1a53ec5c8e2`。分页、授权恢复、撤权重试、逐次拒绝审计、内存增长违规、成功清零、第三次停用及 Owner Sync 均通过。下表延迟从公开 WSS 发送计至另一个成员收到消息，包含 ACK 等待；每个请求与单条持久消息和 Outbox 关联。

| Profile | 消息确认、送达及落库 | 本机 P95 | 原始 stdout SHA-256 |
| --- | --- | --- | --- |
| Go | 24/24 | 484.00 ms | `8cf27360c53a65281a8bd582589b1b6fd5e441eb2835818eb7a5bcf5553c4b9c` |
| Java | 24/24 | 516.00 ms | `654e415a8d8ea506067914cd8029c4ebe1d8f259a4f5b4f08801316f4ebe9633` |

Java 另一次运行中，首个发送事务 970 已提交，worker 在 UTC 08:37:59.664 收到回复时超过调用截止时间。Core 记录交付未确认，再用同一事件、操作和请求 ID 核对回执。事务 980 和 981 分别审计 replayed，事务 982 记下唯一成功结果。实际只写一条消息、一个回执。旧测试曾断言总尝试数必须恰好两次；更新后仍要求第二次为 replayed，额外审计必须是同一已提交操作的重放。实际 Java 冷构建的 Maven 阶段曾耗时 477.1 秒，超出本地编排单次 300 秒时限。预构建完成后用原镜像重跑通过。Windows Compose 元数据文件占用的一次失败在独立临时目录中重跑；Windows WABT 包经文件输出取得完整二进制。

`python -Xutf8 -B -m unittest discover -s tests/contract/group` 29/29 通过；`tests/architecture` 运行 99 项，98 项通过、1 项按平台跳过，`tests/ci` 运行 43 项，39 项通过、4 项按平台跳过。分离 CI 安装编译器的步骤后，既有 runner 检查通过。`verify-loop1-ctrl-002.ps1 -Mode Acceptance` 在提交干净的 4047342f 通过，`ci/check_architecture.py --scope all --json` 无违规。

## 实际运行时的边界

提交 `f2b079c7d66e21bc6bc2e861a40c8cab9dcd98e6` 的锁定 Linux 构建运行 8 个子进程测试，全部通过。四种不兼容的 import 声明（数据库、文件、网络、外部内存）全部在加载时被拒绝，获准桥接可加载。一个常驻进程的第二次调用取得全新私有内存。真实 worker 的地址空间软、硬限制均为 512 MiB。冻结来宾的 12 次编译耗时 13.158–20.233 ms，双回调执行耗时 0.721–1.673 ms；第一个编译样本包含进程初始化。观察到的虚拟内存峰值为 162864 KiB，常驻内存峰值为 22880 KiB。此项测量以固定响应取代真实 Core。

同一有限数值计算在正常 CPU 下五次成功，执行 4.590–5.977 ms；只调整容器 CPU 配额至每 20 ms 分配 1 ms 时，五次均报告来宾超时。同受调度限制的观察进程在 80.202–137.750 ms 收到结果。可信桥接晚回复则通过独立用例确认基础设施故障。工作负载、原始命令和输出保存在[运行时资格验证收据](runtime-qualification.json)，SHA-256 为 `86fcbcecd11ec4cb1f36b6235127dc9a94bf27dad9c659fcd3e19d63bc5c8a13`。

## 私有状态配额

提交 `de403d4b7b349fc7df2a07a4e4bb7f23acc0234f` 增加 4 MiB 边界用例。签名包 SHA-256 为 `1a10e4d08d81d23343c5891b52805645cf593ddb8c5aee463e5aeaccbc281b4c`。一次 Go 端到端在边界处成功提交，继续增长被拒绝并记审计；历史超额状态可持平、缩小和删除。该次运行使用和提交内容产生相同制品的内存草案。真实 parity 在同键超额写入时记录了 24 条 limit 审计，原测试的尝试次数断言失败。提交 `dd9323543bb4fb4494e8e4cb3bb5a2e7d410a6fa` 核对事件、操作、身份、请求键、固定来宾的最少尝试数及结果顺序，逐事件核验违规计数。每次确实发生的重试必须留下独立审计。

该断言修复后的 `python -Xutf8 -B tests/e2e/parity.py` 退出 0。两端使用相同的签名包及同一构建的 Web 客户端（SHA-256 `58bc0ef831639eecea2a71fec77db588a5b32a93e13efe05b96aebcb6b017577`），通过 4 MiB 上限、旧数据持平/缩小/删除、权限及消息场景。各 24 条并行 IM 均确认、送达及落库，Go P95 469 ms、Java P95 531 ms。Java 还从 Go 备份恢复了 12 个版本，并核验两种独立故障。

`89c75bc266e6fbec5ea0614300b5586a0d48ac6d` 的核心 SQL 在实例行锁内先检查目标键的实际字节数，只对增长写入汇总其余数据。对已有超额数据执行等长或缩小操作的旧 SQL P95 约 17 ms。新 SQL 在 PostgreSQL 16.15 UTF8 上的执行计划均显示汇总运行 0 次，Go P95 为 0.031/0.034 ms，Java 为 0.029/0.035 ms。恰好达到边界和恰好超过边界的查询 P95 为 13.877–14.384 ms。LATIN1 数据库另外验证含 é 的键和值均按 UTF-8 字节计量。两端 SQL 共 18 组，每组 30 次。5 条授权语句在容器内 TCP 往返合计 P95 为 1.262 ms。数据库计时不含容器间 HTTP、worker 管道及运行时调度，未将 24 次重派归因于单一阶段。[完整測量 SQL](quota-postgres16.sql)和[逐次原始结果](quota-postgres16.txt)由 `R-QUOTA-PG16` 生成，原始输出 SHA-256 `a3e2074820415412aa8ec6791798e8a8327d95d93a7e1216b3f62c91b3677c8b`。
