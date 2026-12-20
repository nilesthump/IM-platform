# LIFE 冻结验收及同步

分支 `task/LOOP1-PLUGIN-LIFE-001`，基线 `f8cdcfb81099e8121e47086766680efdd6cb7c5e`，冻结候选 `8618a621fb63e70802454ea6a3c956378ec42604`。常规独立审查 /root/freeze_regular_8618 与错误处理专项 /root/life_error_resume_8618 均 PASS。核验覆盖候选全部 28 个路径。先前失败、修复及回归见[冻结验证](../freeze/verification.md)。中断的首次专项不计入接受。复验时产生的 CPython 缓存已核对原脚本及哈希并另存，干净 Acceptance 重测通过。

| 运行 | 结果 |
| --- | --- |
| [推送](https://github.com/nilesthump/IM-platform/actions/runs/50646505265) | 首次 Go transport smoke 在 TLS 握手时收到 EOF，deploy 与 gate 失败。没有修改代码或断言。同一 SHA 第二次完整运行 14 项通过。 |
| [PR135](https://github.com/nilesthump/IM-platform/actions/runs/50646542543) | 首次 14 项通过 |
| [实际主线](https://github.com/nilesthump/IM-platform/actions/runs/50649836230) | 首次 14 项通过 |

逐项核对分类日志、完整尝试、作业及步骤。仅桌面跨系统不适用步骤按条件跳过。GitHub 严格保护要求 gate，禁止强推。PR135 签名合并主线 `86299ce958db84b3d31f5c95d71b23bde79b2c0a`，父提交依次为基线与候选，树 `9fd3d19eaa3772ca3dd72e8c6dfae3c83a2e0d25` 与候选相同。H:/IM-platform 及任务工作树均仅快进至该提交，原分支、782 个本地路径与索引均保留。/root/life_freeze_integration 独立复核。以上接受只覆盖冻结。

## 收据

外部目录 `C:/Users/21441/.codex/visualizations/2026/12/19/01a28dcd-157d-7123-be97-5095fd26053a/`。路径指纹及原始命令记录单独保留。

| 文件 | SHA-256 |
| --- | --- |
| `regular-8618a621fb63e70802454ea6a3c956378ec42604.json` | `4bfbe3c733bb2a77f0d75da8c21231b49bf1f10198e040c0f3cbcff00f543ea8` |
| `error-8618a621fb63e70802454ea6a3c956378ec42604.json` | `948457327173c351bdfcf16bed8e4c8b4c0e211085d48ef2c59b6eddfd25715f` |
| `hosted-push-50646505265-attempt2.json` | `74ce619746222cb85823c633f6cf29e2ee16b33407e5168e59ba9a972120b903` |
| `hosted-pr-50646542543-attempt1.json` | `54418aac9baea73a0c4de046e2581e475ac61fdc60a029986cd8e7910bb7faf8` |
| `hosted-main-50649836230-attempt1.json` | `7c8a9f609b126e12100d2155b375213d3f54490a5913a40b26878be2959bde72` |
| `sync-86299ce958db84b3d31f5c95d71b23bde79b2c0a.json` | `eab4b6f31b157d6df17ad1ae381dc3334a10f2ce7ccd0b05db4cad36a8671a2f` |
| `integration-8618a621fb63e70802454ea6a3c956378ec42604.json` | `ffaecc0f19dc2ccc1ac47c3e38fbafd52322176657a26760ed5e86f8b40e600e` |
| `failure-50646505265-1.json` | `1af8b6ff801751a08b259e590729c18361d29e133ff30e97c159d4ea28c608df` |

## 研究记录

初次冻结与后续集成运行分别按 FAIL 和 CANCELLED 保留。协调恢复使用 R-LIFE-1220-resume-01a28dcd。独立集成预核截断管道导致 seq 52 缺少结束事件，已标记 FAIL 并校验。重跑用关联记录保留真实结果。研究过程不能替代验收。
