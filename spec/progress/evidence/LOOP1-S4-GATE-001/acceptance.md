# S4 阶段验收与同步

[PR141](https://github.com/nilesthump/IM-platform/pull/141) 候选 `15491b1b6632f1e6cd2acce9fdf8feafaca58387` 由 /root/regular1549 与 /root/error1549 依次独立审查通过。实际主线 `f2b71811f3cfd7f67cc844bd4abdcd57cf2c3155` 已验收并安全同步至 H:/IM-platform。/root/gate141 在同步后独立判定 S4 PASS。

[六项前置、三端实测及已知限制](evaluation.md) · [阶段恢复点](../../checkpoints/2026-12-22-s4-gate.md)

## 独立审查与本地核验

分支 `task/LOOP1-S4-GATE-001`，工作树 `H:/.codex/worktrees/u/IM-platform`，审查基线 `cf157ad91443a87775efda743c150562ef638c46`。常规和专项分别从同一干净候选复核任务卡、current.md 和阶段材料，不含产品代码、捕获或回退改动。两次 Acceptance 用时 23.23、25.42 秒，架构检查 1.46、1.65 秒，均退出 0。各自核实 104 项架构测试中 103 通过，Windows 跳过 1 项。首轮本地 Development 缺少可发现的恢复入口，补全任务卡后复跑通过，候选与合入后均通过冻结、架构与干净恢复检查。

## 托管运行

| 事件 | 实际尝试 | 作业与步骤 |
| --- | --- | --- |
| 新分支推送 | [50950274077 第 1 轮](https://github.com/nilesthump/IM-platform/actions/runs/50950274077/attempts/1) | 12 成功，Java 和 gate 失败 |
| 同一提交全量重跑 | [50950274077 第 2 轮](https://github.com/nilesthump/IM-platform/actions/runs/50950274077/attempts/2) | 14 成功，137 步成功，3 步因桌面平台条件不适用 |
| PR141 | [50950323935 第 1 轮](https://github.com/nilesthump/IM-platform/actions/runs/50950323935/attempts/1) | 5 成功，37 步成功，8 个作业按分类未选 |
| 合入后的 main | [50957052323 第 1 轮](https://github.com/nilesthump/IM-platform/actions/runs/50957052323/attempts/1) | 5 成功，37 步成功，8 个作业按分类未选 |

按每次事件的实际基线、提交、路径、工作流、作业和步骤核验。首次推送从空树比较。PR 与主线从 PR140 比较，仅变更三份文档，选中 classify、architecture、source_go、source_java、gate。未拼接尝试。

[首轮 Java 作业](https://github.com/nilesthump/IM-platform/actions/runs/50950274077/job/157288178118) 在 `tests/e2e/wasm_tls.py` 的 storage-above-cap 读到已存储的 `timeout`，预期 `limit`。4 MiB 已满，再增加一个字节时，执行结果断言先失败。该轮没有完成对审计、回执和原值的核对。工作进程有 50 ms 调用限时，Java 将 T 映射为 timeout，现有日志无法定位中断点或判断该次调用是否到达 Core 配额检查。没有证据将其归为此前的 Echo 回包故障。保留失败，不调整阈值或断言。

[第二轮 Java 作业](https://github.com/nilesthump/IM-platform/actions/runs/50950274077/job/157299722838) 在同一 SHA 完整执行，两套后端均通过 4 MiB 边界及旧数据、四个样包、相同 Web 客户端和 16 版恢复。首轮原因仍未明确。历史失败及未覆盖范围见阶段核验。

## 受保护集成

主线严格要求 GitHub Actions 应用 15368 的 gate。以完整已审提交为合入条件。GitHub 核实合并签名有效，父提交依次为 PR140 主线和本候选，树均按候选与合入结果比对为 `91792db01414a276813169a1dde1ac8aa7dd6003`。实际主线 CI 通过后，两目录只快进，主目录 recovery/s1-handoff-20261001 分支、已有暂存与未暂存差异、其余索引和 783 条路径的内容指纹均保持不变。

独立判定见下表 integration 收据。本轮外部目录 `C:/Users/21441/.codex/visualizations/2026/12/22/01a29b56-e935-7d10-9fdf-f25366f58de0/`。表内 head 为候选完整 SHA，main 为实际主线完整 SHA。

| 文件 | SHA-256 |
| --- | --- |
| `regular-<head>.json` | `a8a987cc9e822b4fa2952c7cd341fb812607e4bca1308f376261b2c851d4c9c8` |
| `error-<head>.json` | `bff7caa3a3698a55d8dba77c0f2e19595db5fbf9a1cc6f0015f9d760c80c6365` |
| failed-push-50950274077-attempt1.json | `b7755cc9e5e6b8f422d17519253bfc52f47876c1bf92939a3b8ccefa67fbbd63` |
| hosted-push-50950274077-attempt2.json | `a2bf583cb264dbbb63a50f72bf6baf624aa05b00fd39c68289f5c7eee5efea93` |
| hosted-pr-50950323935-attempt1.json | `2ceb81ac496ba23c5e0a070af00b62d31ed141f8641a6ae747aa0f72c8b76b63` |
| hosted-main-50957052323-attempt1.json | `a2aedeab9c186010dd2016af5e185472a5f7c5144f8c1936c975636da803a76a` |
| `before-<head>.json` | `be845a0f21012c08e6dc84d7a41e60ba936e82afcbc294c6bc097d8bd5feda63` |
| `sync-<main>.json` | `82b2b15e64dfe714564231295dbb36dbffcc84ea00bce645e72b559936ba7012` |
| `integration-<head>.json` | `aaa291958e6499802c15cb415a93ce1478ed004093772b7066b3d52a7c3f772e` |

研究记录分离保存。启动读取与部分命令早于登记，包含包装器和帮助参数错误，详情见各次记录。Git 直连重置后按系统现有代理核实远端。候选范围外没有改动产品或治理规则。
