# Registry 契约第二轮修复

分配工作树为 `H:/.codex/worktrees/reg/IM-platform`，分支为 `task/LOOP1-PLUGIN-REG-001`。修复人 /root/contract_fix2。最后已验收并同步的 main 为 `1641505871f86b366c8da08621d1a6c07c1cb429`。前轮候选 `c6825d49a27968b7e793ea218e6e92f2b9ac0912` 常规审查通过，专项审查拒绝。两份原件已按原始字节归档，SHA-256 分别为 `dcb00980d544595e569e06aee9747c5b3e296002cf7a737e365b1bb0b22ab01b` 与 `8039c731c9a8bbb50dec7a4d3dcf041bf10905671de5b27f9dbc7b4e1385eacc`。[常规审查](contract-regular-c6825d49.md) · [专项审查](contract-special-c6825d49.md)

离线取用验证器检查当前身份与精确 grant，再读取用途资格、摘要和制品内容。已找到制品时，三种用途均将未查到 grant 的结果映射为 403。金样另外注入授权查询异常，断言原异常继续传播。PREVIEW 缺个人预览空间、PUBLIC 缺独立审核、缺可信密钥、失效绑定或非成员均为 403。TEST 使用授予行内的邀请及同意字段。登记与取用的无有效会话金样均为 401。真实会话解析、授权时序与内容读取等待双端实现。

## 本轮运行

| 命令 | 结果 |
| --- | --- |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 修改前 clean c6825d49，退出 0。 |
| `node contracts/plugin-api/verify-registry.mjs` | 修改前 5/28/19/19，修改后 5 个合法签名包、28 个非法包、25 个取用和 20 个登记转换，退出 0。 |
| `node special-c682-missing-grant.cjs`（专项原检查，哈希见原件） | 修改前退出 1，三种用途抛 TypeError。修改后退出 0，三种用途均返回 403，均未读取内容。 |
| `python -Xutf8 -B contracts/plugin-api/verify.py` | 79 个样例、16 个变异控制，退出 0。 |
| `pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` | 退出 0。 |
| `python -Xutf8 -B contracts/http/verify-group.py` 和 `python -Xutf8 -B -m unittest discover -s tests/contract/group -v` | 均退出 0，29 个群聊测试通过。 |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` 和 `python -Xutf8 -B -m unittest discover -s tests/architecture -v` | 均退出 0。Windows 执行 junction 测试，99 个用例中跳过 POSIX symlink 1 项。 |
| `python -Xutf8 -B -m unittest discover -s tests/database -v` | 3 个静态测试通过，10 个真实数据库用例跳过。新建隔离 PostgreSQL 16 的命令在启动前因自动审批服务用量限制被拒。 |
| `git diff --exit-code c6825d49a27968b7e793ea218e6e92f2b9ac0912 -- contracts/database tests/database` | 退出 0。该 SHA 的独立常规审查在 PostgreSQL 16 上运行全部 13 项并通过。0003 up/down 的 Git blob 分别为 a1381a94e96935a9768a595c15e2424b0f13a6cc 和 06bda1ee99f1eed69c0327cfcb0ec3eae169ebd7。 |

Recorder 为 `R-REG-c682-fix2`，父运行为 `R-REG-01a22c11`，关联 `R-REG-c682-special`。发现阶段的恢复读取先于注册；第一次注册通过 PowerShell 管道传递的 Base64 被拒绝，随后使用相同可见 prompt 的 UTF-8 文件注册成功。修复前后的专项检查均保留实际退出码。

REG active，S4 OPEN。修复提交须重新进行 fresh 常规及不同 fresh 错误专项审查，通过后再运行 exact-head CI、受保护合入、验证实际 main 并安全同步。双端产品仍在契约切片之后。
