# REG 产品常规独立审查

**结论为 FAIL。** 候选为 `fc3f3f517064123710d624b83a4183ce89d966d9`，比较范围自受保护的 PR116 actual main `21b9e363b005f48d5a8c61abca8dd144fb1715f8` 起。分支 `task/LOOP1-PLUGIN-REG-001`。本轮由协调者 /root 新委派 /root/review_product_2，未参与产品实现、修复、第一轮常规审查或专项审查。在指派工作树 H:/.codex/worktrees/reg/IM-platform 原位检查了干净的已提交候选，所有审查辅助文件与 Recorder 保存在工作树外。

## 审查依据与范围

启动顺序核实 handoff、current 和五个队列中的唯一 REG Task。任务仅在 review，S4 OPEN。Frozen Architecture Markdown SHA-256 为 `9ce1773a03707d370e1cc168e29c59bbe77e48f90050fb5e43ed9c72eab749fe`，历史 PDF 为 `546915f639f30cd294f11390da3ade2ce6a85b620bf55727c2a90ca6017d7510`，与清单一致。审查依据包括 canonical §§2.1–2.3、3、6.1、8–11、20，ADR-0015、0016，sync-plugin 领域、不变量及 S0 验收，Registry HTTP、两版 schema/policy、金样、0001/0003，以及 minimality、execution-boundaries、independent-review、technology-selection 和 error-handling 治理文件。

完整差异 41 项（Git 合并计数的队列改名为一项），涵盖 Go Core、Java Core 和 Gateway、Java 共享传输、两端部署、卷核验、测试、CI classifier、检查点和任务证据，均在最终任务授权路径内。基线至候选的 contracts 及架构文件零差异。最近两个交接提交仅改 current、task 和 product-fix1.md；产品、公开契约、部署、测试与 CI 路径相对实跑的 `45d2fe88389208c0b4e3680caf18036ae770712d` 零差异。

## 产品与前轮修复

- 实际 Go Core 和 Java Core 校验相同的机器契约。分别使用标准库 Ed25519、JDK Ed25519，实际重算解码后文件摘要、清单/入口、权限、CSP、渲染资源与 WASM 段框架、排序后的签名输入和完整包摘要。纯 UI 无服务端执行。现行 schema 中签名对象的键、值仅为受限 ASCII，映射排序与两端规范序列化满足该签名子集。
- 两端事务先重查 Session，锁定 (actor, pluginId, key) 的活动绑定，依固定顺序串行化 actor/requestId 与 plugin/version。不可覆盖的硬链接发布、文件与目录持久化、摘要复读先于 PostgreSQL 元数据和回执事务。已登记的同版本由原发布者重试时复核卷，回执重放重新鉴权。默认停写仍可返回已提交原回执。授权读取先查当前会话成员、逐人逐版本 grant、PREVIEW/TEST/PUBLIC 各自条件以及适用的发布绑定与撤销，再判断 expectedHash 和卷内容。确定缺失/损坏有独立目录错误，未知 DB/I/O 失败为通用 500。两端均使用已有数据库连接和事务设施。
- 现有 Go Gateway 转发。Java Gateway 传递原始 URI、查询、请求头，Core 保有数据和授权逻辑。共享适配器属于已有 Spring Boot/Tomcat 传输层，其逐请求阀门约束 HTTP 方法、完整原始路径及编码斜线位置。两端核心分别使用现有 pgx 或 Spring JDBC/Jackson。依赖清单未变，未引入运行时、ORM、未来生命周期或宿主实现。分离的不可变卷、事务锁、跨 profile 夹具和精确比对有当前验收依据。
- 前轮两项发现已有针对性修复。Go 从 ParseQuery 结果中找出唯一 requestId；Java 在未知/重复/空字段拒绝之前收集唯一 requestId。测试包含未知字段在首尾、重复 purpose，重复 requestId 则使用服务端 ID。Java 两跳按一次解码保留 version 中的斜线和字面 %2F，测试同时断言无权 403、授权 200 的原字节/哈希，并在其他端点、方法与非末段检查原拒绝边界。
- 核对写者 Recorder 命令、时长、原始输出哈希及日志。Go TLS 103.859 秒，Java TLS 111.625 秒，均退出 0。Java 日志记录恢复 Go 的八条 DB+卷引用，并独立检测一条缺失、一条损坏。输出 SHA-256 分别为 `eef3cb0f56e7778d2eb5e5c0f0c663510847cd7f6bfa5ef1e86b9f2310ab06eb`、`603625a4cf99afa8da76600a4965a733954b94c1f9b879fbf740380d83f530ad`。写者另记录 PostgreSQL 16 的 13 项迁移测试全部通过。上述是写者在同一产品树的真实运行。本审查使用下一节所列独立隔离案例。CI classifier 为本次范围选择全部 14 类；deploy 选入实际 Go TLS，Java parity 顺序运行两端并恢复同一快照。

## 阻断一　恢复核验遗漏合法的历史引用

`deploy/verify_registry_volume.py` 第 27–28 行使用 `rows.splitlines()` 拆 PostgreSQL 的 `psql -XAt` 输出。PostgreSQL JSON 对 U+2028 和 U+0085 合法地输出未转义的 UTF-8，Python 会在这两个字符处分行。v1 Manifest.version 和 GET.version 仅要求非空，0001 的 version 为 text。冻结的 Registry policy 要求恢复时逐个核验 DB 引用，报告具体结果并继续其余制品。

审查者在两套独立 PostgreSQL 16、A01 卷中各建立 14 个符合约束的版本，其中两个历史标签含 U+2028、U+0085。归档内 Manifest 与数据库版本匹配，原 backend/renderer 配对，授予现有用户 PUBLIC，复算原 ZIP 哈希后写入卷。SQL 直接读出 `json_build_array` 的 UTF-8 十六进制，两套系统均保留这两个字符。两端 GET 均对两个版本完整返回 200，其他成员 403。用各自 migration 镜像运行候选核验器，两个项目都仅输出前七个 ok，第 28 行抛出 `JSONDecodeError: Unterminated string`，没有其余引用以及终态汇总。所有卷字节均完整。

最小修复是以 psql 实际的行终止符 LF 读取记录，例如在子进程返回的 bytes 上按 LF 分隔再传给 JSON 解码。保留 JSON 内所有合法字符，空库存与末尾行终止符分别处理。回归应把上述两个版本和排序位置更后的正常版本放入真实备份，验证完整逐行清单，再注入已有的缺失和损坏，核对其余条目仍逐项成功。

## 阻断二　Java 对合法反斜线旧版本返回 400

同一个合法的旧版本标签 `2025\spring`、在 GET 末段一次编码成 `2025%5Cspring`。使用有 grant 用户与无 grant 成员，Go 分别返回与原归档匹配的 200 和契约规定的 403。相同的 Java 部署对两者均返回 400。中文、希腊字母、斜线和中文组合、分号、U+2028 及 U+0085 等单段版本，两个 profile 均按预期返回 200/403。测试没有跟随重定向。HTTP GET 的 path 定义允许非空旧标签，签名与哈希验证通过，且独立卷核验在该标签输出 ok。

`backend/java/shared/transport/EncodedSlashSegment.java` 第 15、24 行只处理编码的正斜线，两个角色的连接器均在 Core 业务解码前处理请求。修复应令已有 Registry GET 的末段对合法版本保留原始编码，在 Core 按段解码一次；在其他方法、路径和非末段维持既有传输边界。应纳入反斜线、字面百分号与授权两种身份的真实 TLS 和跨 profile 恢复回归。现有旧版本标识、数据库行、原归档及摘要应逐字节保留。

## 命令与可复核证据

工作目录为上述指派根。下文 E 指 `C:/Users/21441/.codex/visualizations/2026/11/30/01a22c11-4f2a-7910-a4f8-53e71be086cc`。研究运行 `E/reg-research/runs/R-REG-final-regular2`，独立提示 `P-REG-final-regular2`，父运行 `R-REG-01a22c11`。Recorder 的 command_started / command_finished 记录完整 argv、实际退出、耗时、原始 stdout/stderr 摘要和脱敏输出。该研究记录与产品结论分别归档。

| 独立命令 | 退出 | 耗时 |
| --- | ---: | ---: |
| `git status --short --branch`，仅任务分支 | 0 | 0.078 s |
| `git rev-parse --show-toplevel HEAD` | 0 | 0.047 s |
| `git diff --stat 21b9e363b005f48d5a8c61abca8dd144fb1715f8..HEAD` | 0 | 0.063 s |
| `git diff --exit-code 45d2fe88..fc3f3f51 -- backend contracts deploy ci tests` | 0 | 0.047 s |
| `git diff --exit-code 21b9e363..fc3f3f51 -- contracts spec/architecture` | 0 | 0.063 s |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 0 | 27.203 s |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 0 | 0.984 s |
| `node contracts/plugin-api/verify-registry.mjs` | 0 | 0.125 s |
| `python -Xutf8 -B contracts/plugin-api/verify.py` | 0 | 0.094 s |
| `go -C backend/go test ./...`，复用 Go 缓存 | 0 | 0.438 s |
| `python -Xutf8 -B -m unittest discover -s tests/ci -q` | 0 | 10.344 s |
| `python -Xutf8 -B ci/classify.py --base 21b9e363 --head fc3f3f51` | 0 | 0.250 s |
| `git -c core.whitespace=cr-at-eol diff --check 21b9e363..fc3f3f51` | 0 | 0.094 s |

启动检查首次误用了 Windows PowerShell 5，因该进程缺 Get-FileHash 退出 1（2.360 s）；改用仓库要求的 pwsh 后通过。默认 Git whitespace 检查将归档证据的 CRLF 报为尾白，退出 2（0.078 s）；显式使用 cr-at-eol 后全范围干净。进程提示用户级 Git ignore 读取权限不足，git status 及恢复核验均得到干净状态。Docker 镜像清单在沙箱内退出 1（0.047 s），获准访问本机 Docker 后退出 0（0.984 s），随后在独立项目实跑。第一次 Go TLS 因本地启动阶段握手提前结束而退出 1（14.547 s），清理成功；使用新隔离项目原样复核并保持 CA 和主机名验证。既有 ADR-0004 延后项在输出中明确标记。

实现范围清单也由 `python -Xutf8 -B E/regular2-scope.py` 独立核对，按 Git --no-renames 的 42 条路径（含原、新两个队列路径）悉数匹配任务允许范围。扩展脚本 `E/regular2-legacy-reader.py` SHA-256 `47276b7c9135100efcac890feca66f3f85626bf41bfedf0e31821ae6fb52146f`；`E/regular2-dot-version.py` SHA-256 `f146b387158a3566998db242a39040005620334a4de2e7eb31f055278b6d6d9c`。这些独立驱动调用已提交的常规 SSL/Compose 流程以及实际数据库、卷和候选镜像内的 verifier。测试夹具只写各自新建的临时数据库与卷。标准流程按 Compose 项目所有权清理。生产/测试源码均保持不动。

| 独立扩展命令 | 退出 | 耗时 | stdout SHA-256 |
| --- | ---: | ---: | --- |
| `python -Xutf8 -B E/regular2-legacy-reader.py go`，完整重跑 | 1 | 77.469 s | `1c5effcd28b900177467fe9b340b490db71cc1bdd17cf49c92596099d3d88095` |
| `python -Xutf8 -B E/regular2-legacy-reader.py java` | 1 | 107.719 s | `d6899959986dbc2656b02d79e629a5927786e3adf5d23dcd77ca66cc87b69310` |
| `python -Xutf8 -B E/regular2-dot-version.py go` | 0 | 15.250 s | `05b89bd247cfa90cd9e7184ad8a90797036372999a30cc86bb170aad91736e6d` |
| `python -Xutf8 -B E/regular2-dot-version.py java` | 0 | 19.906 s | `9718860c9060c1fe10a4de91b19772f09364ac2b0a6bd292e0b1d73f088cf042` |

两次完整重跑各自在签名包、登记、授权、撤销、IM 现有实际流程成功并清理后按发现退出 1。另两次独立项目按协调者要求验证单段合法历史版本 `.` 与 `..`。在 GET version 最末段分别发送 `%2E`、`%2E%2E`，不跟随重定向，已授权读取在 Go 与 Java 均直接返回 200 且全包正确，无授权读取均为 403。此处没有发现兼容差异。

最终工作树 HEAD 与指派 SHA 相同，git status 仅显示任务分支。Recorder finish-run --result FAIL 与 validate-run 均退出 0，共 63 条事件，末事件哈希 `290b7cddad4d7587a62d598c6e4973de7dfc4856645981b84ef4e6b3abd832e4`。当前候选保留 review。下一步为 fresh Fix 修复两个已实证的问题，按最终 SHA 重做常规审查与不同人员的错误专项，再进行适用的 hosted CI、受保护集成与实际 main 同步。本轮未执行 push、PR 或主仓库同步。
