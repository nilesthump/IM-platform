# 四个签名样包的产品验收与同步

分支 `task/LOOP1-PLUGIN-FIX-001`，工作树 `H:/.codex/worktrees/u/IM-platform`。[PR139](https://github.com/nilesthump/IM-platform/pull/139) 产品提交 `6f5200b8fc8025a6ce845517259092574a667dab` 通过独立常规和错误处理专项审查。受保护合入的实际主线 `74c7632f3f1c84298a92f4887d876c9591b9fbba` 已验收并安全同步至 H:/IM-platform，原分支、暂存状态和 783 个本地路径保持不变。

[批准范围](../freeze/human-approval.md) · [冻结与同步](freeze-integration.md) · [产品验证、修复及原始失败](verification.md) · [界面环境、步骤和截图](gui-verification.md) · [最后一次显示影响复核](../gui/architect-e2-impact.md)

## 独立审查

产品基线 `9bf6e7b2302c030b6bb7c77d72ac22abba92525e`。/root/regular_6f5200b8 与 /root/error_6f5200b8 依次独立审查同一干净提交，均为 PASS。按 Git 原始字节逐一核对两份审查清单，含删除共 481 个路径，与授权范围清单一致。旧提交的审查问题和修复记录见产品验证。新候选在两项审查完成前未推送。

两位审查人分别复跑下列命令，均退出 0。原始命令、时长、独立性、保留的错误处理及职责按下方收据核对。专项覆盖 77 项错误处理检查。主机平台跳过、数据库实际运行和三端实拍依据另见产品验证。

| 命令 | 常规用时（秒） | 专项用时（秒） |
| --- | --- | --- |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 26.74 | 25.47 |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 1.42 | 1.42 |
| `python -Xutf8 -B -m unittest discover -s tests/contract/group` | 31.97 | 33.48 |
| `python -Xutf8 -B tests/clients/group/verify.py` | 5.08 | 5.66 |

## 托管验收

推送以 `62724cba192590756f1b72f896ee5af4947edb93` 起算。PR 和合入后实际主线均从产品基线起算。三份验收分别核对运行事件、完整 SHA、分类输入、实际作业、各步骤、门禁日志及完整尝试。跳过的三步仅为桌面系统条件不适用。

| 事件 | GitHub Actions 记录 | 第几次 | 成功作业 | 成功步骤 / 条件跳过 |
| --- | --- | --- | --- | --- |
| 推送 | [50897898941](https://github.com/nilesthump/IM-platform/actions/runs/50897898941/attempts/1) | 1 | 14 / 14 | 137 / 3 |
| PR | [50898098951](https://github.com/nilesthump/IM-platform/actions/runs/50898098951/attempts/1) | 1 | 14 / 14 | 137 / 3 |
| 实际主线 | [50902562171](https://github.com/nilesthump/IM-platform/actions/runs/50902562171/attempts/1) | 1 | 14 / 14 | 137 / 3 |

三次均首次运行通过，未合并不同尝试的作业。双审后复核主目录时漏传清单摘要，参数检查退出 2。随后显式传入下表 scope 收据的 SHA-256，确认 783 条原有路径后才推送。同步预检与应用分别用时 22.79 和 23.85 秒，均退出 0。任务工作树快进后，`python -Xutf8 -B tools/verify_frozen_architecture.py` 和上述 Acceptance 命令分别用时 0.14 和 26.98 秒，均退出 0。

## 合入与恢复

受保护主线严格要求 GitHub Actions 应用 15368 的 gate。合入时指定原候选为预期提交。原候选未签名，GitHub 核实主线合并提交的签名有效。父提交依次为产品基线与候选，远端和本地实际主线一致。合入后运行接口的关联 PR 列表为空。合入前校验命令 `C-e4768bf5-80e3-455e-a9f9-58e5dbe642f6` 留有 PR、两次运行编号和严格保护状态的对应记录。合并树与候选树均为 `d500d784581290b7cd6a46b3fda4374125e4f89f`。实际主线验收后，主目录 `recovery/s1-handoff-20261001` 和任务分支均仅快进。同步前后按原有暂存状态和路径内容指纹逐项比对。/root/integration_6f5200b8 完成独立集成复核。

Poll 演示使用固定午餐选项和真实计票。超时和空 502 仅经受控测试，未另实拍。Java 在早前原生实测中偶发 Echo 动作已提交但执行结果未确认，保留在途领取防止重发。回包异常与早前 TLS 握手错误的根因仍未确定。同版复跑通过。ADR-0004 的好友授权拒绝场景仍延后，Windows 本地跳过的 1 项架构和 4 项符号链接测试未计通过。展示批准范围、各轮恢复条件和研究记录限制详见上方核验文档。S4 Gate 仍开放。

外部目录 `C:/Users/21441/.codex/visualizations/2026/12/21/01a29629-dc0a-78e0-a43a-40d967360b84/product/`。以下按原始文件字节计算，研究记录另存。

| 验收收据 | SHA-256 |
| --- | --- |
| `regular-6f5200b8fc8025a6ce845517259092574a667dab.json` | `f67cc7c215ff5eb4d56199a9ee83741039aba81a0b489706eb6492050047db70` |
| `error-6f5200b8fc8025a6ce845517259092574a667dab.json` | `ac1f14739a9e85b757eab3b224d1ba11194d1ac5d18c1391da097ccc2ab9e3a5` |
| `scope-6f5200b8fc8025a6ce845517259092574a667dab.json` | `9ea9e9924d2391932cbb2b478a5f0f227cff9249b25b44d955b9a100f8df0a1d` |
| `preserved-before-6f5200b8fc8025a6ce845517259092574a667dab.json` | `aca066458f24327f5112b6010319c3e2727ce2e4ea77c2b4066b3db96d6afa41` |
| `integration-6f5200b8fc8025a6ce845517259092574a667dab.json` | `95cb673f83fbb50cecff1c1887fba497f329477947c72fb6cc8ff1e86495c698` |
| `sync-74c7632f3f1c84298a92f4887d876c9591b9fbba.json` | `9f6aa03f0e8821244ea3f58e5ccec8a312560b962b5153d47a9464038b15f468` |
| `hosted-push-50897898941-attempt1.json` | `6de03928b5ea708e5ed9c9488c2a37f16ab89c4e49faff8f32556e52512db2ee` |
| `gate-hosted-push-50897898941-attempt1.json` | `7c108c198f6340ff887ef16f1d24dfe0923bcb12d2eb7c0b2c319ec278b5877a` |
| `hosted-pr-50898098951-attempt1.json` | `1f2c025d35331601b12a0b03e2bdde44478a952b2112f8d972a1a295dc4e4cea` |
| `gate-hosted-pr-50898098951-attempt1.json` | `3de7983079b61ca0d5a3fc6f7398cbb6febaa6bb6985f26a370b8bf9554798ef` |
| `hosted-main-50902562171-attempt1.json` | `c3fcf877c22c3b4438278a25065ba9dec847a40f9ad187ae1ba2c58bffa3daf0` |
| `gate-hosted-main-50902562171-attempt1.json` | `b923e025f6d64f5a97190ddfea5977dbe3c30cd4d98fe458b473558efc3d57a9` |
