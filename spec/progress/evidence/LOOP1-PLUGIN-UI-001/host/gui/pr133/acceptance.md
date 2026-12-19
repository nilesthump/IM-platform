# 三端群会话呈现验收

`LOOP1-PLUGIN-UI-001` 的产品由 [PR133](https://github.com/nilesthump/IM-platform/pull/133) 完成。分支 `task/LOOP1-PLUGIN-UI-001`，工作树 `H:/.codex/worktrees/u/IM-platform`。基线为 PR132 的 `7cf5d32b08cf98c8a4bf899d8df3c8c1a8c9dd5c`，产品提交为 `ff7fdd7c8ac82ff8dcf4db6b2a39cfca18ee7fd8`。受保护合入后，实际 main 和主目录均已核实为 `ba2b8d950e0584e48693ae6d6c90094e994d2c66`。对应的[独立集成收据](integration-ff7fdd7c8ac82ff8dcf4db6b2a39cfca18ee7fd8.json) SHA-256 为 `454a46e6d8458b0c6cd36800181b2faa6df5ed8e12930e0be2311a17a19a71cb`。

## 独立审查

两位审查人逐项核对[范围清单](scope-ff7fdd7c8ac82ff8dcf4db6b2a39cfca18ee7fd8.json)的 281 条路径。各报告保存身份、独立性、提交范围、原始摘要、命令、耗时、发现与限制。

| 先后 | 审查人 | 通过报告的 SHA-256 |
| --- | --- | --- |
| [常规审查](regular-ff7fdd7c8ac82ff8dcf4db6b2a39cfca18ee7fd8.json) | /root/chat_regular5 | `42c706a8af177158e04be66f9b11b4318f263605e1f403ef4d24387c0a586f22` |
| [错误处理专项](error-ff7fdd7c8ac82ff8dcf4db6b2a39cfca18ee7fd8.json) | /root/chat_error2 | `9777308419e4e87fffbddac5ccae4ba29570ae4e06d40649facfb80d2fe81823` |

所有旧版失败均保留。R1、R2、R3、R4 依次涉及续期时的本机选择、Android 恢复、Desktop 断线与复核、固定引导的网络能力。E1、E2 涉及取证中日志读取失败、诊断与关闭错误。专项核对 105 处保留处理，独立重放两组共 24 个故障及对照用例。两份报告均以最终产品提交为准。

## 运行与同步

| 运行 | GitHub Actions | 本地核验收据 |
| --- | --- | --- |
| 推送 | [50458208554](https://github.com/nilesthump/IM-platform/actions/runs/50458208554) | [作业与步骤](hosted-push-50458208554-attempt1.json) |
| PR | [50458241915](https://github.com/nilesthump/IM-platform/actions/runs/50458241915) | [作业与步骤](hosted-pr-50458241915-attempt1.json) |
| 实际 main | [50460857879](https://github.com/nilesthump/IM-platform/actions/runs/50460857879) | [作业与步骤](hosted-main-50460857879-attempt1.json) |

三轮均在首次运行通过。各 13 项适用作业成功，deploy 未选中。123 个步骤中 120 个成功，3 个按桌面系统条件跳过。架构测试中对 WebView2 的用例打印了 Python 的 maxsplit 参数弃用警告，已核对紧随警告的源码行、单项 ok 及整套结果。合入前的[保护状态](ready-ff7fdd7c8ac82ff8dcf4db6b2a39cfca18ee7fd8.json)要求严格 gate，合并签名、双亲、Git 树和实际主线作业均独立核实。[同步收据](sync-ba2b8d950e0584e48693ae6d6c90094e994d2c66.json)确认主目录 `H:/IM-platform` 上 `recovery/s1-handoff-20261001` 的原有 782 个本地路径、内容与索引摘要不变。收到保护分支提交后仅快进，没有重置或暂存原有工作。

[实测和复验](../verification.md)按运行分开保存原始记录。最终视觉审批涵盖 [Web 14 帧](../web/3d86bad98a6a62166842e2c30fbe3f4579bdefaa/architect.json)、[Windows 17 帧](../desktop/0f84cc8f7c261e5569f0ebea43196ff02c718acd/architect.json)和 [Android 18 帧](../mobile/3d86bad98a6a62166842e2c30fbe3f4579bdefaa/architect.json)。产品树在最后两项采集修复前后相同。Go 和 Java 在同一环境使用相同 Web 产物。用相同 47 份文件按 Windows 和 POSIX 路径次序分别复算，重现本机与托管摘要。两种次序仅交换 status.js 和 Surface.js，见[排序复核](audit133-sort-ff7fdd7c8ac82ff8dcf4db6b2a39cfca18ee7fd8.json)。

Web 断网时一次释放未确认，已撤下视图和通道，残余读取权有服务端期限。来宾内部未派发给隔离文档的异步拒绝可能不可见。Web 紧凑模式文字偏小，断网时有上次同步文案。Windows 最大字号的末条详情按钮下边线位于滚动区边缘。桌面使用独立测试标识和端口。Android 为 API 37 模拟器，安装前有图形服务与系统应用崩溃记录，实测期间未新增。故障回调注入与真实模块加载失败分开记录。正式样包、生命周期和 S4 Gate 不在本次结论中。

协调运行 `R-UI-CHAT-1219` 因只读命令 700 缺少结束事件以 FAIL 结束，重跑成功，保留告警，1,041 个事件结构验证通过。研究数据有缺口。合入依据为上述两项独立审查、托管作业、视觉批准及独立集成核验。
