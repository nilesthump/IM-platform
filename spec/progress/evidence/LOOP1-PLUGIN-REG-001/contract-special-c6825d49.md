# Registry 2.0 契约切片 pre-CI 独立错误专项 · FAIL

独立审查者 `/root/contract_special`，全新上下文，未参与实现、修复或常规审查。已核对不同审查者 `/root/contract_review2` 针对同一 SHA 的常规 PASS。分配根 `H:/.codex/worktrees/reg/IM-platform`，分支 `task/LOOP1-PLUGIN-REG-001`，比较 `1641505871f86b366c8da08621d1a6c07c1cb429..c6825d49a27968b7e793ea218e6e92f2b9ac0912`。审查前后工作树 clean，未修改仓库或推送。Git 报全局 ignore 不可读，全量未跟踪路径与 32 个实际输入核对通过。

## 阻断项 · 缺少授予记录被误当内部异常

`contracts/plugin-api/registry-policy-v2.json:56` 要求已认证请求在缺少精确授予记录时返回统一 403。数据库说明明确登记本身不创建 grant，故 0 行是正常的拒绝输入。`contracts/plugin-api/verify-registry.mjs:259–264` 直接读取空 grant 的字段。PREVIEW 和 PUBLIC 抛 `TypeError: Cannot read properties of null (reading 'enabled')`，TEST 抛相同类型的 `reading 'invited'`。这导致参考核验器无法验证这三个目的的强制拒绝语义。原金样 19 项为每个查询创建了 grant 对象，`absent` 只清空 artifact，`revoked-grant` 只设置 enabled=false，两者均未检测该错误。

独立检查 `special-c682-missing-grant.cjs` 从候选提取并调用原函数，只输入已找到版本、查询成功但无 grant 和已知成员身份。它对三种 purpose 分别断言 403，退出 1。自带 oracle 退出 0。最小修复是在查询得到明确的缺失记录后、读取 grant 字段或制品内容前返回 403，在 fixture 及 oracle 中覆盖三种用途的缺失记录。查询执行异常须沿调用链传播。不得把缺记录映射为内部错误、把查询异常映射为缺记录，或用 catch 将两者合并。

此候选专项 FAIL，禁止推送或触发 PR CI。由 fresh Fix 修复，在新 SHA 上从 fresh 常规与不同 fresh 专项重新开始。REG active，S4 OPEN。

## 输入、范围与复核

按 agent-context、current、跨五队列的唯一 active Task、规范索引与清单恢复。canonical SHA-256 `9ce1773a03707d370e1cc168e29c59bbe77e48f90050fb5e43ed9c72eab749fe`，历史 PDF `546915f639f30cd294f11390da3ade2ce6a85b620bf55727c2a90ca6017d7510`。核对 canonical §§2.1–2.3、3、6.1、8–12、20、SRC-01–07，ADR-0015/0016，sync-plugin 领域/不变量/验收，旧 v1 Schema/策略/金样、0001 及执行边界、Minimality、技术授权、独立 Review 与错误处理治理。查看已接受 PR115 持久证据、当前 Human 的契约/迁移批准和上次常规 FAIL。现有 Node 内建工具、PostgreSQL 与纯测试状态机符合当前离线职责，本差异未引入产品服务或新运行时。

## 各失败边界的判定

- `utf8` 仅将 TextDecoder 的确切无效编码错误转为带 cause 的 Invalid；其他异常原样抛出。`strictJSON` 仅将 JSON.parse 自身的 SyntaxError 转为带 cause 的 Invalid，其余重抛。字符串代理项和解码后重复键显式拒绝。读取 JSON 文件、文件映射、crypto 建键和 verify 的内部异常不在这些 catch 内。
- `matches` 使用本版/旧版已引用的 schema 关键字。省略的最小/最大长度和数组长度采用 schema 无该约束的边界；缺字段、外加字段、oneOf 多重命中、错误枚举/类型/路径/数量拒绝。`requireInput` 用于这些已知非法输入及明确失配。签名假值、base64 非规范、大小/文件数/清单次序/内容角色或摘要失配、缺声明入口、错误权限槽、UTF-8/控制字符、WASM 节 framing、BMP 尺寸/载荷、CSS 子集与 View 失败均拒绝。未知负例名称抛 Error，验证断言绑定 Invalid 类型及各 fixture 的 reason。retain cause 的 catch 不跨其他校验或状态写入。
- 已授权身份的内容地址存在且摘要匹配才确认读取；先处理存在性与授权、再比较 expectedHash（409）、后判断已引用 blob 确定缺失或摘要失配（500）。`absent`、撤销、非成员、资格失败、禁用 grant 已有 403；缺 grant 的单独错误如上。底层 DB/卷读取失败尚未在运行的 Core 上验证。
- 两个 HTTPS 操作共同引用 RegistryFailure，确定内容损坏的 JSON 错码唯一，其他内部失败以固定 text/plain 500 对外并保留内部 cause。400 验证、401 Session、403 统一拒绝、409 已查证冲突、503 关闭新写均有独立含义，no-store 适用于失败。默认响应未伪造目录码。OpenAPI 子进程的启动错误重抛、实际退出码必须为零，未知 fixture 名称与断言失败均中止测试。
- 登记先验证 binding/revocation，再分辨请求身份冲突、关闭新写和版本归属/摘要冲突。原提交者可获新回执，共钥第二账号无回执；未确认提交仍用原身份重试。未提交卷失败不建引用、已发布后元数据失败保留无法通过元数据访问的 blob、响应丢失保留实际已提交结果。金样检查每一步版本/回执/卷计数；这些是离线状态转换。未增设回收/修复或无限重试。
- SQL up 用 CHECK (... IS TRUE) 防 SQL NULL 架空类别/摘要/必填约束，既有 1.0 数据显式保持原哈希配对。签名绑定与回执归属由 FK 检查；更新不可变字段或改删回执明确 RAISE，原触发器保护版本内容与删除。授权资料的默认 false 表示未授予，trusted key/binding 的有效性须在 Core 重查。0003 down 同一 runner 事务先加表锁、核验七类新状态，任何不可保留的数据使 RAISE 先于 DROP；仍只含旧数据时才恢复原非空约束及 ledger。历史 runner 类型化 RuntimeError 在 CLI 边界输出原因并返回 1，psql 原生错误/ON_ERROR_STOP、锁内 ledger 再检查，以及未知异常维持失败。空 ledger 只在确认不存在/真实无行时成立。
- smoke 与 E2E 要求精确且有序的三项迁移，保留 SQL 失败、空/逗号/换行混同行、大小写、重复、未知或缺项的负例。PowerShell 原生退出码与 shell 失败中止均保持；兼容 lane 显式安装 psql、启动 PostgreSQL 16、设置 DB_TEST_ENABLE=1。DB 变异断言核对具体错误文本与事务后状态，不把“任何异常”认定为预期。离线端本次 13 个 DB 用例中实际执行 3 个静态断言，10 个 live 未启用；另一独立常规审查在本 SHA 的真实 PostgreSQL 16 上执行全部 13 个。专项未启动真实 Go/Java、托管工作流或卷恢复。后续须由新候选完成各自门禁。

## 逐文件 SHA-256 与检查

以下均为本候选的原始字节，逐文件比对工作树与 git blob，32/32 相同。表中路径相对于核对的 Git 根。

| 文件 | 输入 SHA-256 | 职责及结果 |
| --- | --- | --- |
| .github/workflows/ci.yml | 8da251ef54a96990b40d59c37d1f04cb77e31ced2730e86681a7c7b229513560 | CI 运行两套离线 oracle，逐次传播退出码。compatibility 实际启用 PG 服务。 |
| contracts/database/README.md | e95e2515c550a3bb309336fe6a5f3fff3b0a4169698d88ca55c6cfcf84127553 | 指明双读、共钥归属、无数据丢失撤回、仅预置授权和可信资料检查。 |
| contracts/database/migrate.py | 478c90f990f45add3d6dccd434264eb01a1d097fa68d22b62e0c7a46433027af | 仅增 0003 顺序；原 ledger、psql、事务失败处理保留。 |
| contracts/database/migrations/0003_plugin_registry.down.sql | 2a1769bc4831c21ae656b814c0c3f2d113cb3c825353c5d27465f8fc8d844154 | 全表锁后审查新数据，冲突时先 RAISE，无损时才撤 DDL。 |
| contracts/database/migrations/0003_plugin_registry.up.sql | 8b0e48f131bbfbf0cdbefd26b9d4208c1431a6907e81a53fa7ae0d1c9a97b13e | 验证类别形状、不可变性、发布者归属与 receipt FK。 |
| contracts/errors/http-errors.schema.json | fe02f44b8782632e6d163c8cabcc2900e88f1f47c0927449e5ff0bb44b7ed5c8 | 扩充 3 个明确错误码，原命名空间/结构保留。 |
| contracts/fixtures/registry/golden.json | ab4d7f5a83bbb15a43986b305b8271f79a34e17e7efaa86fe45da682b1e2a946 | 5 个签名包、28 个负例、19 个读取、19 个登记；读取缺少没有授权记录的向量。 |
| contracts/http/registry.openapi.json | 984f51f295873c47a7dbd1bd8fedf932c806899454ed685b7f830e6104d48391 | 逐项检查 400/401/403/409/500/503/default，500 有两个互斥的内容格式。 |
| contracts/http/verify-auth-user-friend.ps1 | a2cb1f273f618194cb93002216dd291ef8405ff8880b61b1ae502712f8bb59a9 | 旧验证器精确容纳 3 个新码，原生 checker 异常仍非零。 |
| contracts/plugin-api/registry-policy-v2.json | a2b2573ca53affb9c6d4de63eb0a7444eb97fecea9b038c9de8f1f7ce8bda96a | 明确规定没有 grant 与失效 grant 均拒绝；确定内容损坏和内部失败分别处理。 |
| contracts/plugin-api/registry-v2.schema.json | d02f104bad9665748eecd31fb2493e5fbf3704baea10a19f10237d06631f85c4 | 三类清单、可携带数据、原版/新版获取体，各自严格定义。 |
| contracts/plugin-api/verify-registry.mjs | dbc258a3c71b2f1c32649f8a240082cf05388e92067b6941d51453d61329b5e6 | UTF-8 与 JSON 两个 catch 限定；缺 grant 的已知结果触发 TypeError，专项 FAIL。 |
| spec/progress/checkpoints/2026-11-30-registry-freeze.md | 5e5329ecc684e3aa680ae156cba88293c1b373713550cd16322df90c9c86326d | 记录 PR115 冻结前置及 S4 OPEN，无可执行回退。 |
| spec/progress/current.md | 2b46537b313c466653732be2a1dd12320f076965eb91d1a34b4b0a1f2d994738 | 当前工作、下一动作及真实运行待办，无接受新候选的声明。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/contract-regular-c79a82db.md | 4bee8a4f66df6336dc2696b7787f1bbb6e4e992facf09b48afaa0f9fc1fa3e9c | 保存旧候选常规 FAIL，界定修复来源。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr115/freeze-audit-before.json | c280ff8de0c76b5006e2496d41c1f27d2caff37f585da0530bd5657019780e61 | 保全旧主目录的前置事实，历史证据。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr115/freeze-audit.json | a2b9b78f1b3042d0014883c09c1c00e56cb4d41c5809a41e2b596e9b5d58ddbd | PR115 独立审计的被接受 SHA、主线和范围，历史证据。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr115/freeze-regular.md | 54def5a245fbff9bef53481d90be29d26677b0f67af88dae727722a3dcc8cab1 | 旧架构冻结常规审查，未混同本候选。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr115/freeze-specialist.md | f38d1d44e67864d12afb559e1005aaf1e0438ff3c4f3f48963b9c4d9965d5bd1 | 旧架构冻结专项，未充当本轮专项。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr115/hosted-main-46410097629-attempt1.json | 04b46a25e86ea1249421640cd1fb228ff8b1129af728fde88a90ec906b77a845 | PR115 实际主线的 hosted 历史结果；独立于本候选。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr115/hosted-pr-46408368217-attempt1.json | ddb505eec7bd13a05076939a7c095f01c8a52b8b2cc8fba3cec47117a20dc151 | PR115 合并前 PR hosted 历史收据。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr115/hosted-push-46408277613-attempt1.json | 2f4d4e8a30b234ecd1f25b8698e31b3697f1860a9731604bc2253b60968ca273 | PR115 push 的 exact-head 历史收据。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr115/reg-freeze-8fb40b1a.paths.json | 07f7611f5f585f167b33bdc9119457d219d1d176603c1ef504091a01a038cd64 | PR115 冻结范围清单，不授予额外目标。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr115/sync-1641505871f86b366c8da08621d1a6c07c1cb429.json | 9973647bba8360d6d8522c56dc9e4e5994fd2abd2275213c0a77ce9ae34b15ce | PR115 同步实际 main 与保全旧路径的收据。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/registry-contract-authorization.md | 79146ac9be3bdc319ddafe08881bb623adbe135712368df917c451cac4cc8286 | 明确授权公开操作、分类、签名、迁移和后续双端。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/registry-contract-fix1.md | 4a2eca91742b019ff4f745d0d00047f253583c2efe1586f27c9ff414ab19233f | 上次归属与 500 修正及其本地验证。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/registry-contract-local.md | 1a0add44d10f01178ec6b68c297aaebafa2215cf949f557897b4d4a9d1670cce | 初版离线与迁移证据，按实际覆盖使用。 |
| spec/tasks/active/LOOP1-PLUGIN-REG-001.md | 28be883d217119bed6c239a07ea8039dc5649b091a8acbefb59aeea712e5ad83 | 保持唯一 active 状态，受限契约切片与后续验收分开。 |
| tests/contract/group/test_verification_failures.py | 4a40aaf1ee52f3eac103cfec171b71ac72263c88a4f454a908aa194c1a8fbd0a | 负例检查 checker、ledger、原生异常，不让失败伪装通过。 |
| tests/database/test_migrations.py | b28e1a53c6b2e491258f18f73c2bc9843d8b242ee33e45c7160df5ff67899779 | 核验真实错误类别、回滚后记录/历史及共钥第二账号被拒。 |
| tests/e2e/go_tls_messaging.py | fff39c9880dd16783c0d363823f90536483deeb2051edb7344056a3c8eade705 | 保留原生错误，精确比对分行 JSON 迁移清单。 |
| tests/infrastructure/smoke.ps1 | ec5b1bbde833bd32bce6cce58a21f5a18fe87829f27e25a793e4e4243a46a5fb | 检查原生 SQL 成功/JSON 结构与完整有序三行；差异即抛错。 |

## 实际命令与 Recorder

发现/启动读取先于独立注册。可执行检查的 argv、退出码、耗时和输出原始哈希记录于 reg-research/runs/R-REG-c682-special/events.jsonl。独立 prompt P-REG-c682-special，父 R-REG-01a22c11。finish-run --result FAIL 和 validate-run 均退出 0，24 事件，最终链哈希 c72a812708cf40034e87a613a011267c12c44a0ea4023af423c1b6b6c026f7f2。

| 命令 | 退出码 | 毫秒 |
| --- | ---: | ---: |
| node contracts/plugin-api/verify-registry.mjs | 0 | 140 |
| node C:/Users/21441/.codex/visualizations/2026/11/30/01a22c11-4f2a-7910-a4f8-53e71be086cc/special-c682-missing-grant.cjs | 1 | 63 |
| git status --short --branch --untracked-files=all | 0 | 78 |
| git rev-parse HEAD | 0 | 31 |
| git rev-parse --show-toplevel | 0 | 31 |
| python -Xutf8 -B ci/check_architecture.py --scope all --json | 0 | 1016 |
| python -Xutf8 -B contracts/plugin-api/verify.py | 0 | 78 |
| python -Xutf8 -B -m unittest discover -s tests/database -v | 0 | 219 |
| python -Xutf8 -B C:/Users/21441/.codex/visualizations/2026/11/30/01a22c11-4f2a-7910-a4f8-53e71be086cc/special-c682-inventory.py | 0 | 1469 |
| git status --porcelain=v1 --untracked-files=all | 0 | 93 |

独立缺失授予检查的 SHA-256 为 04e53f6b65ff4d12ceccdcb75fc8af2ef41dbe81c808d67a6cbb77d89b516f28。
