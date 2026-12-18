# 三端加载前的恢复点

恢复基线为 [PR130 已接受的主线](../evidence/LOOP1-PLUGIN-UI-001/host-freeze/pr130-main-audit.json) `5a4ade7b23806b43134b8e212b7425e1194706a4`。当前分支 `task/LOOP1-PLUGIN-UI-001` 的冻结实现 `8b699b4599cedb06f134762235f68d6ef53b76b1` 已完成[本地验证](../evidence/LOOP1-PLUGIN-UI-001/host-freeze/verification.md)。审批和集成状态按 [current.md](../current.md) 的最终提交收据恢复。未经独立接受不得在产品启用。任务 active，S4 OPEN。

旧端保留连续 TEXT。浏览器不放开同源沙箱、CORS 和宿主凭据。Windows 直接绑定仅允许已批准清单和平台。发生问题时停止新加载，保留默认界面、旧签名与历史引用。

候选 `2c5685c8` 未推送。首次常规审查通过，错误处理专项复现了架构守卫错误分类与浏览器探针误判。/root/delivery_fix 在 `9538394c02926b696883819398083dcc09258583` 修复。修复后架构 103 项通过、1 项平台跳过，契约 42 项与 Sync 单测 4 项通过。最终提交须重新双审。
