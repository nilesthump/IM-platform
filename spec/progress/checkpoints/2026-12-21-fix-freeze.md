# 业务插件消息与投票冻结恢复点

分支 `task/LOOP1-PLUGIN-FIX-001`，已附加工作树 `H:/.codex/worktrees/u/IM-platform`。冻结提交 `62724cba192590756f1b72f896ee5af4947edb93` 同提交常规与错误处理专项均 PASS。PR138 合入后实际主线 `9bf6e7b2302c030b6bb7c77d72ac22abba92525e` 已验收并同步到 H:/IM-platform，保留原分支和 783 个本地路径。

[冻结验收与恢复](../evidence/LOOP1-PLUGIN-FIX-001/product/freeze-integration.md) · [三项批准](../evidence/LOOP1-PLUGIN-FIX-001/freeze/human-approval.md)

ADR-0022、Registry 2.2 和迁移 0008 已接受。先读后写，已有新版记录时禁止有损回退。FIX 仍为 active，S4 OPEN。由单一实现人依据已接受的 Registry 2.2、实例授权格式 3、受限邮箱 v1.1、迁移 0008 和 Poll 契约接入 Go，使用真实签名样包走生命周期、消息、投票和会话呈现。复测撤权、提交失败、重试和隔离。产品未经两项全新独立审查与托管验收，禁止推送。
