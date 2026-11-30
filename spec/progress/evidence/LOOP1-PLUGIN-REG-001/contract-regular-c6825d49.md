# Registry 2.0 契约切片独立常规审查 · PASS

独立审查人 /root/contract_review2。本上下文未参与候选实现、修复、前轮常规或本轮错误专项。审查范围为任务分支 task/LOOP1-PLUGIN-REG-001 的 1641505871f86b366c8da08621d1a6c07c1cb429..c6825d49a27968b7e793ea218e6e92f2b9ac0912。核对了分配根 H:/.codex/worktrees/reg/IM-platform、分支和 HEAD，检查前后 git status --untracked-files=all 均无条目，恢复检查亦为零。审查没有编辑仓库、推送或触发 CI。

## 权威与范围

按交接、当前状态、五队列与唯一 active 任务恢复。核对 canonical §§2.1–2.3、3、6.1、8–11、20、ADR-0015/0016、技术授权与独立审查/错误处理/Minimality/执行约束，以及任务规定的领域、不变量、验收、v1 和 0001 基线。Markdown SHA-256 9ce1773a03707d370e1cc168e29c59bbe77e48f90050fb5e43ed9c72eab749fe、历史 PDF 546915f639f30cd294f11390da3ade2ce6a85b620bf55727c2a90ca6017d7510 均与 manifest 相符。PR115 的 protected actual main 收据和后续 Human 授权覆盖本次契约和迁移。程序逐个核对全部 32 个相对路径，均属于 Task Spec 的精确文件或任务证据子树。

完整范围包含契约/金样/校验器、错误列表及既有 HTTP 校验、迁移注册及 SQL、数据库/基础设施/E2E/群契约断言、CI 工作流，以及任务/状态/检查点/归档证据。测试与 CI 的迁移列表保持严格相等并保留失败检查。服务源码、部署拓扑、依赖、权限授予操作、WASM/UI Host 均无产品变更。离线工具使用 Node 原生模块，迁移沿用 PostgreSQL。

## 冻结决定与实际结果

1. 版本窗口。旧 v1 Schema/策略、原金样与 0001/0002 双向迁移与 base 相同。v1 保持强制配对和原读写。0003 使旧行默认 1.0，新增签发归属及不可变 2.0 元数据。双读先行，停止 2.0 新写后可读历史、重放已授权成功回执。真实库测试验证旧哈希、ledger、实例 FK 与 fallback 保留，空增量可回到旧约束，存在不可无损表示的新记录或预置可信状态时显式拒绝回退。
2. 实际签名与不可变内容。三类严格 Schema、按 path 排序的一一对应清单与载荷、实际字节 SHA-256、RFC 8785 签名输入和 Ed25519 分离签名、整包哈希与组件类型在 oracle 中联合验证。负例覆盖非法权限、入口、路径、重复或隐藏组件、伪造回执、签名/文件/包改变、二进制格式及未声明执行。5 个有效签名样例及 28 个拒绝样例通过。WASM 按公开的 framing 范围检查；沙箱运行、真实卷发布与多端加载属于后续产品验收。
3. 签发权、撤销与不可变归属。登记先核对平台的账号/密钥/pluginId 绑定，再检查持久请求与版本；切换密钥、撤销后拒绝、提交结果未知与同身份重放有契约依据。上一轮共享密钥归属缺陷已修复。参考状态机以原发布者及摘要判断冲突，现有版本上的第二个有绑定账号及重试均返回 409 且不产生成功回执；原账号可用新的请求身份得到 201。在 PostgreSQL 16 共钥双绑定与第二账号回执 FK 拒绝均验证成功。19 项登记转换通过。
4. 获取与可见性。每次按真实 Session、当前成员、精确 actor/space/plugin/version/purpose grant、密钥绑定和用途资格判定。本人预览、逐人同意邀请和独立审核各有独立条件。缺失或无资格返回相同 403，授权后才比较预期哈希或核验内容。19 项读取向量通过。上一轮 HTTP 500 模型缺陷已修复，两条 HTTPS 操作引用相同的明确 500，确定缺失/摘要损坏使用受约束的 JSON 码，未知故障使用固定纯文本；检查器绑定两个 media type 和状态。未知 I/O/DB 不得归为已确认损坏。

## 独立验证与门禁

实际执行 Registry oracle、v1 79 个样例和 16 项变异、Auth/User/Friend、Group 契约及 29 个群回归、architecture 全 scope/99 项结构回归和 Acceptance 恢复。99 项中的 POSIX symlink 例在 Windows 按设计跳过，Windows junction 例执行。PostgreSQL 16 临时隔离实例使用实际 psql 和 DB_TEST_ENABLE=1，13 项数据库测试执行成功，无跳过，已释放容器。全部 14 个 changed-path lanes 在此次本地 classify 输出为 true。工作流为兼容 lane 配置真实 PostgreSQL，契约/插件 lane 执行 Oracle 且传播非零退出码。独立专项、托管 push/PR 精确 SHA、受保护合入、actual-main 与安全同步仍待完成。REG active、S4 OPEN，产品双 profile、A01 并发和恢复不得用本次本地结果结案。

Recorder 的启动发现/规范读取在注册前。运行 R-REG-FINALREG2-01a22c11，父 R-REG-01a22c11，结构验证通过（39 事件）。首次输出架构 JSON 时 Windows 默认 GBK 编码令 Recorder 的终端输出以 2 退出，显式 UTF-8 后重新执行并成功。非特权 Docker 查询受限，实际数据库测试与清理获授权后执行。Git 提示全局 ignore 无读权，显式全 untracked 及恢复状态核验成功。普通 git diff --check 将归档收据 CRLF 报作尾空白，应用 core.whitespace=cr-at-eol 检查通过，保留原始历史证据字节。

## Recorder 命令、退出码与毫秒耗时

| 命令 | exit | ms |
| --- | ---: | ---: |
| node contracts/plugin-api/verify-registry.mjs | 0 | 125 |
| git status --short --branch --untracked-files=all | 0 | 78 |
| git rev-parse HEAD | 0 | 47 |
| git rev-parse --show-toplevel | 0 | 47 |
| git diff --exit-code 16415058..HEAD -- contracts/plugin-api/v1.schema.json contracts/plugin-api/policy-v1.json contracts/fixtures/sync-plugin contracts/database/migrations/0001_initial.up.sql contracts/database/migrations/0001_initial.down.sql contracts/database/migrations/0002_group_operations.up.sql contracts/database/migrations/0002_group_operations.down.sql | 0 | 47 |
| python -Xutf8 -B contracts/plugin-api/verify.py | 0 | 79 |
| python -Xutf8 -B ci/check_architecture.py --scope all --json | 0 | 922 |
| pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance | 0 | 24453 |
| pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1 | 0 | 6406 |
| python -Xutf8 -B contracts/http/verify-group.py | 0 | 406 |
| python -Xutf8 -B -m unittest discover -s tests/contract/group -v | 0 | 28359 |
| python -Xutf8 -B -m unittest discover -s tests/architecture -v | 0 | 22500 |
| docker run --rm --pull never --network container:reg-review2-pg-01a22c11 --mount type=bind,source=H:/.codex/worktrees/reg/IM-platform/contracts,target=/src/contracts,readonly --mount type=bind,source=H:/.codex/worktrees/reg/IM-platform/tests/database,target=/src/tests/database,readonly --workdir /src --env DB_TEST_ENABLE=1 --env PGUSER=postgres --env PGHOST=127.0.0.1 --env TZ=UTC --entrypoint python3 im-db-review-runtime:latest -B -m unittest discover -s tests/database -v | 0 | 13453 |
| python -Xutf8 -B C:/Users/21441/.codex/visualizations/2026/11/30/01a22c11-4f2a-7910-a4f8-53e71be086cc/regular-final-scope.py | 0 | 281 |
| python -Xutf8 -B ci/classify.py --base 1641505871f86b366c8da08621d1a6c07c1cb429 --head c6825d49a27968b7e793ea218e6e92f2b9ac0912 | 0 | 125 |
| git -c core.whitespace=cr-at-eol diff --check 1641505871f86b366c8da08621d1a6c07c1cb429..c6825d49a27968b7e793ea218e6e92f2b9ac0912 | 0 | 47 |
| git status --porcelain=v1 --branch --untracked-files=all | 0 | 78 |
