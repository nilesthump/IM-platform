# 群呈现的历史与受限读取

2026-12-19，LOOP1-PLUGIN-UI-001，active，S4 OPEN。已同步恢复点为 [PR131 审计](../evidence/LOOP1-PLUGIN-UI-001/delivery/pr131-main-audit.json) 的 `a242a1d6b890f9d45751ee554a3c84ba2d733dd4`。后续在 `task/LOOP1-PLUGIN-UI-001` 的 `H:/.codex/worktrees/u/IM-platform` 继续。

[本地产品核验](../evidence/LOOP1-PLUGIN-UI-001/delivery/verification.md)覆盖 `87492c50427fd942879e7abba21ea6d6389fe89c`，包括混合历史页面、受限 TLS 资源读取、真实 Edge 成功与失败两类加载。未涉及新表或签名格式。恢复时按任务卡核验最终提交、两项独立审查及实际主线验收和安全同步回执，缺失时保留 active。三端实际 Chat 宿主和截图审批尚未完成。

首次常规审查 4193da9e 未通过。修复提交 `bc2151306decb898dffe5735c560dbcdde3e035d` 已完整复测，最终双审和主线验收须另行核实。

第二轮常规审查 2c1382af 未通过。修复提交 `dd378f822eb78d08ab04dedfaa7d991b214e871e` 已完整复测，最终双审和主线验收须另行核实。

第三轮 dded5657 常规 PASS，错误专项 FAIL，未推送。旧 Edge 记录不能证明重放返回 403 或排除晚到异常。/root/edge_fix 在 `586246c01c52dd3ec9353f9ab4b35a287bf5d5db` 修复 E1 至 E3 并复验。最终候选须重新双审。
