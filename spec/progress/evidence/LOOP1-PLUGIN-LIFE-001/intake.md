# LIFE 领取与基线核验

2026-12-19，分支 `task/LOOP1-PLUGIN-LIFE-001`，协调者 /root。原任务在五个队列中唯一为 done，§20 的两项前置 WASM 和 UI 均已完成，没有同名 LIFE 卡。通过 Codex 重新附加已结项的干净工作树，`git rev-parse --show-toplevel` 与所分配的 `H:/.codex/worktrees/u/IM-platform` 一致。主目录的 recovery 分支、原有两个修改文件和其余本地工作均未纳入分支。

## 上一任务收尾

[PR134 独立验收](pr134-main-audit.json) 的文件 SHA-256 为 `e210ae95f242e932f80cc0633670c4cc316f81c053599130edf0a63916fefe9f`。按上一卡指定的外部 release 目录核实两份独立报告摘要、干净检出和同一候选。/root/close_regular、/root/close_error 先后通过 `85281aa191861d8f8ba41b1b0361810d57b8294f`，/root/close_audit 核验受保护合入及同步。PR134 的第一父提交为 PR133 实际主线 `ba2b8d950e0584e48693ae6d6c90094e994d2c66`，第二父提交为结项候选，候选树与合入树相同。

| 托管运行 | 绑定提交 | 复核结果 |
| --- | --- | --- |
| [推送 50466516341](https://github.com/nilesthump/IM-platform/actions/runs/50466516341) | 85281aa1 | 5 项成功，8 项按分类未启用 |
| [PR 50466544603](https://github.com/nilesthump/IM-platform/actions/runs/50466544603) | 85281aa1 | 5 项成功，8 项按分类未启用 |
| [实际主线 50467235469](https://github.com/nilesthump/IM-platform/actions/runs/50467235469) | f8cdcfb8 | 5 项成功，8 项按分类未启用 |

从独立收据逐项比对了实际作业与分类结果，选中的是 classify、architecture、source_go、source_java 和 gate。同步收据摘要匹配，前后 782 个本地路径与索引核验相同。主目录、已附加工作树的起点及本地 origin/main 均为 `f8cdcfb81099e8121e47086766680efdd6cb7c5e`。本次核验沿用已归档的独立托管证据，未重新触发历史运行。

## 现状与缺口

- [设计输入](../LOOP1-S4-ARCH-001/startup.md) 的 SHA-256 与 manifest 一致。第 39 页表 4.5 是设计草案，第 70 页 G04 明列安装权限、审计、排空和人工恢复未定。详见[待决提案](proposal.md)。
- [0001](../../../../contracts/database/migrations/0001_initial.up.sql) 已有实例行和版本外键。0003 和 0005 增加登记及取用条件，0004 保留跨版本执行结果、Action 收据与尝试。0006 的群选择固定版本与用途，历史收据不可改写。尚无覆盖整个生命周期的命令回执、排空和失败恢复记录。旧版本升级按现行 v1 金样验证，不可套用分类制品的暂停语义。
- Go 的 `core/wasm_dispatch.go` 和 Java 的 `core/im/WasmDispatch.java` 扫描有来源而无结果的事件。须区分已接受的原事件重试与此前未授予订阅的事件。两端的业务和呈现分别核对版本、授权格式与用途。仅有格式 2 的呈现权不允许扩大业务授权。
- [数据库说明](../../../../contracts/database/README.md) 已规定 Action 审计失败回滚。新决定只涉及新增操作的审计及恢复。旧 ABI v1 没有迁移函数。

## 本地基线

下列命令在已附加工作树退出 0。前两项于 PR134 干净基线执行。其余契约及架构测试在新分支、建卡前执行。

| 命令 | 结果 |
| --- | --- |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 5 个队列、48 张卡，UI done，工作树干净 |
| `python -Xutf8 -B tools/verify_frozen_architecture.py` | 正文、历史 PDF、谱系和语义结构匹配 |
| `python -Xutf8 -B contracts/plugin-api/verify.py` | 79 项样例、16 项变异检查 |
| `node contracts/plugin-api/verify-registry.mjs` | Registry 2.0 和 2.1 的 5 个及 3 个签名包、拒绝与授权用例通过 |
| `python -Xutf8 -B contracts/plugin-api/verify-instance-grants.py` | 20 项存储形状、23 项用途和权限用例 |
| `python -Xutf8 -B contracts/plugin-api/verify-wasm-guest.py` | ABI、调用身份、存储与重试通过 |
| `python -Xutf8 -B contracts/http/verify-group.py` | 35 项正例、30 项反例 |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 无违规 |
| `python -Xutf8 -B -m unittest discover -s tests/architecture` | 104 项中通过 103，Windows 按平台跳过 POSIX 符号链接用例 |

## 实例锁实验

执行 `python -Xutf8 -B spec/progress/evidence/LOOP1-PLUGIN-LIFE-001/drain.py`，退出 0，用时 9.422 秒。[脚本](drain.py) 使用已有 postgres:16 本机镜像、隔离网络和一次性内存数据目录，禁用 TCP 监听，运行 0001 至 0006 的原始升级 SQL。只构造满足表约束的测试行，未签发真实授权。脚本通过容器内本地套接字访问，退出时已停止实验容器。首次输出保留在提交 `89d62e6e2af5834db29dd12b421c759b5fe8ca31` 的同路径，SHA-256 为 `cb2b9f312081051057780ca3d0f0596242add4fb18dec95c85eecabee6a66239`。当前 [drain.json](drain.json) 对应下文最终复测。

在 PostgreSQL 16.14 的 READ COMMITTED 下，写者锁住目标实例，私有值从 0 改为 1 但未提交。普通查询仍得到 0。另一次申请相同行锁设置 5 秒超时，返回 55P03，包含启动客户端的耗时为 5,203 毫秒。活动版本仍为 1。再次等待时通过 pg_blocking_pids 确认阻塞者，同群另一实例和会话序号更新成功。写者提交后，等待方取得锁并以后一条查询读到 1。该事务退出后，另一写者成功改为 2。

结论只适用于遵循同一实例锁的数据库事务。行锁能排在先前写者之后，释放后无法持续阻止后续写入。长时间等待不应先锁住整个群。实验没有验证宿主在途调用、HTTP、ACK、签名包、真实升级或吞吐。5 秒为受控注入值，不能由一次实验推定生产期限。

## 研究记录和限制

恢复运行 `R-20261219T101858Z-83569fa1-ee8e-4da0-8722-b15244e6dad3` 按 prospective_resume 完成并验证，启动读取不算完整事前记录。系统默认 Python 2.7 初次未能启动 Recorder，已用仓库脚本和随附 Python 3 恢复。领取运行 `R-LIFE-1219-01a28dcd` 和只读盘点 `R-LIFE-1219-01a28dcd-gap` 单独保留。只读盘点曾有参数及事件转义错误，修正后按架构阻塞结束并通过结构校验。Git 全局忽略文件读取告警保留，原始分支索引锁、容器管道、工作树目录和证据写入受限，分别经授权重试。研究记录、本地结果和产品验收分别判断。

## 2026-12-20 专项失败及复测

原候选 `89d62e6e2af5834db29dd12b421c759b5fe8ca31` 经 /root/life_intake_review 常规 PASS、/root/life_intake_error 专项 FAIL，未推送。两份报告的 SHA-256 分别为 `600f079f932c4ddef32fdaa52c5d41e12a64cf4a2d2a7184aa82d884a5d952b6` 和 `64bb62a0c6409c27ee093d5f305c7a20955773d1e5baf31234a041751807eca3`。审查与集成收据位于 `C:/Users/21441/.codex/visualizations/2026/12/19/01a28dcd-157d-7123-be97-5095fd26053a/`。以候选完整 40 位提交号替换 `<sha>`，依次核对 `regular-<sha>.json`、`error-<sha>.json`、`integration-<sha>.json`。只有报告所列提交与候选相同才可采用。

- E1 原脚本把全部启动错误当作未就绪。实测本机镜像初始化时 PID 1 为 bash，正式服务为 postgres。现仅前者及后者的 pg_isready 拒绝连接或无响应（1、2）可在原期限内重试。命令执行错误保留非零状态，读取失败、未知进程和异常输出直接失败。
- E2 原脚本会在空结果或非法值后继续轮询，后续成功可掩盖故障。现只去掉一处行结束符，两处 SELECT EXISTS 都只对 f 重试，t 返回，其他结果连同原查询明确报错。
- 按原名固定六份升级 SQL，新增迁移不会混入这次实验。任何一份无法读取时终止。保留 finally 中带退出码检查的容器停止操作，清理失败时保留原始异常链，不输出成功 JSON。

/root/life_fix_resume 在指定工作树用 Python 3 执行前述冻结架构与干净 Acceptance 基线，均退出 0。原默认 Python 2.7 导致首次恢复检查失败，调整本进程 PATH 后通过。Docker 引擎起初未启动，启动阶段遇到连接失败和超时。就绪后确认无残留实验容器，随后检查临时容器进程名并停止。

| 本地复测 | 结果 |
| --- | --- |
| `python -Xutf8 -B spec/progress/evidence/LOOP1-PLUGIN-LIFE-001/drain.py` | 初修 11.516 秒，锁超时 5,312 毫秒。固定六个原名后重跑 11.203 秒，锁超时 5,266 毫秒，均退出 0，除耗时外与首测相同。无网络容器已停止。 |
| `python -Xutf8 -B -c` 隔离替身（下文运行记录保存完整参数） | 退出 0。Docker 首次错误后接成功和持续错误分别注入 1、2、3、125、126、127，均首轮失败且未执行 SHOW。两处布尔查询各注入空、非法、夹带空白及多行结果后接 t，均首轮失败。f 后接 t 完成。清理异常与原始异常均可见。逐个模拟六份 SQL 缺失，均终止。 |
| 同一替身调用 Git 自带 sh 执行原启动片段，替换进程名输入和 pg_isready | 退出 0。初始化等待，0 就绪，1、2 等待，3、127 原码失败，未知进程及读取失败终止。首次替身在 Windows 输入 CRLF 触发拒绝，按 Linux 真实输入改送 LF 字节后复验。 |
| `python -Xutf8 -B -m unittest discover -s tests/architecture` | 退出 0。104 项中通过 103，平台跳过 1 项。 |

最终脚本 SHA-256 为 `cda3dca2da4b51c282b5e5a391e423536a008d65516a9d5c5722a1c6041b63f2`，JSON 为 `80cbb22a9d1b968be630b318572feb10e379bfff42d28614657c8a6587681241`。上文外部目录下 `fix2-research/runs/R-LIFE-FIX2-01a28dcd/events.jsonl` 记录命令。首次注册时 --research-root 在子命令之前被拒，调整位置后重新登记原请求和续接提示，以 prospective_resume 启动，先前读取未记为完整跟踪。修复自测不代替最终提交的独立双审和托管验收。
