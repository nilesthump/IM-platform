# Registry Core 本地验证

产品提交为 `349a5a8dfc4a6416ea09def1f14570503167bd31`，分支 `task/LOOP1-PLUGIN-REG-001`，已接受父提交为 PR116 actual main `21b9e363b005f48d5a8c61abca8dd144fb1715f8`。/root/registry_product 为唯一产品写者。PR116 的契约、0003、旧 v1 及前序迁移均按接受版本使用。产品候选需要新的常规独立 Review、另一名错误专项审查、托管 CI 和主线集成。

## 实际运行

在 Windows 主机的独立 Linux Compose 测试项目中按下列顺序运行。命令中的临时目录存放两个相继运行之间的数据库/卷快照，使用经验证的 Caddy CA。命令退出码、时长、标准输出哈希和首次失败的错误输出见 [TLS 执行记录](product-runs.json)。

1. `python -B tests/e2e/go_tls_messaging.py --profile go --registry-handoff C:/Users/21441/AppData/Local/Temp/reg-final-handoff-01a22c11`，退出 0。
2. `python -B tests/e2e/go_tls_messaging.py --profile java --registry-handoff C:/Users/21441/AppData/Local/Temp/reg-final-handoff-01a22c11`，退出 0。

两端各运行 28 种包负例、20 步登记与 25 组获取向量。内容负例采用公开 RFC 8032 测试密钥，逐项重算文件哈希、签名及包哈希，只保留该负例要验证的错误。测试核对原始 201 回执、授权精确版本读取、撤销会话与签名密钥、多主体绑定、当前空间授权、并发与撤回新写。把卷重挂为只读、在 PostgreSQL 延迟约束提交点抛错、确认 SQL 提交后放弃读取 HTTPS 响应，三种真实故障下均核对了可见元数据、收据与卷内容。原 WSS 消息、撤销及按测试项目标签清理均通过。ADR-0004 原有 friend-add 延后例未计入通过数。

Go 停写后用 pg_dump 和 tar 备份，Java 使用新数据库和新目录恢复，重新登录原账号，经 TLS 读回 v1 原字节和 2.0 分类包，恢复原回执且拒绝新登记。对恢复的五项数据库引用逐个重新计算摘要，再令一项缺失、一项损坏，报告两处失败并继续核验其余三项。恢复后仍可获取未损坏的历史 v1。Java 自身的 v1 测试还保留原记录中大写 SHA-256 拼写。两端都运行容器内实际数据库、Core、Gateway 与 TLS 代理。

## 其他验证

| 命令 | 结果 |
| --- | --- |
| `go -C backend/go test ./...` | 退出 0，Core、Gateway、shared 及现有测试包通过。默认未配置的 Go DB 单元夹具以真实 TLS 和另行启用的 PostgreSQL 16 迁移套件补充。 |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` | PASS，零违规。 |
| `python -B -m unittest discover -s tests/architecture -q` | 99 项，Windows 平台跳过 1 项。 |
| `python -B -m unittest discover -s tests/ci -q` | 42 项，4 项按环境跳过。 |
| `python -B -m unittest discover -s tests/contract/group -q` | 29 项通过。 |
| `pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` | 现有 9 项路由操作与兼容向量通过。 |
| `node contracts/plugin-api/verify-registry.mjs` 与 `python -B contracts/plugin-api/verify.py` | 2.0 离线 fixture 及 v1 的 79 项向量、16 项变异控制通过。 |
| `DB_TEST_ENABLE=1 python3 -B -m unittest discover -s tests/database -v` | 网络禁用的临时 PostgreSQL 16 容器及共享同一网络命名空间的测试镜像实际执行 13 项，零跳过，清理成功。 |
| `docker compose -f deploy/compose.yaml -p im-reg-build-01a22c11 --profile java build core-java` | 项目固定的 Maven/JDK 镜像完成 Java 编译与镜像构建。 |

## 已修正的本地问题

第一次 Java TLS 验收在 Core 重新创建后使用 Gateway 转发来判断 Core 就绪，Java Gateway 暂时返回 500。改为读取实际 Core 健康端点，避免将重启间隙算作业务失败，后续两轮真实 Java TLS/跨 profile 恢复通过。保留[首次失败原文](product-java-first-failure.txt)。首次镜像构建遇到镜像代理 403，从 Docker 官方 registry 拉取同一固定镜像后恢复。Windows 单独 Maven 离线打包未完成测试类编译，实际 Linux Dockerfile 构建成功。

研究运行 `R-REG-PRODUCT-01a22c11` 在初始恢复读取后开始。Windows 管道首次提交 prompt 被尾部换行拒绝，改用 UTF-8 原文件后成功登记。一次架构报告被管道提前截断，Recorder 保存了 command_started，未得到该命令的完成事件；这是不完整的单次研究记录。按原命令完整重跑并保留退出 0。曾因当前任务缺 SRC-07 必需的目录/条款引用而失败，补齐 Task Spec 后架构检查和测试均通过。产品测试及 Recorder 记录与独立接受分别核验。
