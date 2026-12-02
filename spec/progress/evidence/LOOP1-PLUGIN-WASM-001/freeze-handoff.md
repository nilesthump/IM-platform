# ADR-0017 冻结交接

## 已审核的草案

`task/LOOP1-PLUGIN-WASM-001` 的草案提交为 `d4a66e1c5f98c3fe2e4b3f50863466cb2345e398`，基线为 PR118 的 `8bd8f86b6b958138ca83cc98bdc94aa441f158bf`。两项审查均从同一干净候选独立进行。

| 项目 | 结果与证据 |
| --- | --- |
| 常规独立审查 | PASS，independent_draft_review，Recorder `R-WASM-REGULAR-D4A66`。签署报告 SHA-256 `7f11ab66e8b3daa4b4997f1996ef54f223fa3083f11297cc7457ea8045ed2e3d`。复算两个证据包共 221 个哈希条目及校准观测。 |
| 错误专项 | PASS，independent_error_specialist，Recorder `R-WASM-SPECIAL-D4A66`。签署报告 SHA-256 `37d314961223c3f15ea6b07c1e030b786a7987b50c82c94a367d0b10cb15fb09`。检查来宾中断、资源拒绝、进程异常退出、存储拒写和并发。 |
| 托管记录 | [任务分支推送](https://github.com/nilesthump/IM-platform/actions/runs/46809653767) · [PR 运行](https://github.com/nilesthump/IM-platform/actions/runs/46809784515) · [PR119](https://github.com/nilesthump/IM-platform/pull/119) |

草案的校准表明在同 VM 上持续运行插件时，Java IM 的尾延迟上升。正式产品须在目标部署预算上以真正获准的 Registry 制品验证两端正确性、故障隔离及并发 IM 尾延迟，并验证不可信或损坏的进程回复明确失败。[原始校准](calibration/report.md)

## 正式冻结候选

[Human 批准](freeze-approval.md) 后，协调者使用同一任务分支的下一次提交进行 formal freeze。先前已验收并同步的主目录 HEAD 为 `8bd8f86b6b958138ca83cc98bdc94aa441f158bf`。候选经两位 fresh Agent 对同一最终 SHA 分别完成常规及错误专项后提交精确 HEAD 的 hosted CI，审查结论及运行链接可从 PR119 对应的提交恢复。最终的 actual-main 验证和主目录同步结果在集成后记录。当前任务队列为 backlog。

本地基线使用 `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` 在干净草案提交上验证五个队列与 47 个任务。修订后的 `python -Xutf8 -B tools/verify_frozen_architecture.py`、`python -Xutf8 -B ci/check_architecture.py --scope all --json`、`python -Xutf8 -B -m unittest discover -s tests/architecture`、`python -Xutf8 -B contracts/plugin-api/verify.py` 与 `node contracts/plugin-api/verify-registry.mjs` 均通过。架构测试运行 99 项，含 1 项按平台跳过。首次架构检查的 Recorder 输出在 Windows 管道转码时失败，显式启用 UTF-8 后重跑成功，命令和退出码保存在 `R-WASM-FREEZE-WRITER-DEC02`。
