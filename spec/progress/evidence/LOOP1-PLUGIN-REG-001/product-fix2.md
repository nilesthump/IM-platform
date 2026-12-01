# Registry 历史版本读取与卷恢复修复

独立常规审查在 `fc3f3f517064123710d624b83a4183ce89d966d9` 拒绝了候选。该候选未送专项或 CI。[原始报告](product-regular-fc3f3f51.md)的 SHA-256 为 `0d9785257dc5936ee54e8d5512c37e2b7525594cd3eec6c7d6b8ce1f615b1ba5`。第一次产品审查和所有先前证据仍可查阅。

修复者 /root/product_fix2 在已分配工作树 `H:/.codex/worktrees/reg/IM-platform`、任务分支 `task/LOOP1-PLUGIN-REG-001` 提交 `5ca59e09bbc9a432a3dc7b8e2b8248a517f26d62`。PR116 已接受、同步的 actual main 为 `21b9e363b005f48d5a8c61abca8dd144fb1715f8`。当前修复和交接归该修复者。本轮使用外部研究记录 `R-REG-product-fix2`，父运行 `R-REG-01a22c11`，关联第二轮审查 `R-REG-final-regular2`。

## 实际行为

- Gateway 和 Core 复用已授权的 Tomcat/Spring 配置，保留末段经过百分号编码的正斜线和反斜线，Core 在原始路径分段后解码一次。Java 实际入口验证 GET 以外方法、其他路由、对话段和插件段各自对两种分隔符返回 400，共八例。
- 两端数据库各存入反斜线、字面 `%5C`、U+2028、U+0085 四个额外的 v1 标签。每条历史 ZIP 内的清单、组件和内容摘要都与对应数据库行一致；有授权用户的 200 全响应、无授权成员的 403、响应关联及复原后的原包逐项比对。
- 恢复核验器按 psql 原始字节记录边界切分，随后严格解码每行 UTF-8。Java 从 Go 的停写 PostgreSQL dump 和 A01 归档恢复。数据库直接输出的 JSON 版本包含 U+2028 的 `E2 80 A8` 和 U+0085 的 `C2 85`。在一次性恢复副本注入缺失和损坏后，核验器继续处理每个引用并按契约退出 1。
- [健康副本报告](product-fix2-intact.jsonl)记录十二个版本全部完好。[注入故障后报告](product-fix2-damaged.jsonl)记录一个缺失、一个摘要损坏、十个完好。两份文件逐字节取自恢复容器的 stdout。测试比较每一项的插件 ID、精确版本和对应状态，并检查总条数。

## 本地验证

表中的 SNAP 为 `C:/Users/21441/AppData/Local/Temp/reg-product-fix2-01a22c11`。命令均在修复者环境运行。Docker 项目按所有权检查清理；原 ADR-0004 延后的好友拒绝场景记录在 TLS 输出中。

| 命令 | 退出码 | 结果 |
| --- | ---: | --- |
| `python -Xutf8 -B tests/e2e/go_tls_messaging.py --profile go --registry-handoff SNAP` | 0 | Go 公共 HTTPS/WSS 全程通过，导出快照；73.750 s |
| `python -Xutf8 -B tests/e2e/go_tls_messaging.py --profile java --registry-handoff SNAP` | 0 | Java 公共 HTTPS/WSS 全程通过，跨实现恢复十二个版本并定位两项故障；212.360 s |
| `DB_TEST_ENABLE=1 python -B -m unittest discover -s tests/database -v` | 0 | 真实 PostgreSQL 16，13 项，无跳过。经外部既有隔离脚本 product-fix1-postgres.py 创建和清理数据库，18.172 s |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 0 | PASS，1.188 s |
| `python -Xutf8 -B -m unittest discover -s tests/architecture -q` | 0 | 99 项，环境条件跳过一项，28.407 s |
| `go -C backend/go test ./...` | 0 | 编译与测试通过，0.625 s |
| `python -Xutf8 -B contracts/plugin-api/verify.py` | 0 | v1 共 79 个向量、16 项变异控制 |
| `node contracts/plugin-api/verify-registry.mjs` | 0 | 五个签名包、28 个拒绝、25 项读取、20 项登记 |
| `python -Xutf8 -B -m unittest discover -s tests/contract/group -q` | 0 | 29 项通过，31.000 s |
| `python -Xutf8 -B -m unittest discover -s tests/ci -q` | 0 | 42 项，环境条件跳过四项，9.625 s |
| `pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` | 0 | 9 个公开操作、15 个变异回归，6.297 s |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 0 | 已提交修复 5ca59e09，任务仅在 review，工作树干净 |

首次注册提示时，PowerShell 将中文弯引号解析为引号，写文件失败，Recorder 如实返回提示文件缺失。改用逐字文本后注册、启动成功，产品变更均发生在启动之后。启动阶段另一次只读搜索误用了 shell 路径语法，改用两个目录参数后成功。

本地记录供两次独立审查使用。下一步由协调者以本次交接后的精确 HEAD，相对 PR116 的全量差异依次安排 fresh 常规独立审查和不同 fresh 错误专项。两次均通过后执行适用托管 CI、受保护合入、实际 main 验收和同步。S4 OPEN。
