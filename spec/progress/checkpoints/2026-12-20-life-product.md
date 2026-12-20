# 群插件生命周期产品恢复点

LOOP1-PLUGIN-LIFE-001 产品已接受，S4 OPEN。分支 `task/LOOP1-PLUGIN-LIFE-001`，工作树 `H:/.codex/worktrees/u/IM-platform`。[PR136](https://github.com/nilesthump/IM-platform/pull/136) 产品提交 `4f347019b0d5f3046ef45afdc732eedf3031287e` 通过常规独立审查和错误处理专项，受保护合并后实际主线 `515f6088a091295b5eac396633c99aee8eacb508` 已验收并安全同步到 H:/IM-platform，保留原分支、索引和 782 个原有本地路径。

[冻结](../evidence/LOOP1-PLUGIN-LIFE-001/product/freeze-integration.md) · [实测](../evidence/LOOP1-PLUGIN-LIFE-001/product/verification.md) · [产品验收](../evidence/LOOP1-PLUGIN-LIFE-001/product/acceptance.md)

已接受的原样迁移仅允许空数据或现行格式且业务模块摘要相同的版本。卸载保留数据。旧调用或提交不明须核对原操作和副作用，保持暂停至受信运维确认。原 ADR-0004 延后项和 Windows 不适用的测试均未计入通过。 不得让不支持迁移 0007 的旧服务接管受管实例，详见 [运维恢复](../../../tests/e2e/README.md)。

先核对 [PR136](https://github.com/nilesthump/IM-platform/pull/136) 后的管理收尾提交。外部目录 `C:/Users/21441/.codex/visualizations/2026/12/19/01a28dcd-157d-7123-be97-5095fd26053a/` 按 40 位候选提交号读取 `regular-<sha>.json`、`error-<sha>.json` 和 `integration-<sha>.json`。若收据不全，从同提交常规独立审查、不同审查人的错误专项、推送及 PR 验收、受保护合入、实际主线验收和主目录安全同步中第一项未完成的步骤继续。仅在收尾同步核实后，按冻结 §20 另立并领取 `LOOP1-PLUGIN-FIX-001`。正式样包与 S4 Gate 仍需另行验收。
