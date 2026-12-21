# LOOP1-PLUGIN-FIX-001 产品核验

分支 `task/LOOP1-PLUGIN-FIX-001`，已附加 Git 根 `H:/.codex/worktrees/u/IM-platform`。产品基线为 [PR138](https://github.com/nilesthump/IM-platform/pull/138) 已独立接受并同步的 `9bf6e7b2302c030b6bb7c77d72ac22abba92525e`。[三项授权](../freeze/human-approval.md) 及[冻结验收](freeze-integration.md)约束本轮实现。S4 Gate 仍开放。

## 实现及限界

- [Go 参考实现](go.md) 和 [Java 等价实现](java.md) 由 Core 核对原消息、成员、同版本、用途和实例授权。客户端发送保持 TEXT。业务消息按旧客户端可读的同一条文本投影进入 WSS 与 Sync。点击详情时另核原引用和实时授权。失权或原实例换版时关闭消息呈现，保留原文。
- [签名样包](fixtures.md) 使用受控输入。Echo 回复一次，输出不再触发业务事件。Poll 演示固定的 `/poll 午餐` 及“米饭”和“面条”两个选项，票数来自真实用户确认和受限事件的成功收据。只公开汇总和本人的状态。每个用户每条消息最多一票。
- [客户端](clients.md) 将宿主控件与隔离来宾分开。来宾只获同版获准 UI，不接触业务 Wasm、认证材料或原生接口。投票超时要核实原请求，不能用新身份重投。Desktop 同会话续期时保留待核实身份，端点、用户、会话或 epoch 改变则失效，见 `tests/clients/group/host.cjs`。
- 使用已有受限 worker、版本化授权、审计和幂等收据。不增加通用消息接口、来宾桥接或额外服务。新登记、投票与过往历史的权限互不替代。

## 三端核对

[运行环境、逐步复现及失败迭代](gui-verification.md) · [未受影响页面的旧图和理由](../gui/gui-prior.md)

| 客户端 | 正式采集提交 | Go / Java 原图 | 独立视觉审批 |
| --- | --- | --- | --- |
| Web，Edge | `e96265406030888003de08a3f263d436c2278ed2` | 17 / 17 | [/root/architect_edge](../gui/architect-web-dbd54ccd.md) |
| Windows，Tauri | `37491d112e48659b942cd435b4dbeeca0dbd418a` | 17 / 17 | [/root/architect_tauri](../gui/architect-desktop-dbd54ccd.md) |
| Android，API 37 | `433c406c429760e20717a29a24cb67fcce05d350` | 19 / 19 | [/root/architect_mobile](../gui/architect-mobile-4af9abf4.md) |

三份独立决定绑定各自原始清单、图片、构建和审批范围。Edge 和 Windows 在 `dbd54ccd7cb25d4b9888ddfef9fcb4af288f16b6` 审查，之后客户端差异限 Android 测试。Android 对应 `4af9abf4cabc3554b1269d4a5f6a95dad5f636f7`。逐端用 Git 比对正式采集提交至最后提交的客户端产品、共享层、后端、签名样包、契约、部署和共用测试，内容一致。原图 176 张中正式集 106 张，其余为保留的早期迭代。旧图不重新标记为本轮实测。

核对六份 `verified.json` 的后端名、源提交、11 步顺序和截图数。SHA-256 输入为 Python `json.dumps([data['packages'], data['steps']], sort_keys=True, separators=(',', ':')).encode()`，六份均为 `74161efd515b1707fb63be831a5e11b88cff2ef32032acfa697f99e4ab82e4d5`。两种纯 UI 均无后台加载、执行、订阅或调度。每轮 Echo 执行 3 次，输出 1 条消息。Poll 执行 3 次，生成 1 条业务消息并确认 1 票。选择面条后、点击确认前尝试数为 0，确认后汇总为 [0, 1]。协议回归另用两名成员验证计票。

Web 和 Windows 在最大字号下需滚动查看历史，Windows 的 Java 第 04 帧为复验瞬态。Android 大字号时下方插件引用需滚动。投票等待、提交和异常重试等短暂状态未单独截图。程序回归验证原请求核实和失败处理，不据此声称已做视觉审查。Windows 的 Java 首轮在 20 秒内未观察到预期的五次成功执行，未留逐实例原因，同一程序和断言重跑通过，原因仍未确认。曾因原生构建临时输出使并行恢复检查失败，移走本轮自有生成物后干净复测通过。Android 修正测试收据中的设备与后端字段冲突后同 APK 复跑，保留首次收据。模拟器空间不足通过专用临时数据目录恢复。

## 最终代码本地复核

在 `4af9abf4cabc3554b1269d4a5f6a95dad5f636f7` 的干净检出运行，命令时长取自本轮执行记录。先前真实 PostgreSQL 16 的 23 项、Go 测试与 vet、Maven 12 项、三端预检和 APK 验证见上方各专项记录。

| 命令 | 用时 | 退出码及结果 |
| --- | --- | --- |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 2.14 秒 | 0，零违规 |
| `python -Xutf8 -B -m unittest discover -s tests/architecture` | 24.75 秒 | 0，103 通过，Windows 未运行 1 项 |
| `python -Xutf8 -B -m unittest discover -s tests/ci` | 5.64 秒 | 0，43 项含 4 个符号链接跳过 |
| `python -Xutf8 -B -m unittest discover -s tests/contract/group` | 76.81 秒 | 0，55 项通过 |
| `python -Xutf8 -B tests/e2e/test_parity_failures.py` | 0.41 秒 | 0，4 项通过 |
| `node contracts/plugin-api/verify-registry.mjs` | 0.16 秒 | 0，Registry 2.0–2.2 |
| `pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` | 7.15 秒 | 0，双后端及变异回归通过 |
| `python -Xutf8 -B tools/verify_frozen_architecture.py` | 0.13 秒 | 0，现行冻结哈希与历史溯源通过 |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 34.73 秒 | 0，唯一 active，干净检出 |

Web 原始 `verified.json` 中有三份 Windows CRLF 文件，默认 `git diff --check` 报行尾警告，原件按实测摘要保留。`git -c core.whitespace=cr-at-eol diff --check 9bf6e7b2302c030b6bb7c77d72ac22abba92525e HEAD` 退出 0。早先一次架构输出被管道截断，研究命令 `C-32f80c6e-f8d0-417b-9857-16349eaa7db2` 仅有开始事件，未补写结果。完整重跑结果见表。跳过项、ADR-0004 既有延期以及研究记录均不充作产品验收。

### 完整双后端回归

WABT 沿用外部测试工具目录，命令 `python -Xutf8 -B tests/e2e/parity.py`。第一次 25.08 秒退出 1，`go_tls_messaging.py` 的 `check_health` 在 TLS 握手时收到 EOF，确认已清理自有项目，未判定根因。同一提交原样重跑 893.18 秒退出 0。两套后端使用相同 Web SHA-256 `5c1ba4d54e1456e981e073dde05d807dbfd01e52d4107dfb25ab2251215a706e`，验证可信证书和拒绝反例、实际 Registry、授权撤回、原身份和事务回滚、WSS / Sync、真实来宾、旧版回退、16 个版本跨实现恢复及项目释放。两端均保留好友添加拒绝用例 ADR-0004 延期。

- Go 群 `db612596-3465-4318-9d2f-14fcfe9df9d6` 与 Java 群 `33b9f251-fe2d-4154-a0af-44380ab90a77` 的群修订均为 3，Poll 实例修订均为 6。两类纯 UI 的后台制品、订阅、领取、执行、Action 和存储均为 0。Echo 各执行 3 次，仅 1 次输出。Poll 各执行 4 次，有 3 个 Action、2 份私有记录和 0 个在途领取。
- 两轮隔离测试分别可查研究命令 `C-96c566f9-4062-4cc8-b031-d99d2c86a081` 和 `C-e15f93d3-a068-4eef-b33f-fe8fc3ff36c9`。复测标准输出 SHA-256 为 `48eace01e01a35439a3ac13deba8e9b65aed4b8097e549594c2da89d5a23a9ff`。

## 独立验收恢复

外部收据目录为 `C:/Users/21441/.codex/visualizations/2026/12/21/01a29629-dc0a-78e0-a43a-40d967360b84/product/`，按完整候选 SHA 读取 `scope-<sha>.json`、`regular-<sha>.json`、`error-<sha>.json`、`integration-<sha>.json`。先由全新常规审查人检查候选，再由不同的全新专项人检查同一提交。任何修复后重做两审。通过后核对推送、PR 与受保护合入后的实际主线，验证同步与主目录原有工作未受影响后再收尾。研究记录单列，不替代上述过程。
