# 双后端群呈现验证

[Human 决定](../presentation/approval.md)和 [PR127 整合收据](pr127-main-audit.json)限定本轮范围。基线 `8c07061f7a073aa7418f9a4f9705e1c63ac7593f`，分支 `task/LOOP1-PLUGIN-UI-001`。产品与用例提交 `33ce5af7d7ee1c4b7ea3188dfb13148a03795695`。工作树 `H:/.codex/worktrees/u/IM-platform`。本地验证结束后仅追加证据与交接。未变更公共契约、迁移、Sync 结构、ACK 或客户端存储。

## 验证内容

两端实际 HTTPS 入口使用同一套签名制品。测试通过已有 Registry 接口登记制品，在各自的隔离数据库准备安装与成员授权，验证群内 GET 最小投影及 PUT 群主身份。缺少授权或授权失效时，当前群成员仍能读到配置修订，得到空呈现。群外用户、私聊和不存在的群返回相同拒绝。

两个不同插件的 1.1.0 版本同时竞争初始修订，只允许一次实际写入。覆盖同输入重放、冲突、无变化回执、用途变更、角色撤销、成员独立同意和停用发布者。延迟触发器使提交失败，验证 HTTP 500、原修订和无新回执。随后丢弃响应，按原请求重试取得回执。清空后修订为 3，含无变化操作共 5 份回执。两名成员各收到 3 条通知，逐条对照 Sync、Outbox 和实际续读，包含无呈现使用权的收件人。

## 失败与恢复

首次数据库启动时 Docker 不可用，启动后用隔离的 PostgreSQL 16.14 重跑通过 19 项。首次独立 Go TLS 执行把用户绑定的公开游标当作数据库序号，导致通知比对失败。修正后核对事件元数据，再用各成员的第一个公开游标续读，核实剩余事件和末尾游标。服务端游标语义保持原样。

会话中断前的 Java 研究记录 `R-PRESENTATION-JAVA-1212` 未正常结束，原始记录保留。恢复后在协调者记录 `R-UI-GROUP-PRESENTATION-CORE` 中重新执行 Maven、Go、架构和完整对等测试。研究追踪存在缺口，独立验收另见托管收据。

Go 的 PostgreSQL 与 A01 备份恢复到 Java 后，验证了 16 个版本及两个独立故障。沿用 ADR-0004，历史好友添加拒绝用例仍延期，未计为通过。

## 可复核命令

表中保留 Recorder 命令耗时，Python 路径简写为 python，Maven 输出位于独立临时目录。数据库通过隔离运行器设置 DB_TEST_ENABLE=1。契约与迁移在本轮接入中保持不变。

| 命令 | 退出码 | 毫秒 | 结果 |
| --- | ---: | ---: | --- |
| `pwsh -NoProfile -File <temp>/ui-reg21-migration/verify.ps1 -InputRoot H:/.codex/worktrees/u/IM-platform` | 1 | 797 | Docker 未启动 |
| `DB_TEST_ENABLE=1 python3 -Xutf8 -B -m unittest discover -s tests/database -v` | 0 | 40125 | PostgreSQL 16.14，19 项通过 |
| `python -Xutf8 -B tools/verify_frozen_architecture.py` | 0 | 282 | 规范与 PDF 来源哈希通过 |
| `python -Xutf8 -B contracts/http/verify-group.py` | 0 | 968 | 35 正例与 30 反例通过 |
| `pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` | 0 | 14984 | 20 个错误码通过 |
| `python -Xutf8 -B -m unittest discover -s tests/contract/group -v` | 0 | 106609 | 33 项通过 |
| `node contracts/plugin-api/verify-registry.mjs` | 0 | 281 | 两版 Registry 通过 |
| `python -Xutf8 -B contracts/plugin-api/verify-instance-grants.py` | 0 | 109 | 20 个存储结构及 23 个用途与权限用例通过 |
| `python -Xutf8 -B tests/e2e/go_tls_messaging.py` | 1 | 113047 | 公开游标断言失败 |
| `go -C backend/go test ./...` | 0 | 5469 | 全部包通过 |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 0 | 5016 | 全部范围通过 |
| `python -Xutf8 -B -m unittest discover -s tests/architecture` | 0 | 31890 | 99 项中 98 通过，Windows 跳过 POSIX 符号链接用例 |
| `pwsh -NoProfile -ExecutionPolicy Bypass -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 0 | 27984 | 5 个队列与任务恢复检查通过 |
| `mvn.cmd -o -f backend/java/pom.xml -Dim.build.dir=<temp> verify` | 0 | 8078 | 5 项通过 |
| `python -Xutf8 -B tests/e2e/parity.py` | 0 | 654188 | 两端 TLS、Web、Registry 恢复和清理通过 |

两端复用的 Web 产物 SHA-256 为 `58bc0ef831639eecea2a71fec77db588a5b32a93e13efe05b96aebcb6b017577`。完整对等测试输出 SHA-256 为 `40db50dca24494184e650f4b32d3b93fb38345f88ccdf2fb567589c668471482`。

## 独立验收和下一步

本切片保持 active，S4 OPEN。审查和托管结果按最终提交的完整 SHA 查收，避免在被审提交中预写通过结论。收据目录为 `C:/Users/21441/.codex/visualizations/2026/12/10/01a260e1-0433-72c3-a9c2-c94f5a730251/release/`。按顺序核对 `regular-<sha>.json`、`error-<sha>.json`、`integration-<sha>.json`，三者应绑定同一个任务分支和候选。最后一份记录实际 main SHA、受保护合入、适用 CI 作业、步骤和主目录同步结果。缺少任一项时先恢复该环节。

确认本次整合收据完整后，按已批准的宿主边界推进三端真实制品验收，先核对各端的制品复验、同群同修订撤权、回到默认界面及历史文本回退。Web 选择仅在内存中保存。
