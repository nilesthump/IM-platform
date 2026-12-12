# 群呈现契约与 0006 迁移验收

本次基线为 PR126 实际 main `2334d6aba4073fe5058b8267c8be1704aa254159`。此前的[双审、托管 CI、主目录同步](pr126-main-audit.json)已独立通过。任务分支 `task/LOOP1-PLUGIN-UI-001`，写者 /root/presentation_freeze，研究运行 `R-PRESENTATION-FREEZE`。

PR126 的独立集成收据原件 SHA-256 为 `df8b0443034d77370691bf56804f6308dd8ddde83eb442e0089db7a9e0f8d193`。仓库副本将 CRLF 统一为 LF，已逐字段核对 JSON，副本 SHA-256 为 `16a969a0c016c380b2cfb7af64e58a1d8554d2d96bd9e7aedad25138e8bf2fb8`。

## 本地核验

| 命令 | 实测结果 |
| --- | --- |
| `pwsh -NoProfile -ExecutionPolicy Bypass -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 初始任务树 a2cd602b 恢复校验通过，5 个队列、48 份任务卡，状态和 diff 均为空。快进至 2334d6ab 后代码树相同。 |
| `python -Xutf8 -B tools/verify_frozen_architecture.py` 和 `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 均退出 0。规范 v1.1、PDF 来源、ADR 和当前任务检查通过，违规数 0。 |
| `python -Xutf8 -B contracts/http/verify-group.py` | 既有群操作 35 项正例和 30 项反例通过。 |
| `pwsh -NoProfile -ExecutionPolicy Bypass -File contracts/http/verify-auth-user-friend.ps1` | 原有 9 个操作、共享目录 20 个错误码、6 项正例、21 项反例和 15 项变异检查通过。 |
| `python -Xutf8 -B -m unittest discover -s tests/contract/group -v` | 33 项通过。新增检查覆盖 OpenAPI、[11 项读取与 21 项序列更新](../../../../../contracts/fixtures/group/presentation.json)、权限和字段边界。拒绝缺少第六条迁移的旧清单。 |
| `node contracts/plugin-api/verify-registry.mjs` 和 `python -Xutf8 -B contracts/plugin-api/verify-instance-grants.py` | 两个版本的 Registry 跨格式向量、20 项授权形状和 23 项用途与权限判定通过。 |
| `DB_TEST_ENABLE=1 PGHOST=127.0.0.1 PGUSER=postgres PGDATABASE=postgres python3 -Xutf8 -B -m unittest discover -s tests/database -v` | [PostgreSQL 16 实测](pg16-migration.json) 19 项通过，0 跳过。0005 的已登记制品、实例和迁移账本升级前后相同。空表可以回退。存在群修订或只有初始默认选择的幂等回执时均拒绝回退。 |

预审时发现 Python 正则的行尾锚点允许最后一个换行符。新版本字段复用 Registry 的 Version 定义，并排除行结束符。加入五种行结束符的拒绝检查后重新执行群契约套件。

## 剩余验收

新的 OpenAPI 与离线向量规定可观察结果。Go 和 Java 的实际 HTTPS 调用、并发写入、授权变化、跨版本读写、Sync 和 Outbox 事务以及未确认提交后的重试须在冻结正式接受后用真实服务核验。三端仍要执行端侧预检和隔离验证。恢复时按 [current.md](../../../current.md) 的路径和候选 SHA 检查后续两份独立审查与托管集成收据。任务维持 active，S4 OPEN。
