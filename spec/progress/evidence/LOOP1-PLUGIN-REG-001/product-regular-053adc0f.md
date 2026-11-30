# Registry 产品候选常规独立 Review

**FAIL**。审查范围为受保护基线 21b9e363b005f48d5a8c61abca8dd144fb1715f8 至 053adc0fe85656bd2c83472a49380d25b8d2dfc4 的完整树差异。分支 task/LOOP1-PLUGIN-REG-001，指派根为 H:/.codex/worktrees/reg/IM-platform。/root/product_regular 由协调者独立委派，未参加候选实现、修复或专项审查。本次只读同一干净提交，外部脚本和报告置于 Recorder 相邻目录。

## 阻断一 · 已授权的历史版本在 Java 无法取回

Registry OpenAPI 第 147、164–170 行规定每个路径段解码一次，GET 的 version 仅要求非空。v1 Manifest 也只要求 version 非空。canonical §8.1、ADR-0016 继续保护原 v1 版本、配对哈希和可验证历史内容。旧版本 release/2025 在 URL 中是一段 release%2F2025。按 Registry 2.0 的新登记规则约束旧版本会丢失兼容性。

第一次扩展 Registry 正常 TLS 套件时，两端先通过原签名、登记、授权、卷及 DB 故障用例。将已授权 v1 元数据版本设为 release/2025 并复用原卷文件后，Go 200 比对整个答复成功，Java 400。该初查沿用了内层清单版本为 1 的旧 ZIP，因此以另行构造的、内外版本完全一致的对照数据作为正式兼容判据。详见下方实测附录。Java Gateway 使用 Spring 路由 /v1/conversations/*/registry/*/*，将 requestURI 代理给 Core，CoreAuth 通过未解码 URI 匹配，Registry.java 第 116–120 行才划分并解码段。修复需经真实 TLS 两跳证明，保留该历史身份的原始字节和授权语义。

## 阻断二 · Java 校验错误的关联 ID 取决于查询顺序

Registry OpenAPI 第 6 行要求回显有效 requestId。发送以下最小请求，无凭证，查询里只有一个合法 requestId，未知参数应在鉴权前给出 400 VALIDATION_FAILED。固定 pluginId 为 70000000-0000-4000-8000-000000000001，各项目使用真实创建的 conversationId。

    GET /v1/conversations/{conversationId}/registry/{pluginId}/1.0?unexpected=1&requestId=90000000-0000-4000-8000-000000000019&purpose=PUBLIC

实测均返回 no-store 及 400 VALIDATION_FAILED。Go 回显 90000000-0000-4000-8000-000000000019，Java 返回 510a64e4-82a0-419b-a485-a04f24a930c5。将 unknown 参数移至末尾后，两端均回显原 ID。Java Registry.java 第 106–114 行按字段读取并立即拒绝未知参数，CoreAuth.java 随后为缺失的关联属性生成随机 UUID。协调者应将两个顺序纳入同一双端 TLS 回归。

## 实施范围与验证

任务在 review 队列唯一存在。启动核实 canonical SHA-256 9ce1773a03707d370e1cc168e29c59bbe77e48f90050fb5e43ed9c72eab749fe、历史 PDF 546915f639f30cd294f11390da3ade2ce6a85b620bf55727c2a90ca6017d7510。审查依据包括 canonical §§2.1–2.3、3、6.1、8–11、20，ADR-0015/0016，sync-plugin 领域/不变量/既有接受标准，Registry OpenAPI、两版 Schema、policy、fixture、0001/0003 和执行、技术、最小性、错误处理、独立审查规则。38 项名称含 rename 的改动覆盖双 Core、Java Gateway、部署、测试、CI 选路、PR116 与任务交接证据，均在任务授权路径内。基线至 HEAD 公共契约及 SQL 迁移无修改。

- SQL、事务、字节、签名和卷操作归 Core。Go 使用现有 pgx 与标准库，Java 使用已批准的 JDK 密码学、Jackson、Spring JDBC/事务。Gateway 转发请求，未引入 Plugin Host 或 UI 的后续职责。
- 双端校验实际文件 SHA-256、排序、清单、入口、签名和编码，再比较包哈希。登记按 actor/request 和 plugin/version 在事务内序列化。读操作核对当前空间、grant、用途资格和签名绑定后才比较哈希及读卷。卷文件用不可覆盖发布和持久化核验，再写数据库；E2E 涵盖只读卷、延迟约束失败、孤立内容、放弃应答后的重试、并发及损坏引用。审阅了各实现与真实用例，不采信客户端布尔字段。
- CI 的 Java job 从 tests/e2e/parity.py 进入 go_tls_messaging.run_profile，依序跑两端并将 Go DB/卷备份交给 Java 恢复。部署 job 也调用实际 Go TLS 命令。在本 SHA 上 classifier 选择全部 14 个类别。实现者记录的五个引用跨端恢复及两项故障见 product-runs.json，本审查者以新隔离 TLS 项目重跑 Registry 正常入口及额外对照用例。本次未另跑跨端恢复或 hosted CI。
- 工作树起止 clean，最后的 git rev-parse HEAD 同上，git status --porcelain=v1 --branch 仅列分支。Windows sandbox 无法读取用户级 Git ignore 的告警已保留。普通 docker version 退出 1，为本地命名管道权限；获准的独立项目随后运行真实 Docker。无提交、推送或集成。

## 命令与退出

下列命令从指派根执行。脚本前缀 E 为外部审查目录 C:/Users/21441/.codex/visualizations/2026/11/30/01a22c11-4f2a-7910-a4f8-53e71be086cc。Recorder R-REG-053-reg 记录实际 argv、退出、耗时及输出哈希，含指定 Python/GOCACHE/UTF-8 环境。角色 review，parent R-REG-01a22c11。启动规范文件读取先于本角色 run，后续验证按命令记录。

| 命令 | 退出 | 耗时 |
| --- | --- | --- |
| pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance | 0 | 27.922 s |
| node contracts/plugin-api/verify-registry.mjs | 0 | 0.188 s |
| python -Xutf8 -B contracts/plugin-api/verify.py | 0 | 0.110 s |
| python -Xutf8 -B ci/check_architecture.py --scope all --json | 0 | 1.110 s |
| go -C backend/go test ./... | 0 | 10.078 s |
| python -Xutf8 -B ci/classify.py --base 21b9e363b005f48d5a8c61abca8dd144fb1715f8 --head 053adc0fe85656bd2c83472a49380d25b8d2dfc4 | 0 | 0.485 s |
| python -B E/product-legacy-version-check.py go | 0 | 116.672 s |
| python -B E/product-legacy-version-check.py java | 1 | 170.984 s |
| python -B E/product-correlation-check.py go | 0 | 34.156 s |
| python -B E/product-correlation-check.py java | 1 | 50.782 s |
| python -B E/product-legacy-paired-check.py go | 0 | 25.578 s |
| python -B E/product-legacy-paired-check.py java | 1 | 28.125 s |

## 正式历史制品对照结果

每个专属 Compose 项目均先创建真实用户、已登录 Session、空间和有效成员；用旧 v1 ZIP 的原始 WASM 和 renderer 建立两个版本，并核对各自 component digest。在 ZIP 内 manifest.json 及数据库 manifest 同时设置版本。分别重新打包、计算包 SHA-256、保存到对应卷地址、置 VERIFIED 并写入该用户的精确 PUBLIC grant 和其他用户的独立批准。HTTP 客户端通过 Caddy 证书验证与 Gateway，以本人 Bearer 会话请求。以下 200 都核对了完整字节、manifest 与旧配对哈希。四个项目命令均执行了带标签的清理。

| URL 中的末段 | 原包 SHA-256 | Go | Java |
| --- | --- | --- | --- |
| release-2025 | 4202b8eebb2cfeb4ba4fb7931512d130c47fb6fd0977d2d05e8465692bbc0401 | 200 JSON, no-store | 200 JSON, no-store |
| release%2F2025 | 819db69987a6b8424eb6bfda82533395ed7aca7e6b6edb7207639506af40016b | 200 JSON, no-store | 400 text/html;charset=utf-8，无 Cache-Control |

Java 报告中的有效请求为 GET /v1/conversations/3d509d35-cb70-4ba5-9d94-cf76dee6c98e/registry/70000000-0000-4000-8000-000000000001/release%2F2025?requestId=90000000-0000-4000-8000-000000000019&purpose=PUBLIC。HTML 和缺失的缓存头与 Core 正常的 Registry 校验错误不同。该观测证明 Java 公开入口无法读取此制品，尚未单独定位第一个拒绝该路径段的 Servlet 跳点。

下一步由 fresh Fix Agent 修正两项契约差异并添加实际双端 TLS 对照。新最终提交需重新进行独立常规 Review、不同的错误专项审查及适用的精确 HEAD CI。

Recorder finish-run --result FAIL 与 validate-run 均退出 0。共 44 条事件，末事件哈希 096ca217fa2562d054659a6f80e4bb1dba015d3f35cd3496578ebe6789e7b64f。
