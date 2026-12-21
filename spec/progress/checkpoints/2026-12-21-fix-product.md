# Echo、Poll、声明式和自定义 UI 样包恢复点

分支 `task/LOOP1-PLUGIN-FIX-001`，工作树 `H:/.codex/worktrees/u/IM-platform`。[PR139](https://github.com/nilesthump/IM-platform/pull/139) 产品提交 `6f5200b8fc8025a6ce845517259092574a667dab` 通过独立常规和错误处理专项审查。受保护合入的实际主线 `74c7632f3f1c84298a92f4887d876c9591b9fbba` 已验收并安全同步至 H:/IM-platform，原分支、暂存状态和 783 个本地路径保持不变。

[产品验收](../evidence/LOOP1-PLUGIN-FIX-001/product/acceptance.md) · [实测及复核](../evidence/LOOP1-PLUGIN-FIX-001/product/verification.md) · [三端实拍](../evidence/LOOP1-PLUGIN-FIX-001/product/gui-verification.md)

沿用 PR138 冻结的 ADR-0022 和迁移 0008。旧端仍读取同一条文本，客户端发送和 ACK 不变。遇到投票结果未确认时按原身份重新核实。已有新格式数据时禁止有损回退。

Poll 演示使用固定午餐选项和真实计票。超时和空 502 仅经受控测试，未另实拍。Java 在早前原生实测中偶发 Echo 动作已提交但执行结果未确认，保留在途领取防止重发。回包异常与早前 TLS 握手错误的根因仍未确定。同版复跑通过。ADR-0004 的好友授权拒绝场景仍延后，Windows 本地跳过的 1 项架构和 4 项符号链接测试未计通过。

LOOP1-PLUGIN-FIX-001 已完成，S4 OPEN。先核实 [PR139](https://github.com/nilesthump/IM-platform/pull/139) 之后的管理收尾提交。按 40 位收尾候选 SHA 核对外部目录 `C:/Users/21441/.codex/visualizations/2026/12/21/01a29629-dc0a-78e0-a43a-40d967360b84/closure/` 的 `regular-<sha>.json`、`error-<sha>.json` 和 `integration-<sha>.json`。若不齐，从同提交常规独立审查、不同审查人的错误专项、推送与 PR 验收、受保护合入、实际主线验收、安全同步及独立集成核验中第一项未完成处继续。仅在收尾同步核实后按 §20 另行判定 S4 Gate。未通过前不进入 S5。
