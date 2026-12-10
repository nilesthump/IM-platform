# UI 宿主领取记录

2026-12-11。规范 §20 的下一项为 LOOP1-PLUGIN-UI-001。Registry、客户端 GUI 和 S2 Gate 已验收，WASM 收尾亦已安全同步。五队列内的上一 Current Task 唯一位于 done；领取后，UI 任务唯一位于 active。

## 恢复依据

PR123 以 `afb9c42643a24878d61cc5134199cf214d3df830` 收尾 PR122 的 WASM 产品。/root/closure_regular 和 /root/closure_error 的独立双审先后通过。push 48594677139、PR 48594752578、actual-main 48595791763 分别有五项选中成功、八项按分类未执行。独立审计 /root/integration_audit6 核验受保护合入、主线和主目录同步。实际 main 为 `1b90b9e058d802053f30bf642d9687873d3a5532`；同步时保全原分支、索引及 782 个本地路径。复制的[验收收据](pr123-main-audit.json) SHA-256 为 `0aed71c4c6d49946edcba3caddcad6489de0019d9ec1d350711d02ca2e186fac`。S4 Gate OPEN。

## 设计与人工决定

《PlugWorldIM 软件设计说明书》第 38 页表 4.4 保留 v1 插槽原义，要求群会话呈现使用独立插槽和对应权限。原始文件与校验值见 [S4 启动记录](../LOOP1-S4-ARCH-001/startup.md)。ADR-0015 与 §8.2 已明确宿主拥有顶层导航、同区域单个插件、显式默认优先、端侧复验及跨空间、跨账号隔离。

本次提问原文：

> 是否批准为群会话呈现单独制定新版插槽与授权契约？现行 Registry 2.0 的七个插槽没有这一项。建议保留旧版语义，先验证 Web 独立来源 iframe、桌面无宿主 IPC 的隔离文档及 Android 隔离 WebView，再提交契约和安全边界供独立审查。本阶段 Web 插件选择仅在内存中保存。

用户答复：

> 批准新版契约准备与三端原型，保留旧版和现有 Web 存储限制

这次授权覆盖准备与原型。正式版本号、字段、权限授予形式、受限来源绑定和实际宿主边界应结合三端实测提出，冻结决定及其独立验收后方可进入产品。研究记录与产品验收分开。

## 契约盘点

| 既有依据 | 对本次工作的约束 |
| --- | --- |
| Plugin API v1 的 UIHost、Manifest、policy | 现有 page、modal、panel、menu、form、toolbar、message_renderer 保留各自权限，不能借旧 panel 或 message_renderer 授予新的会话级呈现。 |
| Registry 2.0 的三种包、签名清单和取用规则 | slots 与 permissions 的枚举均封闭，每个槽与权限逐项对应。保持 Ed25519、不可变包身份、实际取用资格等旧约束。两个纯 UI 类均无后端。 |
| Declarative 的 ui/view.json | 2.0 已定义 TextView 和有界 StackView，限定方向、间距和子项，宿主转义文本。新契约准备只处理缺失的授权与会话区域。 |
| 0003 的 registry_artifact_shape | 现有版本与状态、验证器版本、登记格式等相互约束。若建议的新版要落库，应展示增量迁移及旧数据兼容；不修改 0003。 |
| §6.1、§8.2 与 ADR-0011 | Web 现有偏好持久化仅按既有许可执行。本次插件选择只驻内存。账号/会话/区域由宿主确定，各端隔离、来源与最小桥接需有真实运行结果。 |

## 基线与所有权

在已附加的 `H:/.codex/worktrees/u/IM-platform` 检查 Git 根，分支为 `task/LOOP1-PLUGIN-UI-001`，起始 HEAD 与上述 PR123 主线相同。Python 3 置于本次命令 PATH 前端，禁止字节码写入，Go 缓存使用临时目录。

- `python -Xutf8 -B tools/verify_frozen_architecture.py` 退出 0，规范 v1.1 正文、历史 PDF 和已批准决定来源通过。
- `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` 退出 0。干净基线有 5 个队列、47 个 Task Spec、0 条本地变动。本次领取的验证与研究均不替代独立验收。
- 领取人 /root/ui_intake_writer 的研究运行 `R-UI-1211-WRITER` 使用 prospective_resume；启动读取早于 Recorder，不计为完整事前记录。当前仅创建任务卡和本任务证据，更新进度。产品源码、数据库和既有任务均未变更。

领取后运行 `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Development` 退出 0，五个队列共 48 张任务卡，当前 UI 唯一为 active。运行 `node contracts/plugin-api/verify-registry.mjs` 退出 0，覆盖五个签名包、28 个包拒绝、25 个授权读取、20 个登记转换、两个 HTTPS 操作。这些结果均只作为本地证据。
