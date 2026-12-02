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

## 首轮常规审查与修复

/root/regular1 在干净提交 `c0b67ff6bd3375a5f56013917cf7d926d63bb5dd` 判定 **FAIL**。合法的嵌套状态值在解析与请求结构校验后进入存储检查，递归调用耗尽 Python 调用栈，审查者确认该值应取得正常的存储判定。专项审查当时未启动。原始报告 `C:/Users/21441/.codex/visualizations/2026/12/02/01a236bd-35b4-7e91-80df-9fbb0ef3fc9c/release/regular1.json` 的 SHA-256 为 `0c58bfd90795e5d03d7084093432eb9c086b5aa16fd405b23f83b2a540928916`。

/root/fix1 在同一分配工作树与分支中将存储检查和 Unicode 校验共用的标量遍历改为显式栈。重放时也逐对迭代比较对象成员和数组项。修复后的测试通过 64 KiB mailbox 和 Request 校验读取五次同键调用，分别记录一次 committed、一次数字等值 replayed、一次布尔值 conflict、两次含 NUL 的 invalid，最终只有一个成功回执。

本地复验中，以上表内的来宾、Plugin、授权、Registry、架构校验均退出 0。数据库命令在独立禁网容器内针对 PostgreSQL 16.14 UTF8 运行，16/16 通过。架构测试共 99 项，98 项通过、1 项按平台跳过。恢复检查 Development 通过。开发期间一次 NUL 字面量转义错误被既有回归捕获，修正后全套通过。Windows 默认 Python 2 导致初次恢复检查失败，改用随附的 Python 3 后通过。Recorder 运行 `R-20261202T131259Z-ec9d8e75-bae6-4e70-bc8e-4ca28fc1d956` 保存在上述临时研究目录。修复后候选尚待两名新的独立审查者、精确提交托管 CI、集成与主目录同步；正式双端运行及 S4 验收仍待执行。
