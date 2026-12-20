# LIFE 冻结候选本地验证

2026-12-20，分支 `task/LOOP1-PLUGIN-LIFE-001`，基于 PR134 主线 `f8cdcfb81099e8121e47086766680efdd6cb7c5e`。当前工作树为 `H:/.codex/worktrees/u/IM-platform`。/root 协调并编写冻结候选，/root/life_fix_resume 在 `e352b06c4207ea5de7dc7b76de64ee3f101eda2d` 修复[领取实验](../intake.md)的两项错误处理问题。初稿未推送。冻结范围以[两项批准](human-approval.md)、ADR-0021 和任务卡为准。最终 SHA、路径和逐文件哈希由提交后的独立收据绑定。

## 影响与核对方法

- [正文 §9](../../../../architecture/frozen-architecture.md#section-9) 只追加三段决定。校验器固定前一版本、原提案、批准原文和 ADR 的哈希，拒绝关键语义与来源被替换。历史 PDF 和旧决策未改。
- [管理命令与查询](../../../../../contracts/http/lifecycle.openapi.json) 限当前有效群主。原请求号绑定原操作者与群，状态查询单独关联。服务端不得把不确定提交或暂未查见回执改写成已回滚。正反例使用两个版本的已签署包，覆盖命令字段、状态、权限、身份、回执、错误和边界。格式 2 的呈现权不能激活业务权限。
- [迁移 0007](../../../../../contracts/database/README.md#0007-group-plugin-lifecycle) 以实例锁串行化新受理，保存原输入与修订。不同于可变的最新状态，追加式审计保留每步结果。最后一步后不得再追加。未知结果阻止开闸。单个在途槽在宿主进程失联后仍可核对。保留的数据无需转换时，已存在的后端摘要和 KV 格式提供最低限度的可核验证据。仅版本号一致不足以证明兼容。
- 新来源和订阅起点在持同一群锁时分配序号，旧行保持空值。这个顺序只在群内有效。持续订阅的原边界与新授权区分，停用、注销和撤回事件权限关闭订阅。重开建立新起点。任一已受理命令均使降级失败。旧 0001–0006 未重写，兼容读和回退顺序见 ADR。
- 产品验证仍要逐次复核授权，检查两端真实锁次序、暂停期间被拒写入、5 秒总预算、在途结果、失败恢复、宿主配对与纯 UI 零执行。不得持群、成员、用户同步锁等待宿主。离线向量与临时数据库实验未接入 Go、Java 或 Host。

## 本地命令

均在分配的工作树执行，Python 为 3，Windows PowerShell 子进程 PATH 首项为同一 Python 目录。

| 命令 | 结果 |
| --- | --- |
| `python -Xutf8 -B tools/verify_frozen_architecture.py` | 0，正文、基线、PDF 和批准关联通过 |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 0，无违规 |
| `python -Xutf8 -B -m unittest discover -s tests/architecture` | 0，104 项中 103 通过，1 项平台跳过 |
| `pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` | 0，22 项错误，正向 6、负向 21、变异 15 |
| `python -Xutf8 -B -m unittest discover -s tests/contract/group -v` | 0，47 项通过。初次有一处断言仍写 20 项错误，更新为精确的 22 后重跑 |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Development` | 0，仅验证恢复格式。提交后按干净 Acceptance 模式核实 |
| 以下临时数据库命令 | 0，PostgreSQL 16.14，20 项全部通过。初次并发迁移断言仍计 6 行，更新为 7 后全量重跑 |

```powershell
docker run --rm --pull=never --network none --user postgres --entrypoint sh --mount 'type=bind,src=H:/.codex/worktrees/u/IM-platform/contracts,dst=/repo/contracts,readonly' --mount 'type=bind,src=H:/.codex/worktrees/u/IM-platform/tests/database,dst=/repo/tests/database,readonly' -w /repo -e PYTHONDONTWRITEBYTECODE=1 -e PGHOST=/tmp -e PGUSER=postgres -e PGDATABASE=postgres -e DB_TEST_ENABLE=1 im-db-review-runtime:latest -ec "initdb -D /tmp/review-db -A trust --encoding=UTF8 --no-locale >/dev/null && pg_ctl -D /tmp/review-db -o '-k /tmp -c listen_addresses=' -l /tmp/review-log -w start && psql -XtAc 'show server_version' && python3 -Xutf8 -B -m unittest discover -s tests/database -v"
```

数据库无外部网络，两个目录只读，容器退出后回收。迁移测试使用合成存储行，不授予制品使用权。覆盖升级前后原值、审计失败时事务中止、重复身份与修订、不可变审计与终结、订阅间隙、在途元组、快照、失败回退和并发迁移。测试预期的负向错误均须有真实失败和相符原因。SQL 拒绝路径使用异常，验证器不捕获未知故障。领取实验保留的重试和清理行为见[修复记录](../intake.md)。

## 恢复与研究记录

外部收据目录为 `C:/Users/21441/.codex/visualizations/2026/12/19/01a28dcd-157d-7123-be97-5095fd26053a/`。提交后依次核对 `regular-<sha>.json`、`error-<sha>.json` 和 `integration-<sha>.json`。原领取候选常规通过、专项失败，两项均须在冻结候选上重审。推送、PR、实际主线的适用作业和同步前后本地路径及索引核验尚待完成。

原协调记录 `R-LIFE-1219-01a28dcd` 两次启动 rg 失败，保留缺少结束事件的事实并以 FAIL 结束，结构校验通过。首次修复中断，记录 CANCELLED。新修复 `R-LIFE-FIX2-01a28dcd` 已校验，当前协调记录为 `R-LIFE-1220-freeze-01a28dcd`。未补写伪造的前序记录。Recorder 与产品独立验收分别保存。
