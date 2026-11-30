# Registry 制品条目类型与恢复核验

候选 `a668ee480de8b6dd2dcd85b7bc3d23d7c16de13a` 的[独立常规审查](product-regular-a668ee48.md)通过，[独立错误处理专项](product-special-a668ee48.md)拒绝。两份原始报告的 SHA-256 分别为 `95d6f902fab5a099e255202817d1614031ec6eacb41698d9068afea0e221ea1a` 和 `d57272c5a14e0615b0bee87731f43c68098842ec96756110dfe818877246ac89`。该候选未提交托管 CI。

/root/product_fix3 在分配工作树 `H:/.codex/worktrees/reg/IM-platform` 的 `task/LOOP1-PLUGIN-REG-001` 分支提交 `e09ad58e841cb85a9abe0b9da8ab9cf4f478f3f9`。基线为 PR116 已接受并同步的 actual main `21b9e363b005f48d5a8c61abca8dd144fb1715f8`。本轮源码、测试和交接均归修复者。未改公共契约、迁移或主仓库。S4 OPEN。

旧实现直接打开摘要路径。当路径是目录时，恢复核验器在打印首条结果前异常退出。两端 Core 也把这项已确认的损坏作为普通 I/O 故障上报。三个读取入口现先核对卷，再以不跟随链接的元数据查询确认末段为常规文件。权限、卷不可用或其他读取异常继续传播。Core 的检查发生在资格和 grant 全部通过之后。部署保持受控、登记只新增不可变文件，恢复演练使用停写快照。

两端的真实 HTTPS 请求分别验证了授权者收到目录引用的 `500 REGISTRY_CONTENT_DAMAGED`，无 grant 者收到与其他拒绝一致的 `403 AUTHORIZATION_DENIED`，配置卷不可用时授权者收到通用文本 500。Java 从 Go 生成的 PostgreSQL dump 和 A01 快照恢复，在标准无故障和两项故障演练之间额外执行一次目录故障演练。标准两份输出逐字节等同[先前健康报告](product-fix2-intact.jsonl)和[缺失及哈希不符报告](product-fix2-damaged.jsonl)。[目录故障原始 stdout](product-fix3-directory.jsonl) 的第二条引用标为 damaged，随后十条全部完好。三轮均返回预期退出码并检查每个版本及其状态。

| 直接运行的本地验证 | 退出码及结果 |
| --- | --- |
| `python -Xutf8 -B tests/e2e/go_tls_messaging.py --profile go --registry-handoff SNAP` | 0，91.047 s；公开 TLS/WSS 及快照导出通过 |
| `python -Xutf8 -B tests/e2e/go_tls_messaging.py --profile java --registry-handoff SNAP` | 0，228.641 s；公开 TLS/WSS、真实数据库恢复及三轮十二项卷核验通过 |
| 真实 Windows 临时目录与非特权 Alpine UID 65534 临时目录的两项引用探针 | 0；两者均断言核验器退出 1、目录 damaged、后续文件 ok。Alpine 额外以权限位 000 的常规文件验证 PermissionError 保留 |
| `go -C backend/go test ./...` | 0，全部 Go 包编译测试通过 |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` 和 `python -Xutf8 -B -m unittest discover -s tests/architecture -q` | 均 0；99 项，按环境跳过一项 |
| `python -Xutf8 -B contracts/plugin-api/verify.py` 与 `node contracts/plugin-api/verify-registry.mjs` | 均 0；v1 的 79 个向量、16 个变异和 Registry 2.0 五个签名包、28 个拒绝、25 项读取、20 项登记 |
| `DB_TEST_ENABLE=1 python -B -m unittest discover -s tests/database -v` | 0，隔离 PostgreSQL 16，13 项均通过 |
| `python -Xutf8 -B -m unittest discover -s tests/contract/group -q` 和 `python -Xutf8 -B -m unittest discover -s tests/ci -q` | 均 0；群聊 29 项、CI 42 项（按环境跳过四项） |
| `pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` 和 `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 均 0；旧 HTTP 契约与干净源码提交的控制面检查通过 |

SNAP 为 `C:/Users/21441/AppData/Local/Temp/reg-product-fix3-01a22c11`。独立专项的两行复现程序在修复前于 Windows 退出 1，没有逐项结果。首次 Go TLS 尝试因沙箱拒绝 Docker API 访问而退出 1，获准访问后完整重跑通过。TLS 输出保留 ADR-0004 延后的一项好友授权场景。命令、时长及输出哈希在外部研究运行 `R-REG-product-fix3`（父 `R-REG-01a22c11`，关联专项 `R-REG-PRODUCT-SPECIAL-R3-01a22c11`）。本地结果供独立复核使用。

下一步由 /root 以交接后的干净精确 HEAD 对 PR116 以来的全量差异重新安排 fresh 常规审查，然后由不同 fresh 审查者进行错误专项。两项均待执行，其后才可提交适用托管 CI、受保护合入、验收实际 main 并安全同步。
