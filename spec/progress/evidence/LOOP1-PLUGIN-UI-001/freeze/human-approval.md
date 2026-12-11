# 群会话呈现冻结授权

2026-12-12，Human 对 PR124 三端实验和契约提案作出决定。

> 是否批准将 PR124 的方案提交正式冻结？建议采用 Registry 2.1、最低宿主 API 1.1、独立插槽 conversation_surface 和权限 ui.conversation_surface；Web 使用独立来源 iframe 且选择仅驻内存，Windows 采用无 Tauri 注入的独立 WebView2 控件，Android 使用受限 WebView。保持旧版读写、签名和七个插槽，存储只做增量迁移。正式方案仍须双审和 CI 后才能用于产品。

答复原文：

> 批准按此方案进入架构与契约冻结

[三端校准结果](../prototype/report.md)及[讨论的契约提案](../prototype/contract-proposal.md)与 PR124 候选一起经独立验收。其余产品能力继续按任务依赖实施。
