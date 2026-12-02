# Wasm Action 参数可持久化边界

## 人工决定

原问题：“Wasm Action 的契约校验器接受含 U+0000 的文本，PostgreSQL 16 实测无法原样保存。类似地，JSONB 无法保存部分合法的有限 JSON 数值。是否批准把这些无法原样持久化的 Action 参数冻结为现有的 rejected/invalid，并记录拒绝审计？这将决定 Go、Java 对同一输入的公开结果。”

答复：“批准冻结为 rejected/invalid，保留拒绝审计”。

既有权限、错误原因与迁移 0004 足以承载这项决定。格式合法且形状正确的请求到达 Core 后，每次先鉴权，再按解码后的参数值检查存储域。授权拒绝和参数拒绝都逐次记录。数值拼写等价规则继续适用。数据库、审计及提交结果未知时沿原故障边界传播。产品接入、更新后的常规审查和错误专项审查、托管验收及集成均待完成。S4 OPEN。

## 本地验证

基线提交 `bb1ddb822736658c65c6d33c5292482b3a82b3c6`，分支 `task/LOOP1-PLUGIN-WASM-001`，分配根 `H:/.codex/worktrees/w-2228/IM-platform`。下列命令由实现者运行，退出码均为 0。

| 命令 | 观测 |
| --- | --- |
| `python -Xutf8 -B contracts/plugin-api/verify-wasm-guest.py` | 身份、结构相等、旧 ABI 和新存储向量通过。14 组参数及 6 个独立同键序列覆盖鉴权优先、重复拒绝、提交后再次拒绝、等值重放、精确数值冲突；额外覆盖 5,000 位系数和指数。 |
| `DB_TEST_ENABLE=1 python3 -Xutf8 -B -m unittest discover -s tests/database -v` | 临时 PostgreSQL 16.14 UTF8（Debian），工作树只读挂载、禁用网络，16 项全部通过。PG 确认每组原始输入的 JSON 语法、jsonb 输入结果和等价形式可存储；相同事件和 requestId 有两行 invalid 审计，消息数、KV、成功回执和违规计数未增加。现有审计约束失败回滚测试通过。 |
| `node contracts/plugin-api/verify-wasm-guest.mjs` | 原编译来宾完成事件、Query、TEXT Action 往返。 |
| `python -Xutf8 -B contracts/plugin-api/verify.py`、`python -Xutf8 -B contracts/plugin-api/verify-instance-grants.py`、`node contracts/plugin-api/verify-registry.mjs` | 79 个 v1 输出样本、20 种授权形状、23 个用途和权限组合及 Registry 2.0 校验通过。 |
| `python -Xutf8 -B tools/verify_frozen_architecture.py`、`python -Xutf8 -B ci/check_architecture.py --scope all --json` | canonical/PDF 哈希与适用架构检查通过。 |

`python -Xutf8 -B -m unittest discover -s tests/architecture` 运行 99 项、成功、1 项跳过。`pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Development` 通过。实现工作树保留原 worker 文件，Acceptance 模式由协调者在干净的已提交候选上执行。

真实数据库的嵌套 U+0000 值、成员名、TEXT 参数和状态键的 JSON 输入合法；对应 jsonb 输入报告 22P05，UTF8 text 转换检测到零字节时报 22021。超数值域报告 22003。直接转换 `10e-16384`、`-0e-16384` 也报告 22003，但两个数学值各有原样可存的 `1e-16383`、`0`。前一种拼写与后一种拼写必须能用同一请求身份重放。离线校验在合法 JSON 解析后检查末位非零数字及数量级，避免二进制浮点、上下文舍入及宿主整数位数限制改变公开结果。

独立常规审查、另一独立错误专项审查及精确候选 CI 均待协调者按最终提交启动；主目录最后已验收 `baf923bfbadf075b0cd1359837c38e2180cf4651`。既有 worker 五页实例化拒绝存在被误判为进程故障的问题；其未跟踪文件属于原产品作者，待本冻结独立验收后恢复。正式 Go、Java 服务尚未验证这项冻结。Research Recorder `R-20261202T125045Z-2a695ee0-7375-4d86-90f6-fcea700d7000` 位于本机临时研究目录 `%TEMP%/wasm-action-freeze-c1`，使用 prospective_resume 记录。
