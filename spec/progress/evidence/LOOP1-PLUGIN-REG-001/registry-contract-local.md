# Registry 2.0 契约与增量迁移本地验证

基线为已同步 PR115 主线 `1641505871f86b366c8da08621d1a6c07c1cb429`。写作工作树为 `H:/.codex/worktrees/reg/IM-platform`，分支 `task/LOOP1-PLUGIN-REG-001`。公开范围见[本轮授权](registry-contract-authorization.md)。PR115 独立常规、专项、push、PR、actual main、受保护同步及 782 路径指纹可从[独立审计](pr115/freeze-audit.json)逐项校验。审计文件的 SHA-256 为 `a2b9b78f1b3042d0014883c09c1c00e56cb4d41c5809a41e2b596e9b5d58ddbd`。

| 在任务工作树运行的命令 | 本地结果 |
| --- | --- |
| `node contracts/plugin-api/verify-registry.mjs` | 5 个真实 Ed25519 签名包，含换钥与同版本替换向量。28 项包负例、19 个用途/授权读取、16 个登记状态变更、两项 OpenAPI 与现行错误目录核对。 |
| `DB_TEST_ENABLE=1 python3 -B -m unittest discover -s tests/database -v` | 临时无外部网络的 PostgreSQL 16 容器与实际 psql，13 项通过，零跳过。测试临时 schema，包括旧版实例和历史消息外键、有新版时撤回保护及发布者限定的回执。容器检查后停止。 |
| `python -Xutf8 -B contracts/plugin-api/verify.py` | v1 保留 79 个规范用例及 16 个变异控制。 |
| `pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` | 19 个公共错误码、6 个正例、21 个负例、15 个变异控制。 |
| `python -Xutf8 -B contracts/http/verify-group.py` 及 `python -Xutf8 -B -m unittest discover -s tests/contract/group -p "test_*.py" -v` | 原 Group 正例 35、负例 30；29 项回归均通过，保留迁移列表的负面控制。 |
| `python -B -Xutf8 ci/check_architecture.py --scope all --json` | PASS，零 violations。 |

签名金样使用 RFC 8032 §7.1 中公开的测试密钥，以独立的 Python 编码器和 Ed25519 实现生成固定输入、签名、清单与包摘要，仓库内的 Node 标准库验证器逐一重新计算。上表登记和获取状态来自离线契约模型；真实 Core 的授权并发、故障注入、原子元数据提交和文件卷恢复另由产品切片验证。

Recorder 使用 `R-REG-CONTRACT-01a22c11`，父运行 `R-REG-01a22c11`。最初尝试重复使用父 prompt ID 被 Recorder 拒绝，随后以相同可见原文独立注册子 prompt，恢复记录后才开始本切片修改。待依次取得本候选 SHA 的 fresh 常规审查、不同 fresh 错误专项、实际托管检查、受保护集成与 main 同步。
