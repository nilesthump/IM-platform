# 群插件生命周期契约恢复点

2026-12-20，S4 OPEN，`LOOP1-PLUGIN-LIFE-001` active。产品实施起点为 [PR135](https://github.com/nilesthump/IM-platform/pull/135) 的实际主线 `86299ce958db84b3d31f5c95d71b23bde79b2c0a`，分支 `task/LOOP1-PLUGIN-LIFE-001`。

[ADR-0021](../../architecture/decisions/ADR-0021-group-plugin-lifecycle.md) 已独立接受。旧迁移 0001–0006 保持原字节，0007 在有命令历史时拒绝降级。先部署识别受管实例及暂停状态的读取方，再开放命令。不能识别暂停的旧服务不得接管。未知提交与未核实调用需要受信运维复核。

[验收及同步](../evidence/LOOP1-PLUGIN-LIFE-001/product/freeze-integration.md) 已确认候选与合并树相同，并保留主目录原有工作。恢复时从 current.md 和唯一任务卡继续。产品功能及 S4 Gate 尚未验收。
