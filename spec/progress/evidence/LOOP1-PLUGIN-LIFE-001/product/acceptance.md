# 群插件生命周期产品验收及同步

分支 `task/LOOP1-PLUGIN-LIFE-001`，工作树 `H:/.codex/worktrees/u/IM-platform`。[PR136](https://github.com/nilesthump/IM-platform/pull/136) 产品提交 `4f347019b0d5f3046ef45afdc732eedf3031287e` 通过常规独立审查和错误处理专项，受保护合并后实际主线 `515f6088a091295b5eac396633c99aee8eacb508` 已验收并安全同步到 H:/IM-platform，保留原分支、索引和 782 个原有本地路径。

基线 `86299ce958db84b3d31f5c95d71b23bde79b2c0a`。推送从 `8618a621fb63e70802454ea6a3c956378ec42604` 起算，PR 与主线从合入前实际主线起算。候选与合并树均为 `8c2067c22272ce4843aa642b477e6e29dd170121`，签名、父提交顺序及保护规则已核对。

产品范围与旧版兼容性见 [本地验证和两轮修复](verification.md)。前两次未通过审查的候选均未作为分支头推送或触发 CI，原提交与修复保留在最终候选历史中。最终两份独立报告按 Git 原始对象核对 38 个路径。常规审查人为 /root/regular_4f347019，错误处理专项审查人为 /root/error_4f347019。Go 实库覆盖健康检查后丢失旧包的时序，Java 核对代码和定向探针，两端真实 HTTPS 校验预检与恢复的不同失败原因。

| 验收 | 作业与结果 |
| --- | --- |
| [任务分支](https://github.com/nilesthump/IM-platform/actions/runs/50685471643/attempts/2) | 第 2 次完整运行，14 项通过 |
| [PR136](https://github.com/nilesthump/IM-platform/actions/runs/50685517250/attempts/4) | 第 4 次完整运行，14 项通过 |
| [实际主线](https://github.com/nilesthump/IM-platform/actions/runs/50692740768/attempts/1) | 第 1 次完整运行，14 项通过 |

已逐项核验同一次完整运行的提交、触发类型、路径分类、作业和步骤。`gate` 为受保护合入所需检查。推送首轮的 Java 旧版 Wasm 撤权重试在 25 秒内没有读到结果。独立核查确认基线也有撤权提交后桥接回复迟到、无法重新派发的窗口，候选增加鉴权读取可能影响耗时。缺少该事件的 Core、Host 和 Action 明细，不能断定根因。PR 首轮 Java 镜像打包退出 1，冒烟脚本静默构建，无法进一步定位。PR 第二轮首次 TLS 健康检查返回内部告警，第三轮 Go 冒烟握手收到 EOF。失败与对应 gate 均保留，推送第 2 次、PR 第 4 次及主线第 1 次各有 137 步成功，桌面系统条件不适用的 3 步跳过。重跑未改提交、流程或断言，未拼接不同尝试的成功作业。

独立集成复核由 /root/integrate_4f347019 完成。工作树和主目录均只快进，未覆盖或代管原本地修改。Git 远端查询曾出现证书库错误和连接重置，后续使用 Windows 证书库并显式启用证书校验。外部收据位于 `C:/Users/21441/.codex/visualizations/2026/12/19/01a28dcd-157d-7123-be97-5095fd26053a/`，研究记录独立存放，不替代托管接受。

| 文件 | SHA-256 |
| --- | --- |
| `regular-4f347019b0d5f3046ef45afdc732eedf3031287e.json` | `ad9ca7ddcc9234c57ac840e6a34247e660a8e0b1ac36d199c65a885ad99fa327` |
| `error-4f347019b0d5f3046ef45afdc732eedf3031287e.json` | `d05be547395575f9952caad79ee5bb34ec437faea3fd119b963cbf13200faa36` |
| `failure-50685471643-1.json` | `1082cd80cbad7564621cb98ea9bb1c849429f14cb61463fc1b2dac2960ef73d6` |
| `hosted-push-50685471643-attempt2.json` | `b0054c43ea9b8f0aff5b260abaf6080dbd13b0e02a64ea2ccd4e30d0a0cd499b` |
| `failure-50685517250-1.json` | `0fb465f1ed29af139580b2f08071d8d3a4e467eb957ae95d1c7c1d57352bd02e` |
| `failure-50685517250-2.json` | `8bf64f5871aa0989ffbd10d6f45254c43f4ac5eaa83729026183a3d4916c295d` |
| `failure-50685517250-3.json` | `28137ab7cc8fefa7f72bc9fafe6708422f3fda345198a282bfb01582167a7b9b` |
| `hosted-pr-50685517250-attempt4.json` | `a822d27f77f96cbf92c364fc87ffc51c1db26d6befab066d076e774912c81c03` |
| `hosted-main-50692740768-attempt1.json` | `9ef5176371930c97acd78bc8a5cb184dc3547f3f0df58ccd24573d5c8e905531` |
| `legacy-4f347019.json` | `b381d92304028a6bac052913e5afc2334038e81cae96e77285bb51624339a90f` |
| `integration-4f347019b0d5f3046ef45afdc732eedf3031287e.json` | `6269692513b25737884da67b5878845523bbf3659d29db5905f6bd93caf0c84e` |
| `sync-515f6088a091295b5eac396633c99aee8eacb508.json` | `933add9610bcd5b384f382044a980ef31dde54cb785aa26f843779e6de5ad2c5` |

已接受的原样迁移仅允许空数据或现行格式且业务模块摘要相同的版本。卸载保留数据。旧调用或提交不明须核对原操作和副作用，保持暂停至受信运维确认。原 ADR-0004 延后项和 Windows 不适用的测试均未计入通过。 S4 OPEN。管理收尾另按最终提交执行全新双审、真实托管验收与安全同步。
