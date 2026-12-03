# Wasm 产品接入及本地验证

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
