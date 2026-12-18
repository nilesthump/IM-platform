# 三项批准的冻结验收记录

当前任务 `LOOP1-PLUGIN-UI-001`，active，S4 OPEN。分支 `task/LOOP1-PLUGIN-UI-001`，分配工作树 `H:/.codex/worktrees/u/IM-platform`。

## 已接受基线

[PR130 收据](pr130-main-audit.json) 的 SHA-256 为 `e113d9869835402ed3e1d7ce022d798887301d2fb5d3369217c56d87aa416561`。候选 `8421ddd71efe8a36d1da4be0bd9195f6e5243d0f` 通过 /root/host_regular_final 的常规审查与 /root/host_error_final 的错误专项，经受保护集成，实际主线 `5a4ade7b23806b43134b8e212b7425e1194706a4` 验收并同步。主目录原分支、索引及 782 个本地路径保持不变。收据含首次失败和重跑。

## 当前范围

[批准记录](human-approval.md)只覆盖三项前置。/root 在 `fc0a46d3` 记录范围，在 `06985ef0` 落实正文、ADR、资源契约和浏览器证据。/root/history_scope 在 `7444384d` 提交历史契约与兼容向量。/root/win_scope 在 `88c36fb9` 提交 Windows 直接依赖守卫与冻结谱系校验。/root 在 `8b699b45` 补充加载时序与模块交付反例并负责整合。

旧 Sync 和 WSS 结构、ACK、现存迁移与制品签名保持不变。先用现有验证器检查新旧向量，再单独检查加载时序、逐文件资格和失败分类。旧端连续页保留原始消息身份。资格丢失的已知拒绝停止读取，已授权内容损坏和底层故障明确失败。读取权限与界面执行权限分开。没有引入生产依赖、存储、部署或服务。

## 本地证据

本地校验提交 `8b699b4599cedb06f134762235f68d6ef53b76b1`。命令来自独立于产品收据的 Recorder 运行 `R-UI-FREEZE-1218`，序号为该运行中的命令起点，耗时含调度。

| 序号 | 命令 | 退出码 | 毫秒 |
| --- | --- | --- | --- |
| 167 | `python -Xutf8 -B tools/verify_frozen_architecture.py` | 0 | 110 |
| 169 | `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 0 | 1141 |
| 171 | `python -Xutf8 -B -m unittest discover -s tests/architecture` | 0 | 20157 |
| 173 | `node contracts/plugin-api/verify-registry.mjs` | 0 | 125 |
| 175 | `python -Xutf8 -B contracts/http/verify-group.py` | 0 | 328 |
| 177 | `python -Xutf8 -B -m unittest discover -s tests/contract/group` | 0 | 29672 |
| 179 | `python -Xutf8 -B tools/verify_sync_transport.py` | 0 | 141 |
| 181 | `python -Xutf8 -B -m unittest discover -s tests/contract -p test_sync_transport.py` | 0 | 141 |
| 183 | `python -Xutf8 -B contracts/websocket/verify.py` | 0 | 78 |
| 185 | `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 0 | 22828 |

[Edge 两轮可行性实验](probe/README.md)仅验证原始 CSP 下的分区证明、基本加载和撤销。每轮两个隔离窗口共 21 个请求，未向渲染站发送宿主认证。保留不透明沙箱和经典脚本，不启用模块跨域。脚本样本为合成内容。试验中的 16 字节加载 ID、UUID 挑战、样例 Cookie 名与诊断通道只用于观察，产品须遵守冻结契约的 32 字节随机数、确切 Cookie 和通道限制。Registry 旧金样是模块，传输通过也不能当作成功的经典脚本执行。

宿主证据仍缺 Go、Java 真实入口，独立站点部署，三端实际隔离，Android 37 全 APK 与截图审批。复验旧记录中的模拟器图形故障。Web 不补历史，历史消息的资格不会授予脚本执行。不得把本记录当作 S4 通过。

`R-UI-FREEZE-WINGUARD-1218` 事件 78 因截断输出发生 Broken pipe，已记录 instrumentation_warning 并完整重跑，事件 83–84 退出 0。前期只读范围调研启动参数有误后重新登记，`R-UI-FREEZE-1218-integration-scope` 以 prospective_resume 记录。两项运行均结束和验证。浏览器探测早期失败与复验见上方实验记录。

## 恢复

按本阶段最终 SHA 在 `C:/Users/21441/.codex/visualizations/2026/12/18/01a286e8-2ed9-7971-9103-2a5f9a259615/freeze/release/` 核验 regular-<sha>.json、error-<sha>.json 和 integration-<sha>.json。先常规独立审查，再由另一新审查人完成错误专项。两项通过后才可推送。核实候选 push、PR、受保护合入、实际 main 的适用作业与步骤及主目录安全同步。缺失时先完成缺失环节。

继续同一任务。冻结正式接受后，在任务中逐项列出双后端和三端接入路径，再实施历史读取、受限资源交付、实际界面及隔离验证。完整 APK、三端截图审批与 S4 验收尚未完成。
