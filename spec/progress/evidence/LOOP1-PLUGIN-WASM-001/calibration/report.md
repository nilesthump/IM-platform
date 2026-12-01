# Wasmtime 执行进程与配额校准记录

本次裁决涉及一个部署方式和五个限额。Go 与 Java 的 Plugin Host 监督同一份 Rust 工作进程。候选为每次 400 万 fuel、50 ms 截止时间、256 KiB 来宾线性内存，每实例 1 个执行槽、每个活动 profile 的宿主共 2 槽，以及每实例 4 MiB 逻辑私有存储。[ADR 草案](ADR-0017-wasmtime-worker-draft.md) · [起草和送审授权](approval.md)

## 工作负载与运行环境

上一轮基于 PR118 的 IM 产品比较过两种部署，Go 和 Java 各核对 152 条消息。本轮用 Wasmtime 50.0.1 运行 Echo 字节回显与带初始选项计数的 Poll 投票。两者是实验程序。业务样本包含 Unicode、投票选项与选择分布变化，另有扩大输入和逐项触达上限的对照。Linux 静态 worker SHA-256 为 `329ba7b49aece52aef1e70f6bcb27bc4e5f4ff27b9c7ad0ba43af4275ccbf394`。两端均使用该文件。Rust 使用 dev 构建，来宾使用 Wasmtime 默认后端编译。[部署对照与原始证据](../intake.md)

| 试验 | 计量范围与观察 |
| --- | --- |
| 执行与内存 | 509 + 285 条执行记录。16,384 字节 Echo 消耗 245,778 fuel，65,536 字节压力样本消耗 983,066；64 选项、4,096 和 65,536 票分别消耗 114,694 和 1,835,014。8 次时钟中断约在 50–51.3 ms 返回。申请第 5 页时，宿主观察到拒绝，来宾随后正常返回也保留违规。 |
| 启动段 | 另有 6 条启动与导出组合记录，覆盖启动耗尽 fuel、超时、增长拒绝及两个阶段共享剩余额度。5 个模块形状探针验证单块非共享 memory32 可加载，并拒绝 table、共享内存、多内存、memory64。冷编译和获得调度槽前的等待另行计时。 |
| 并发 | 2 CPU、512 MiB 的 Linux 容器，两个 profile 各比较 1、2、4 槽，同实例与不同实例两种键分布，各 3 轮。每轮预热 8 波、计量 48 波，每波 4 个带结果校验的请求。36 轮共 6,912 个计量结果。同实例均保持串行，不同实例在两槽时观测到来宾执行区间重叠。 |
| 私有存储 | PostgreSQL 16.15 使用既有迁移。Echo 占 0 B；8 选项、4,096 票的汇总和含逐人选择的状态分别为 93 B 和 176,232 B；64 选项、65,536 票分别为 437 B 和 2,873,792 B。实库核对正好写满、超出 1 B 原值保留、替换、删除、JSON null、重试、存量超额与两个会话竞争。 |

不同实例的四请求波次 P95（三轮中位数，单位 ms），Go 在 1、2、4 槽分别为 32.37、21.31、29.62，Java 为 60.02、51.59、50.05。两槽到四槽仍有吞吐收益，两端 cgroup 内存峰值中位数分别从 34.1 增至 38.3 MiB、从 61.1 增至 65.3 MiB。两槽是单机初始容量的取舍。4 MiB 存储取最大实测样本加 25% 后向上取整到 2 的幂。余量、截止时间与槽数都是待架构负责人批准的工程选择。

## 基础 IM 的并行对照

在同一 Docker VM 同时运行真实 IM profile、经 TLS 的发送及接收客户端，以及独立的 Echo/Poll 容器。活跃组使用 2 CPU、512 MiB 的插件容器上限。每块发送 16 条消息，逐条匹配 ACK 和接收方消息，最后检查 PostgreSQL 的行数、唯一 seq 数和最大 seq。Go、Java 首轮各验证 104 条，Java 逆序复测验证 136 条，合计 344 条，含预热 40 条。各活跃组均核对成功的 worker 调用增长及进程退出状态。

| Profile / 次序 | 对照 ACK P95 | 一槽 ACK P95 | 两槽 ACK P95 | 对照 / 一槽 / 两槽的接收 P95 |
| --- | ---: | ---: | ---: | --- |
| Go，正序 | 10.0 | 11.0 | 12.2 | 500.8 / 501.4 / 500.7 |
| Java，正序 | 343.6 | 305.9 | 349.4 | 875.3 / 815.7 / 800.6 |
| Java，逆序且中间插入对照 | 49.6 | 193.2 | 233.4 | 543.7 / 673.2 / 749.0 |

单位为 ms，每种条件合并其计量块，P95 取向上整秩。Java 正序的首尾空载块 ACK 中位数从 48.1 变为 272.0 ms。逆序复测的三个空载块中位数为 43.7、40.2、38.2 ms，此时两种负载都出现明显的尾延迟。工作进程独立能保留故障边界，共享 CPU 仍影响 IM。当前观测可以支持有限并发的试行值，无法给出生产 SLA。产品验收须经 Registry、授权和真实 Plugin Host，在目标部署预算上重新比较 IM 的时延和正确性。

## 校验与重放

[证据包](evidence.zip) 共 163 个带 SHA-256 的输入及观测文件，另附清单 `manifest.json`。压缩包 SHA-256 为 `050683ea62d9ed8f3d52bf964aab26f2bc35d1b7cb55c8f110332192bc1d5c75`。包内提供源代码、Cargo.lock、WAT 与 Wasm、原始日志、PG 规格及三个 IM 条件的逐条时延。原生编译产物可按说明重建。

1. 解压至空目录，核对包哈希。运行 `python -Xutf8 -B verify_results.py`，复算 36 个 profile 日志与各 IM 条件的延迟，核对存储结果和启动段计数。Python 使用正常断言模式。
2. `worker/README.md`、`worker/start-section/README.md`、`profiles/README.md`、`storage/README.md` 分别记录引擎、启动段、调度及 PG 的命令和样本。重跑请在独立的解压副本中进行。start-section 的离线命令需要预热 Cargo registry 和 target 卷。首次重建 worker 时，在其构建命令中另挂载同名 registry 卷到 /usr/local/cargo/registry，或先在可取依赖的环境运行 cargo fetch --locked 填充该卷。存储实验使用 PR118 基线 `8bd8f86b6b958138ca83cc98bdc94aa441f158bf`。
3. 进行 IM 复测时，先在该产品检出根目录运行 `docker compose -f deploy/compose.yaml -p wasm-01a2312b --profile go --profile java build`，按 profiles 的说明生成两种本地适配镜像。设置 `IM_STUDY_ROOT` 为检出根，`CAL_WORKER_DIR` 为含已编译静态 worker 的绝对目录。从解压目录分别运行 `python -B im_compare.py go --samples 16` 和 `python -B im_compare.py java --samples 16`。另设 `CAL_REVERSE=1` 重跑 Java。驱动生成独立的 Compose 项目，仅回收自己创建的试验资源。

本记录覆盖草案校准。后续正式冻结、产品实现验收及 S4 Gate 各有独立的提交与收据。
