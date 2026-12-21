# FIX 冻结本地验证

2026-12-21。分支 `task/LOOP1-PLUGIN-FIX-001`，Codex 附加工作树 `H:/.codex/worktrees/u/IM-platform`。最近良好提交为 PR137 实际主线 `1c1ee47f083f7e40ff5dca978a9f15800be193cf`。 /root 负责任务、审批、架构、签名、邮箱、HTTP 与契约测试，/root/db_freeze 负责迁移和迁移账本校验，交还写权后由 /root 追加创建事件与 Action 绑定并复测。历史 0001–0007 不变。当前验证不含产品执行、三端 GUI 或 S4 Gate。

## 变更和限制

[ADR-0022](../../../../architecture/decisions/ADR-0022-plugin-messages-and-polls.md) 对应[三项授权](human-approval.md)。2.2 是新签名业务格式，受限格式 3 授权与旧授权区分。保留原来宾调用约定及资源边界，投票消息固定两个不同选项，受信宿主取得用户确认。来宾不能取得任意私有读写权。签名向量仅供验证登记，不能代替能运行的 Poll。

发起事件 ID 作为实例内 Action 请求号。多个插件可处理同一事件，所以消息表另分配会话内唯一请求号，重试由成功回执引用原消息。v1 实时与 Sync 的同一行投影使用这一个消息请求号。受理后只向原实例交付定向事件，计数依据已确认的匹配回执。未确认不计票，授权和审计不能跳过。迁移使用旧权限与新格式并读，受理与尝试不可覆盖，存在新数据时拒绝有损降级。

测试仅对明确的非法样例预期契约或数据库错误。SQL 触发器中止不一致操作，审计失败导致同笔受理全部回滚。未知失败正常传播，原有超时和进程清理仍须执行。迁移负例使用合成行，不代表用户、签名或部署环境具有执行权限。

## 命令与结果

以下在已附加工作树执行，退出码均为 0。阶段性试跑和修复另列。

| 命令 | 结果 |
| --- | --- |
| `python -Xutf8 -B tools/verify_frozen_architecture.py` | 新正文 ab409ef0、历史 PDF 和批准来源匹配 |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Development` | 50 张任务卡，FIX 唯一 active，仅格式检查 |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 全范围零违规 |
| `python -Xutf8 -B -m unittest discover -s tests/architecture` | 104 项中 103 项通过，平台跳过 1 项，保留弃用提示 |
| `python -Xutf8 -B contracts/websocket/verify.py` | 8 正、10 负、23 项结构及 26 项行为变异 |
| `python -Xutf8 -B contracts/plugin-api/verify.py` | v1 共 79 个结果，16 项变异 |
| `python -Xutf8 -B contracts/plugin-api/verify-instance-grants.py` | 20 项存储形状、23 项用途及授权 |
| `python -Xutf8 -B contracts/plugin-api/verify-wasm-guest.py` 与 `node contracts/plugin-api/verify-wasm-guest.mjs` | 原 ABI 校验及编译来宾往返通过 |
| `node contracts/plugin-api/verify-registry.mjs` | 2.0、2.1 旧包及 2.2 签名与跨格式拒绝 |
| `pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` | 24 项错误，6 正、21 负、15 项变异 |
| `python -Xutf8 -B -m unittest discover -s tests/contract/group -v` | 最终 53 项，32.397 秒，包含新消息、授权、回退及投票 |
| 下列隔离命令 | PostgreSQL 16.14，23 项全部通过，39.811 秒，含双连接竞争、审计失败、重放身份、绑定和回退 |

```powershell
docker run --rm --pull=never --network none --user postgres --entrypoint sh --mount 'type=bind,src=H:/.codex/worktrees/u/IM-platform/contracts,dst=/repo/contracts,readonly' --mount 'type=bind,src=H:/.codex/worktrees/u/IM-platform/tests/database,dst=/repo/tests/database,readonly' -w /repo -e PYTHONDONTWRITEBYTECODE=1 -e PGHOST=/tmp -e PGUSER=postgres -e PGDATABASE=postgres -e DB_TEST_ENABLE=1 im-db-review-runtime:latest -ec "initdb -D /tmp/review-db -A trust --encoding=UTF8 --no-locale >/dev/null && pg_ctl -D /tmp/review-db -o '-k /tmp -c listen_addresses=' -l /tmp/review-log -w start && psql -XtAc 'show server_version' && python3 -Xutf8 -B -m unittest discover -s tests/database -v"
```

开发恢复初次未找到单列的工具路径，补入任务卡后复测通过。首次截取架构检查输出时下游提前关闭管道，出现 Broken pipe，已改为完整接收后解析，复跑无违规。初次 52 项群契约和数据库首次 23 项通过后，补充原身份重放及创建绑定约束，以上报告采用复测。审查仍需按候选 SHA 独立核对所有文件、检查和提交范围。

## 首轮常规审查及修复

分支 `task/LOOP1-PLUGIN-FIX-001`。首轮冻结 `d9f43c64447fd86ee0ba40cb2188cc5fb325d9bc` 常规独立审查 FAIL，未做错误专项，未推送。/root/fix_d9f43c64 已修复群呈现签名与授权格式配对、投票拒绝及撤权后重放反例。修复提交必须重新依次完成两项独立审查。 首轮收据位于会话目录 `C:/Users/21441/.codex/visualizations/2026/12/21/01a29629-dc0a-78e0-a43a-40d967360b84/regular-d9f43c64447fd86ee0ba40cb2188cc5fb325d9bc.json`，SHA256 `7a02e92e111da522ca952bbe195da2faa0f61c10de0386d848de812d335cf8ac`。

- R1。先在任务卡登记呈现契约及对应测试路径。选择和读取按原签名区分 2.1 与格式 2、受管理的 2.2 BUSINESS 与格式 3。保留仅消息样包，另签版本 2.0.1，验证双插槽并拒绝交叉授权、缺失或撤销会话权限、错误用途、非业务 2.2。仅捕获契约校验器已定义的非法授权，拒绝授权并隐藏投影。
- R2。15 组具体拒绝输入逐一测试首次提交和已有受理后的请求。独立检查当前成员、群和原消息、版本与摘要、实际授权、启用状态、同意和签名密钥。原请求受理后按已提交 Action 计一票，随后重试、异输入、另一请求号、撤销事件授权后原样重试，分别验证结果和审计分类。最后一次返回 403，受理和票数均不增加。仅为契约验证，仍需真实宿主、双后端及托管验收。

在同一工作树复测，命令同上，退出均为 0。初始干净恢复 `-Mode Acceptance` 通过。签名 Registry、HTTP、冻结正文和全范围架构检查通过。架构测试 21.803 秒，103 项通过，1 项平台跳过，保留弃用提示。隔离 PostgreSQL 16.14 运行 23 项全部通过，39.812 秒。群契约增加 `-p 'test_p*.py'` 运行专项 16 项全部通过，0.399 秒。群契约全量 55 项全部通过，32.910 秒。修复提交的干净恢复另见会话目录 `research/runs/R-FIX-repair-d9f43c64` 中的命令记录。两次审查和集成收据按修复提交完整 SHA 单独核对。
