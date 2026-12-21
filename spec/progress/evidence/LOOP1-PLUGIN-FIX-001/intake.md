# FIX 领取与基线

2026-12-21。分支 `task/LOOP1-PLUGIN-FIX-001`，Codex 附加工作树 `H:/.codex/worktrees/u/IM-platform`。最近良好提交为 PR137 实际主线 `1c1ee47f083f7e40ff5dca978a9f15800be193cf`。 五个队列中当前 LIFE 唯一且状态 done，无同名 FIX 或其他未完当前任务。按 §20 领取 FIX。重新附加已结项的干净工作树并核实 Git 根完全相同，原任务分支保留。主目录为 recovery/s1-handoff-20261001，未纳入两个已有任务卡修改或任何未跟踪工作。

## 前置任务

[PR137](https://github.com/nilesthump/IM-platform/pull/137) 第一父提交为 `515f6088a091295b5eac396633c99aee8eacb508`，第二父提交为 `855049f0f0c3e1aba5b35bc91bfe1161c934b009`。候选和合入树均为 `fdcea2e051ff86a1932c48a847b9d71e4ac12d85`。按上一卡指定目录读取同一候选三份独立收据，均为 PASS，双审均确认全新独立身份和干净检出。

| 收据 | 审查人 | SHA-256 |
| --- | --- | --- |
| regular | /root/regular_855049f0 | d73d51e18fc2e4c29596d2fc4095b6ab9e0c4149bf4dd46fd8f39d99f4cf7839 |
| error | /root/error_855049f0 | 6afc58a46618feb8e0e94b0b04987bee767ac8749b15bfd5bff4a737dc08d0d1 |
| integration | /root/integrate_855049f0 | 2b145f26bb2a35d8ecf889eac127dfcbd6bb9914783a3d4580b8f390e4a95326 |

[推送](https://github.com/nilesthump/IM-platform/actions/runs/50698218186)和 [PR](https://github.com/nilesthump/IM-platform/actions/runs/50698257230) 指向同一候选，[实际主线](https://github.com/nilesthump/IM-platform/actions/runs/50698692429) 指向合入提交。已逐一核对归档作业和 Gate 收据摘要。三次运行的 classify、architecture、source_go、source_java、gate 分别成功 8、12、7、5、5 步，作业检出号相符，另外八项按分类不启用。受保护合入及同步收据确认原分支、索引及当时 782 个本地路径保持。当前主目录、已附加工作树、本地 origin/main、git ls-remote origin refs/heads/main 起点一致。

## 起点核验

主目录的 Acceptance 因既有改动退出 1。按任务卡的最低基线，在已附加的干净检出重跑冻结校验、恢复 Acceptance、全范围架构检查和架构测试，均退出 0。恢复核实 49 张任务卡，架构零违规，104 项中 103 项通过、1 项平台跳过，保留已有 Python 弃用提示。

旧 ABI 只能发 TEXT。历史读取不签发调用权。原 Web 加载限 CUSTOM_UI，三端不能直接对业务包套用现有预检。冻结 §9.4 与 ADR-0020 要求先接受兼容契约。[S4 设计输入](../LOOP1-S4-ARCH-001/startup.md) 摘要核对相同，页 41、65、72 提示回声防递归、重复投票与两类纯 UI 的验证场景，未据此扩大权限或启动负载验收。

研究记录使用会话目录 `2026/12/21/01a29629-dc0a-78e0-a43a-40d967360b84/research`，协调运行 `R-FIX-01a29629`。启动读取标记为不完整事前记录。一次 PowerShell 参数绑定失败后改用 RecorderArguments 数组重跑。两个只读调查各自按相同原文重新登记，保留首次关联已占用提示的失败。研究和产品验收分开。
