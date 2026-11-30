# Registry 2.0 契约候选独立错误处理专项 · PASS

审查人为全新委派的 /root/reg_error_r3，未参与本候选实现、修复或常规审查。不同上下文 /root/reg_contract_r3 已对相同 SHA 给出常规 PASS（外部 contract-r3.md）。在 H:/.codex/worktrees/reg/IM-platform 的 task/LOOP1-PLUGIN-REG-001 干净已提交工作树执行。差异范围 1641505871f86b366c8da08621d1a6c07c1cb429..58fd4787b97eed9f1d3f6e41bb61f2c4f5a0c313。核对了工作树根、HEAD、完整未跟踪清单、索引、恢复器与 35 个变更路径。审查仅在外部证据目录写入，未修改仓库或推送。

唯一 Current Task 在 active，S4 OPEN。按启动顺序核对 resolver、清单、canonical §§2.1–2.3、3、6.1、8–11、20、ADR-0015/0016、同步与插件的领域、不变量、验收、v1 及 0001、技术选型、执行边界、最小性、独立审查和错误处理治理。规范 SHA-256 为 9ce1773a03707d370e1cc168e29c59bbe77e48f90050fb5e43ed9c72eab749fe，历史 PDF 为 546915f639f30cd294f11390da3ade2ce6a85b620bf55727c2a90ca6017d7510，均与 manifest 相符。PR115、后续 Human 批准和任务允许范围涵盖两个 HTTPS 操作、分类 Schema、签名、错误、金样、迁移与验证。无新增产品依赖、跨服务 import 或 Core/卷实现。新增验证只用 Node 标准库。数据库新表分别承载信任根、按插件绑定、登记回执、空间归属、版本审核、逐人授权。旧 Schema、策略、金样、0001/0002 两向 SQL 的提交差异为空。

## 旧发现复核与环境界限

- 在最终代码上重跑旧 c682 失败探针，PREVIEW、TEST、PUBLIC 均返回 403，均未读卷。独立新探针分别覆盖 null 和无 grant 属性，在全部用途断言相同的 403。它还分别让 grant、artifact、member、revoked、bound、blob 读取抛出指定 Error，逐项验证同一对象沿调用链传播。无会话先返回 401；已授权摘要冲突先返回 409，确定缺内容才返回 500。这里使用实际候选离线函数和同步故障注入。真实 DB 驱动查询和真实卷异常的服务端行为留给双 Core 切片。
- c79 共享密钥发现已修。当前已有版本记录原发布者和 hash。另一合法绑定账号重试同一发布的字节得到 409 和零新增回执；原发布者可取得新回执。数据库复合 FK 将 actor、plugin、version 绑定到原发布者。c79 的第二项发现已修，两操作的显式 500 均引用 RegistryFailure；已证实缺失或摘要不符为带 REGISTRY_CONTENT_DAMAGED 的 JSON，未知内部错误为固定 text/plain 消息，根因保留内部。
- 实际执行新验证器，5 个真签名包、28 个精确原因负例、25 个取用、20 个登记转换及两个 OpenAPI 操作均通过。旧 v1 为 79 个向量、16 个变异控制。数据库本轮 3 项静态通过、10 项实库跳过。此前 Docker 命令在执行前因自动审批额度被拒，本轮未再次请求。独立读取 c682 旧常规审查的 Recorder 原始退出码和日志，PostgreSQL 16 的 13 项均实际执行且无跳过，用时 13453 ms；数据库代码/两向迁移/数据库测试树与最终 SHA 零差异，数据库用到的 positive 包数据结构逐值一致。此事实只证明历史执行。当前 HEAD 的 hosted compatibility 配置 PostgreSQL 16、DB_TEST_ENABLE=1 和完整 suite，分类器选中全部 14 lanes。尚待核实 hosted job 的真实结果。
- 标准 git diff --check 在数个历史证据的 CRLF 处报告行尾空白并返回 2。按 CRLF 语义以 core.whitespace=cr-at-eol 对同一整段重跑返回 0。Git 关于不可读用户级 ignore 的警告保留在 Recorder；工作树 status/恢复器均确认干净。无需要 Fix 的错误处理发现。

## 保留的错误分支及恢复

位置为最终提交中的文件和行号。每项说明触发、依据与实际行为。

| 位置 | 触发与现行依据 | 实际结果 |
| --- | --- | --- |
| verify-registry.mjs 8–17 | JSON 权威文件不可读/不可解析，或明确的无效输入 | 文件/解析错误原样传播；仅显式 requireInput(false) 生成 Invalid，离线断言验证错误原因。 |
| 31–37 utf8 | fatal UTF-8 解码器报告 ERR_ENCODING_INVALID_ENCODED_DATA；策略要求严格 UTF-8 | 转 Invalid('utf8')，保存 cause，其他异常原对象抛出。 |
| 40–65 strictJSON | 已解码文本的 JSON.parse 抛 SyntaxError；批准格式拒绝 BOM、坏语法、重复 decoded key、孤立代理项 | SyntaxError 限于这次 parse，转 Invalid('json') 并保留 cause。后两项明确拒绝；扫描内部异常不被捕获。 |
| 68–97 matches | 不满足 $ref/oneOf/const/enum、必填/封闭性、数组界限/唯一性、字符串全匹配 | 已知形状失配返回 false，经 requireInput 标记 schema/view 错误。可选 min/max 无关键词时采用 JSON Schema 自然界限，无 enum/required/unique 时不增加约束；受支持的 const/enum shape 比完已给约束可通过。未知外部引用断言失败；该工具只验证已列出的 Schema。 |
| 99–115 | base64 字节回编码不同，BMP 太短、头/尺寸/步长不合 | 在签名或内容使用前显式拒绝。长度检查在定长读之前。 |
| 117–138 | 业务 backend 非有效魔数/版本、异常章节顺序或长度 | 拒绝无效分帧；合法重复 custom 段、DataCount 顺序来自本版策略。执行及完整引擎检查由后续 Host 承担。 |
| 140–162 | manifest 入口与角色不合、声明式布局不符、脚本为空、文本有控制字符、CSS/其他资源路径不符 | 登记验证失败，合法资源按固定角色核对。未知执行或解析故障继续传播。 |
| 164–200 | body/file/累计大小、权限与 slots、排序/重名/清单一致性、哈希、入口、明确无效签名或整包摘要不合 | 逐项 Invalid，不产生成功回执。公钥构造、哈希、签名 API 异常不映射为伪造的输入错误。 |
| 203–253、290–301、308–338 | 已命名 fixture 的指定变异与期望原因；未知变异/取用名称 | 未知名称抛 Error；assert.throws 校验预期 Invalid 类/原因（特殊 JSON inputs 校验 Invalid 类），内部异常使测试失败。 |
| 256–269 | 无会话；缺版本/不适配、成员/精确 grant 缺失或失效、撤钥/缺绑定；缺预览所有权、邀请及同意、独立审批 | 分别 401、无差别 403；拒绝在读卷前。对 revoked 仅显式 false 可继续。没有“查询失败即无记录”的 catch。 |
| 270–272 | 获权后 expectedHash 不同，或确认引用无内容、实际 hash 不同 | 依次 409 和 500 损坏；真实读取异常传播；成功才 200。v1 的既有历史消息保留文本 fallback，获取 API 本身不编造内容。 |
| 341–374 | 子进程启动失败、退出非零/异常终止、响应结构不合 | throw 原启动错误或断言失败；无 x-error-codes 的成功/default 用空的代码检查集，403/409/500/503 与两个 500 表示另有明确断言。 |
| 378–403 | 当前身份无效、未绑定/撤钥、复用请求异包、新身份已停写、现有版本异发布者/异摘要、现有引用已证实损坏 | 依次按适用条件 401/403/409/503/409/500；原身份同输入恢复原 201 前重新检查，停新写允许已提交的授权重放。 |
| 404–420 | 模拟卷写失败、发布内容后元数据失败、登记已提交但回包丢失 | 均报告 unconfirmed。第一种没有新内容或引用；第二种可保留无引用内容；第三种保留提交和回执，重试同身份读取。复读已发布内容算错断言失败。所有步骤核验版本、回执、blob 数目和已返回的响应。 |
| registry.openapi.json 两操作、共享响应及 default | 无效外部请求、既有 Session 失败、授权不足、冲突、证实损坏、仅停新写、未知 DB/IO 故障 | 400/既有 401/一致 403/409、JSON 500、503 或不泄漏根因的通用文本 500；其他非 2xx default 不制造 catalog code。所有响应 no-store。 |
| 0003 up | v1 老写入；2.0 缺字段/null、类型与 backend/Manifest 不合，信任根缺失，版本身份重复、回执 actor 不符、已登记元数据/回执变动 | v1 默认 1.0 且须配对。CHECK 用 IS TRUE，FK/唯一性/immutable trigger 令 SQL 失败；初始设计的哈希、Manifest 与删除保护继续生效。默认 key 未撤销、绑定 active 仅用于已由平台显式创建的记录；grant/invited/consented 默认 false，插入制品不能生成授予。 |
| 0003 down 与 migrate.py | 有任何 2.0 版本或任一新业务表有数据；陈旧/未知 ledger、摘要不合、psql 故障 | 事务内锁表再检查、RAISE 拒绝丢失，连同 ledger 回滚。仅旧数据时恢复旧约束/引用；普通撤回先停新写并保留双读。仅真实空 ledger 或无待执行版本返回既有空计划；ON_ERROR_STOP 及 CLI 非零暴露原故障。 |
| tests/database/test_migrations.py | 预期 DB 拒绝、替代同版本样例、纯 UI 无 backend、环境开关 | 错误用非零和具体诊断断言；替代样例在冲突测试内使用，UI 写 SQL NULL，业务缺 backend 的无效形状被拒。DB_TEST_ENABLE 未配置显式 skip；配置后无 psql 测试失败。回退前后核对行数、checksum/时间戳、历史消息与引用。 |
| tests/contract/group/test_verification_failures.py、smoke.ps1、go_tls_messaging.py、HTTP 验证与 ci.yml | 错乱/多余/缺失迁移列表、命令异常、错误目录不符、旧/新 oracle 非零 | 仍按精确三条迁移核验，保留真实失败和清理检查，群负例默认行只用于未提供覆写的成功输入；原 error enum 加三项后仍严格核对。PowerShell 插件 lane 传递非零，Ubuntu 兼容步骤在失败中止。 |

## 逐文件 Git blob SHA-256

逐项采用 git show FINAL:path 的原始字节，逐文件比对工作树（换行规范化）。历史材料的审查限其来源、时点、用途与本候选的关联。

| 路径 | SHA-256 | 职责及检查结果 |
| --- | --- | --- |
| .github/workflows/ci.yml | 8da251ef54a96990b40d59c37d1f04cb77e31ced2730e86681a7c7b229513560 | 两个现有 job 执行 oracle，失败保留；compatibility 配真实 PostgreSQL 及 DB_TEST_ENABLE。 |
| contracts/database/README.md | e95e2515c550a3bb309336fe6a5f3fff3b0a4169698d88ca55c6cfcf84127553 | 回执归属与双读撤回规则清楚，区分 409 和未确认状态。 |
| contracts/database/migrate.py | 478c90f990f45add3d6dccd434264eb01a1d097fa68d22b62e0c7a46433027af | 只扩展有序迁移清单，原子执行与非零语义保留。 |
| contracts/database/migrations/0003_plugin_registry.down.sql | 2a1769bc4831c21ae656b814c0c3f2d113cb3c825353c5d27465f8fc8d844154 | 锁住七表并拒绝会丢失的回退，旧数据可恢复约束。 |
| contracts/database/migrations/0003_plugin_registry.up.sql | 8b0e48f131bbfbf0cdbefd26b9d4208c1431a6907e81a53fa7ae0d1c9a97b13e | 核对 CHECK/FK/唯一性、旧行默认和不可变触发器。 |
| contracts/errors/http-errors.schema.json | fe02f44b8782632e6d163c8cabcc2900e88f1f47c0927449e5ff0bb44b7ed5c8 | 严格目录增加三类错误，既有枚举保留。 |
| contracts/fixtures/registry/golden.json | a7c64a7ca7650115923cf1bc40fa31c3462f14d2e1281411dd46a818bec09eb7 | 真实正负包、25 个用途向量、20 个登记步骤及 v1 读取均进入 oracle。 |
| contracts/http/registry.openapi.json | 984f51f295873c47a7dbd1bd8fedf932c806899454ed685b7f830e6104d48391 | 两个操作均定义错误优先级、隐私和两种 500。 |
| contracts/http/verify-auth-user-friend.ps1 | a2cb1f273f618194cb93002216dd291ef8405ff8880b61b1ae502712f8bb59a9 | 已按精确顺序扩展共享目录；既有失败检查保留。 |
| contracts/plugin-api/registry-policy-v2.json | a2b2573ca53affb9c6d4de63eb0a7444eb97fecea9b038c9de8f1f7ce8bda96a | 签名、权限、失败时序、读写停用和恢复均对应冻结决定。 |
| contracts/plugin-api/registry-v2.schema.json | d02f104bad9665748eecd31fb2493e5fbf3704baea10a19f10237d06631f85c4 | 封闭三类格式、强制配对或纯 UI 限制，输入不携服务器成功判决。 |
| contracts/plugin-api/verify-registry.mjs | 4aff1b693b2010264ca7ed2e038ec0aab01c914e764e1bddb7615d261c26a44d | 核对源代码 catch、默认、显式拒绝、子进程、状态及断言，如上表。 |
| spec/progress/checkpoints/2026-11-30-registry-freeze.md | 5e5329ecc684e3aa680ae156cba88293c1b373713550cd16322df90c9c86326d | 保存 PR115 冻结恢复点，无运行分支。 |
| spec/progress/current.md | 1dfeb520e39179e6b81085ca6bb2f9674cef8f5fc0336518ba93975a3715986a | 唯一 active 与阶段状态、旧 FAIL 及待接受事项可恢复。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/contract-regular-c6825d49.md | dcb00980d544595e569e06aee9747c5b3e296002cf7a737e365b1bb0b22ab01b | c682 历史常规 PASS 和真实数据库旧证据，不授予本轮接受。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/contract-regular-c79a82db.md | 4bee8a4f66df6336dc2696b7787f1bbb6e4e992facf09b48afaa0f9fc1fa3e9c | c79 两个阻断的原始发现均保留并已重核。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/contract-special-c6825d49.md | 8039c731c9a8bbb50dec7a4d3dcf041bf10905671de5b27f9dbc7b4e1385eacc | c682 缺 grant 被误当异常的原结论保留，探针在本 SHA 转绿。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr115/freeze-audit-before.json | c280ff8de0c76b5006e2496d41c1f27d2caff37f585da0530bd5657019780e61 | PR115 同步前保护主目录的收据，仅作旧基线。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr115/freeze-audit.json | a2b9b78f1b3042d0014883c09c1c00e56cb4d41c5809a41e2b596e9b5d58ddbd | PR115 旧独立冻结审计，范围对应旧候选与实际主线。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr115/freeze-regular.md | 54def5a245fbff9bef53481d90be29d26677b0f67af88dae727722a3dcc8cab1 | 冻结旧常规审查，不作当前结论。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr115/freeze-specialist.md | f38d1d44e67864d12afb559e1005aaf1e0438ff3c4f3f48963b9c4d9965d5bd1 | 冻结旧专项审查，不作当前结论。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr115/hosted-main-46410097629-attempt1.json | 04b46a25e86ea1249421640cd1fb228ff8b1129af728fde88a90ec906b77a845 | PR115 实际主线运行收据，SHA 仅属历史。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr115/hosted-pr-46408368217-attempt1.json | ddb505eec7bd13a05076939a7c095f01c8a52b8b2cc8fba3cec47117a20dc151 | PR115 PR 运行收据，仅绑定旧候选。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr115/hosted-push-46408277613-attempt1.json | 2f4d4e8a30b234ecd1f25b8698e31b3697f1860a9731604bc2253b60968ca273 | PR115 push 运行收据，仅绑定旧候选。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr115/reg-freeze-8fb40b1a.paths.json | 07f7611f5f585f167b33bdc9119457d219d1d176603c1ef504091a01a038cd64 | 冻结候选已授权路径清单，非本轮接受。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr115/sync-1641505871f86b366c8da08621d1a6c07c1cb429.json | 9973647bba8360d6d8522c56dc9e4e5994fd2abd2275213c0a77ce9ae34b15ce | PR115 actual main 同步收据及本地状态保护历史。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/registry-contract-authorization.md | 79146ac9be3bdc319ddafe08881bb623adbe135712368df917c451cac4cc8286 | 明确授权两操作、三类包、迁移和之后的双端工作。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/registry-contract-fix1.md | 4a2eca91742b019ff4f745d0d00047f253583c2efe1586f27c9ff414ab19233f | 第一轮修复的本地回归证据，未作当前独立判断。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/registry-contract-fix2.md | c68379f5e708794b01baf63b0a97fc5ed99496b42b573e509322d05323387922 | 第二轮注明旧失败、修正后果及实库限制。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/registry-contract-local.md | 1a0add44d10f01178ec6b68c297aaebafa2215cf949f557897b4d4a9d1670cce | 最初本地验证和限制记录，仅供历史。 |
| spec/tasks/active/LOOP1-PLUGIN-REG-001.md | 42ed70578609bb80a4e8286dfecaf99d8ec8ba2ab3a73338ddcb86733d00d5f4 | 唯一任务权限、契约切片与后续产品/接受条件。 |
| tests/contract/group/test_verification_failures.py | 4a40aaf1ee52f3eac103cfec171b71ac72263c88a4f454a908aa194c1a8fbd0a | 失败注入仍覆盖错误 ledger 与原故障非零。 |
| tests/database/test_migrations.py | b28e1a53c6b2e491258f18f73c2bc9843d8b242ee33e45c7160df5ff67899779 | 迁移双读、拒绝、发布者 FK、锁定及保留历史的真实用例。 |
| tests/e2e/go_tls_messaging.py | fff39c9880dd16783c0d363823f90536483deeb2051edb7344056a3c8eade705 | TLS e2e 的数据库列表断言仍为严格相等。 |
| tests/infrastructure/smoke.ps1 | ec5b1bbde833bd32bce6cce58a21f5a18fe87829f27e25a793e4e4243a46a5fb | 真实 psql 输出来路、退出码/行数及精确迁移版本检查保留。 |

## 执行记录

Recorder P-REG-ERR-R3-58FD / R-REG-ERR-R3-58FD，父 R-REG-01a22c11。启动读取先于注册，使用 prospective_resume 并标记此前追踪不完整。第一次提交 review_finished 的 PowerShell 参数多转义一层，Recorder 以 2 拒绝无效 JSON；修正传参后原 API 记录成功。finish 和 validate 均为 0，51 个事件，最终事件哈希 9973db00f8ccf1b2dfd0b9f8923f04922a9505cd1c479bd256437fed72bf4d58。原始输出和耗时在同目录 reg-research/runs/R-REG-ERR-R3-58FD。独立探针为 special-r3-facts.cjs；旧失败探针为 special-c682-missing-grant.cjs。以下时长取自各 command_finished。

| 命令 | 退出码 | 毫秒 |
| --- | ---: | ---: |
| git status --porcelain=v1 --branch | 0 | 78 |
| git rev-parse --show-toplevel | 0 | 47 |
| git rev-parse HEAD | 0 | 31 |
| git diff --stat 1641505871f86b366c8da08621d1a6c07c1cb429 HEAD | 0 | 47 |
| git diff --check 1641505871f86b366c8da08621d1a6c07c1cb429 HEAD | 2 | 47 |
| git -c core.whitespace=cr-at-eol diff --check 1641505871f86b366c8da08621d1a6c07c1cb429 HEAD | 0 | 63 |
| git log -4 --oneline | 0 | 47 |
| node contracts/plugin-api/verify-registry.mjs | 0 | 125 |
| python -Xutf8 -B contracts/plugin-api/verify.py | 0 | 79 |
| python -Xutf8 -B ci/check_architecture.py --scope all --json | 0 | 953 |
| pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance | 0 | 26046 |
| node C:/Users/21441/.codex/visualizations/2026/11/30/01a22c11-4f2a-7910-a4f8-53e71be086cc/special-r3-facts.cjs | 0 | 78 |
| node C:/Users/21441/.codex/visualizations/2026/11/30/01a22c11-4f2a-7910-a4f8-53e71be086cc/special-c682-missing-grant.cjs | 0 | 63 |
| git diff --exit-code c6825d49a27968b7e793ea218e6e92f2b9ac0912 HEAD -- contracts/database tests/database | 0 | 47 |
| python -Xutf8 -B -m unittest discover -s tests/database -v | 0 | 235 |
| python -Xutf8 -B ci/classify.py --base 1641505871f86b366c8da08621d1a6c07c1cb429 --head 58fd4787b97eed9f1d3f6e41bb61f2c4f5a0c313 | 0 | 125 |
| git diff --exit-code 1641505871f86b366c8da08621d1a6c07c1cb429 HEAD -- contracts/plugin-api/v1.schema.json contracts/plugin-api/policy-v1.json contracts/fixtures/sync-plugin contracts/database/migrations/0001_initial.up.sql contracts/database/migrations/0001_initial.down.sql contracts/database/migrations/0002_group_operations.up.sql contracts/database/migrations/0002_group_operations.down.sql | 0 | 47 |
| python -Xutf8 -B C:/Users/21441/.codex/visualizations/2026/11/30/01a22c11-4f2a-7910-a4f8-53e71be086cc/special-r3-inventory.py | 0 | 2485 |
| pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1 | 0 | 6140 |
| python -Xutf8 -B contracts/http/verify-group.py | 0 | 375 |
| python -Xutf8 -B -m unittest discover -s tests/contract/group -v | 0 | 28312 |
| git status --porcelain=v1 --branch --untracked-files=all | 0 | 78 |
| git rev-parse HEAD | 0 | 31 |

本专项通过最终提交的 pre-CI 错误处理审查。精确候选 push/PR、受保护合入、实际 main、主目录安全同步与后续双端产品验收仍由相应步骤证明。
