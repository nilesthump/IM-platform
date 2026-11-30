# Registry 2.0 最终候选常规独立审查

**结论 PASS。** 范围为已获 Human 授权的登记、按空间获取、三类包签名与错误契约、金样及 0003 增量迁移。REG 仍 active，S4 OPEN。

## 身份与候选

审查者为 fresh /root/reg_contract_r3，未参与本候选实现、前两轮修复、常规或专项审查。使用分配的 H:/.codex/worktrees/reg/IM-platform，分支 task/LOOP1-PLUGIN-REG-001，完整范围 1641505871f86b366c8da08621d1a6c07c1cb429..58fd4787b97eed9f1d3f6e41bb61f2c4f5a0c313。前后核对同一提交、干净 Git 工作树和索引，恢复检查为 0 条状态和 0 行 diff，全部 35 个变更路径命中任务允许清单。Git 的全局 ignore 文件无读取权限告警留在原始日志。审查期间仅写指定外部证据目录。

## 权威、职责与实现

已按 handoff、current、唯一 active Task、architecture resolver、manifest 与相关治理及领域文件恢复，核对 canonical §§2.1–2.3、3、6.1、8–11、20 及 SRC-01 至 SRC-07、ADR-0015/0016、领域、不变量与验收。Markdown 摘要 9ce1773a03707d370e1cc168e29c59bbe77e48f90050fb5e43ed9c72eab749fe，历史 PDF 摘要 546915f639f30cd294f11390da3ade2ce6a85b620bf55727c2a90ca6017d7510。PR115 的已同步 main 与随后明确授权书涵盖此切片。两项 HTTPS 公开操作使用既有会话、授权与错误约定。对照实际变更、导入与作业，服务代码无变更，离线验证仅用 Node 内建能力。增加的 PostgreSQL 表分别保存密钥、绑定、个人空间、版本资格、精确 grant 和不可变回执，均由当前接受条件使用。产品责任仍在 Core、原有 PG 和 A01 卷，跨 profile 与运行期行为留待后续产品验收。

审查了 Schema 的封闭三类 Manifest、入口、CSP 与资源限制，逐文件清单和编码，比对实际 UTF-8、SHA-256、Ed25519、规范化、大小和双向路径/角色校验。登记模型显式处理复用身份、同版换包、密钥轮换/撤销、关写重试、单边保存、丢失响应；读取先校验会话、空间成员、精确 grant、资格与当前绑定，再比较预期哈希和验证实际字节。v1 配对 Schema、策略、fixtures 与 0001/0002 两向 SQL 在整个范围内逐字节未变。新旧读取/停写的兼容安排、不合格 v1 来源拒绝和只返回原已验证字节在策略中明确。

第一轮发现已逐项重审。同插件/公钥的不同获准账号不能领取原登记的回执，离线版本记录同时比较原发布者与摘要，冲突返回 409；数据库使用复合 FK 约束回执的原发布者。两个操作的显式 500 引用相同对象，确定损坏有受约束的 JSON code，未知数据库或 IO 错误有独立通用文本表示。第二轮发现同样已逐项重审。三种用途共享授权分支，缺失 grant 在读取其属性及内容前返回 403；查询本身抛出的异常以同一异常对象传播，缺失会话优先返回 401。对应三种用途的金样及异常断言在最终提交实跑成功。未发现需要再交 Fix 的问题。

## 迁移及独立核验边界

查阅 0001 与 0003 的身份、哈希、Manifest 更新及删除保护、v1/v2 分类 CHECK、发布者 FK 与回执不可变触发器。0003 回退加锁后拒绝丢弃已配置的任何新数据，纯旧数据才恢复旧列约束。实际迁移测试覆盖历史消息、实例、旧行和 ledger，以及业务与两类 UI 的有效/拒绝写入和回退拒绝。

直接核验 prior Recorder 的 clean SHA c6825d49a27968b7e793ea218e6e92f2b9ac0912 与 Docker 命令 C-5d774a97-9543-45a5-a08f-f15a91804f5d（DB_TEST_ENABLE=1、PostgreSQL 16、退出 0、13453 ms）。读取其实际 stderr，13 条 ok、无 skip、末行 OK，SHA-256 cee05abd50522a6afeb45de02f0ea09c10c02d716bfa8b921237d137a95d9919。独立比对两 SHA 的 0003 up/down、runner 与数据库测试 Git blob 依次为 a1381a94e96935a9768a595c15e2424b0f13a6cc、06bda1ee99f1eed69c0327cfcb0ec3eae169ebd7、218e55e4f36cb8f38b2c63583fc125c3aeb50fe0、5ed9c4f76c993c9fe5686b78be85e792312ee341；数据库测试读取的五条 positive fixture 数据也逐项一致。真实 DB 历史结果仅归 prior SHA。本次本地 Docker 重跑受自动审批额度限制，未重试受拒命令。

最终 SHA 的离线 Registry 为 5 签名包、28 负向包、25 取用、20 登记转换；v1 79 例/16 变异、Auth/User/Friend、Group 契约与 29 项群测试通过。架构检查 zero violations，99 个回归中 Windows 执行 junction，用途限定的 POSIX symlink 例跳过。两次误用 Windows PowerShell 5 的命令如实列在下表，按项目实际 pwsh 7 重新运行同脚本并通过。

## 接受及下一步

需由不同 fresh Agent 在同一最终 SHA 执行错误处理专项。专项 PASS 后才可触发 hosted CI。实际分类得到 14 个 true，包括 migration/compatibility；compatibility 工作流以 PostgreSQL 16、DB_TEST_ENABLE=1 运行完整 tests/database 以及 Registry oracle。须核对推送和 PR 实际 SHA、适用作业、受保护集成、实际 main 运行和安全同步。此处未接受产品或 Gate。

## 本次实际命令

按 Recorder 实际启动顺序记录。毫秒为被记录命令执行耗时。

| 命令 | exit | ms |
| --- | ---: | ---: |
| git status --porcelain=v1 --branch | 0 | 79 |
| git diff HEAD --stat | 0 | 62 |
| git diff --stat 1641505871f86b366c8da08621d1a6c07c1cb429..58fd4787b97eed9f1d3f6e41bb61f2c4f5a0c313 | 0 | 78 |
| git log -5 --format=%H%x20%s | 0 | 47 |
| git rev-parse --show-toplevel HEAD | 0 | 47 |
| powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance | 1 | 2344 |
| python -Xutf8 -B ci/check_architecture.py --scope all --json | 0 | 1000 |
| python -Xutf8 -B contracts/plugin-api/verify.py | 0 | 78 |
| node contracts/plugin-api/verify-registry.mjs | 0 | 125 |
| powershell.exe -NoProfile -ExecutionPolicy Bypass -File contracts/http/verify-auth-user-friend.ps1 | 1 | 1953 |
| python -Xutf8 -B -m unittest discover -s tests/contract/group -v | 0 | 30250 |
| pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance | 0 | 28875 |
| pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1 | 0 | 7562 |
| python -Xutf8 -B C:/Users/21441/.codex/visualizations/2026/11/30/01a22c11-4f2a-7910-a4f8-53e71be086cc/r3-coverage.py | 0 | 625 |
| git diff --exit-code 1641505871f86b366c8da08621d1a6c07c1cb429..58fd4787b97eed9f1d3f6e41bb61f2c4f5a0c313 -- contracts/plugin-api/v1.schema.json contracts/plugin-api/policy-v1.json contracts/fixtures/sync-plugin contracts/database/migrations/0001_initial.up.sql contracts/database/migrations/0001_initial.down.sql contracts/database/migrations/0002_group_operations.up.sql contracts/database/migrations/0002_group_operations.down.sql | 0 | 47 |
| python -Xutf8 -B ci/classify.py --base 1641505871f86b366c8da08621d1a6c07c1cb429 --head 58fd4787b97eed9f1d3f6e41bb61f2c4f5a0c313 | 0 | 141 |
| python -Xutf8 -B contracts/http/verify-group.py | 0 | 454 |
| python -Xutf8 -B -m unittest discover -s tests/architecture -v | 0 | 25484 |
| git -c core.whitespace=cr-at-eol diff --check 1641505871f86b366c8da08621d1a6c07c1cb429..58fd4787b97eed9f1d3f6e41bb61f2c4f5a0c313 | 0 | 78 |
| git status --porcelain=v1 --branch --untracked-files=all | 0 | 93 |

Recorder P-REG-R3-58fd4787 / R-REG-REGULAR-R3-58fd4787（parent R-REG-01a22c11）已结束并通过结构验证，44 个事件。初始恢复/规范发现读取早于注册。运行 manifest SHA-256 为 2251203610fbb82c07163f5ca251abc818c7baff9f43abaf244ac11a5f7ca9e9。
