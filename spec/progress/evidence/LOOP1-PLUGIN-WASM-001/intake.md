# WASM 任务领取记录

## 已验收起点

`LOOP1-PLUGIN-REG-001` 在 done 队列中唯一存在。PR117 验收 Registry 产品，PR118 的收尾候选为 `e201a0f86281093e0c2e9c5dd3e1a8130b93099e`，实际 main 为 `8bd8f86b6b958138ca83cc98bdc94aa441f158bf`。`/root/closure_regular` 与 `/root/closure_special` 的两项审查通过，push 46620033289、PR 46620090469、actual-main 46620751145 各 5 项选中成功，8 项依分类不运行；独立审计确认受保护合入并保全 782 条本地路径。完整独立收据按原字节保存在 [pr118-main-audit.json](pr118-main-audit.json)，SHA-256 `dd6dca6c6300cd4cb2debcf1ba671d67ca28d72931773f1729d40d15dbb5c8b7`。

## 设计输入与技术边界

设计来源见 [S4 启动记录](../LOOP1-S4-ARCH-001/startup.md)。设计书第 9 页表 2.6 要求先以固定输入对照内嵌引擎与 Plugin Host 管理的受控进程，观测内存、CPU/执行量、中断、连续异常、并行基础 IM。第 11、70、72 页区分连续违规停用与需原型验证的参数。已接受的 ADR-0015 将引擎及配额决定留给 WASM；现行 policy-v1 已将连续违规阈值定为 3。两个 profile 的现有宿主入口只提供健康检查。

本次人工决定：

> 同意先验证 Wasmtime，两种部署方式均可评估

产品选型仍须提交部署与双 profile 适配、资源限制和故障观测数据，按 §2.1–2.3 完成独立冻结。原型不扩展 v1 或 Registry 2.0 的权限及协议。

## 本地启动检查

- `git rev-parse --show-toplevel` 为已分配的 `H:/.codex/worktrees/w-3259/IM-platform`。初始干净 HEAD 与已同步的 PR118 main 一致。
- 当前 canonical 与历史 PDF 的 SHA-256 分别为 `9ce1773a03707d370e1cc168e29c59bbe77e48f90050fb5e43ed9c72eab749fe`、`546915f639f30cd294f11390da3ade2ce6a85b620bf55727c2a90ca6017d7510`，与 manifest 相符。
- 在 PR118 干净基线运行 `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` 返回 0，核对五个队列及 46 个已有 Task Spec。任务分支使用 Python 3、禁用字节码缓存、独立 Go 缓存。
- 研究记录 `R-WASM-DEC01` 与 `R-WASM-WRITER-DEC01` 保留启动检查早于记录的事实。产品验收由独立 Review 与 CI 决定。

初稿恢复检查发现两个输入使用了路径集合简写。已逐一写出实际文件名，便于自动解析。领取后执行以下本地检查：

| 命令 | 实际结果 |
| --- | --- |
| `python -Xutf8 -B tools/verify_frozen_architecture.py` | 退出 0，v1.1 正文及历史 PDF 来源完整。 |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 退出 0，violations 为空。 |
| `python -Xutf8 -B -m unittest discover -s tests/architecture` | 退出 0，99 项中通过 98 项，跳过 POSIX 专属符号链接测试；Windows junction 用例已运行。 |
| `python -Xutf8 -B contracts/plugin-api/verify.py` | 退出 0，79 个规范结果、16 个变异控制通过。 |
| `node contracts/plugin-api/verify-registry.mjs` | 退出 0，5 个签名包、28 个非法输入、25 个授权读取、20 个登记状态转换、2 个 HTTPS 操作通过。 |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Development` | 路径修正后退出 0，五个队列共 47 个 Task Spec，WASM 在 backlog 唯一存在。 |

## Wasmtime 50.0.1 的部署比较

同一固定模块分别在 Go、Java 原型宿主内嵌执行，或交由宿主管理的单个常驻子进程执行。两者与 PR118 构建的 IM 服务并行运行在同一台 Docker Desktop Linux VM。每次只挂起一项来宾调用。下表中峰值为两段容器 cgroup 采样的较大值，耗时是各条件的 p95。原始逐消息值、固定输入和复现步骤随实验包存档。

| Profile | 宿主模式 | 峰值内存 MiB | 来宾正常调用 ms | 发送方 WSS ACK ms | 接收方消息 ms |
| --- | --- | ---: | ---: | ---: | ---: |
| Go | 无插件负载 | — | — | 5.64 | 501.54 |
| Go | 内嵌 | 13.62 | 9.26 | 7.38 | 500.93 |
| Go | 受控子进程 | 15.65 | 9.38 | 7.26 | 501.87 |
| Java | 无插件负载 | — | — | 35.14 | 532.85 |
| Java | 内嵌 | 42.70 | 7.11 | 37.55 | 534.64 |
| Java | 受控子进程 | 70.61 | 7.66 | 43.18 | 533.93 |

每个 profile 的三种条件各有 48 条实测消息，另有 8 条预热消息；发送方 ACK、接收方消息及数据库记录共核对每端 152 条。来宾调用耗时包含该原型每次创建 engine/store 并编译固定模块的成本。IM 服务单独运行，宿主的输入由实验驱动。实验覆盖并行 IM 观察，Registry 真实制品加载、生产授权、Owner 通知、租户并发及存储总预算仍待产品验证。

固定模块验证燃料耗尽、超时中断、线性内存拒绝、来宾 trap、成功清零、连续三次违规后拒绝执行。Wasmtime C API 的 store limiter 能限制增长，但来宾可以忽略增长返回值并正常返回。宿主从调用正常结束这一结果无法识别本次内存违规，也无法据此准确计数。生产选择必须说明宿主如何独立观察并记录越限。

同一固定模块还在 Wasmtime 50.0.1 Rust SDK 的 `ResourceLimiter` 下执行。返回值均为 42 且无 trap：正常调用的拒绝计数为 0；在一页上限处申请增长的调用被拒后仍正常返回，宿主记录 1 次拒绝，内存保持一页；上限改为两页后增长成功，拒绝计数为 0。这组数据验证了宿主侧独立观测。它只覆盖内存增长这一种资源。

## 提请冻结的方案

建议把 Wasmtime 放在 Plugin Host 管理的常驻受控子进程。Go、Java 适配器负责调度和故障处理，Core 保留逐次鉴权和权威数据；宿主使用可信计量驱动违规计数。可将 Rust worker 限于两端共用的执行与限额适配，先取得新生产语言及依赖边界的明确批准。Java 受控进程实测使用子 JVM；共用原生 worker 的开销仍需测量。

本次 1,000 fuel、20 ms 计时、64 KiB 线性内存及单个在途请求用于触发和观测实验结果。正式每次调用、每实例并发及持久存储额度尚需代表性业务样本；容器峰值内存与 Windows 私有提交量按各自测量口径报告。开发者可在冻结候选中提交双 profile 适配、资源观测规则和额度，并通过独立双审、托管 CI 与主目录同步。产品启动以已接受的决定为准。


[Linux 测量汇总](linux-summary.json) 的 SHA-256 是 `5eebba7982aefbe3beb3c85764a5f1b04eed8cbd66833b981441e767f431b5b9`。[复现实验包](prototype-evidence.zip) 的 SHA-256 是 `a2ae6c875da6ce5c2d143a0d5a575d62aa0fab832009c509941289601fd0fe33`。已逐项验证包内 manifest 对应的 58 个文件，并确认单独保存的汇总与压缩包中的字节一致。实验命令见包内 `REPLAY.md`，原始 IM 结果见 `linux-measurements/`，宿主内存对照见 `watch-memory/`。
