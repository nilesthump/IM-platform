# 迁移 0004 的部署账本复验

PR120 的首个候选为 `80573a32e62739c4d272dfb91e1a9eb7f1f7cbf7`。常规审查和错误专项在该提交上均通过。报告 SHA-256 分别为 `91678eaacc66267119a05797f0677582797391a7d96d910fd8db109d567a1419`、`6c8e92c478fe2aa491578b78cb3bfc2ecf984660b52db3d3a8295d7ea9bcd66a`。此前托管运行保留其实际结果。[任务分支运行](https://github.com/nilesthump/IM-platform/actions/runs/46824047595) · [PR 运行](https://github.com/nilesthump/IM-platform/actions/runs/46824102206)

Go 部署冒烟和 TLS 消息端到端测试读取 PostgreSQL 的实际迁移账本。两处期望清单止于 0003，部署正确应用 0004 后都明确失败。修复将清单更新为 0001–0004 的四个完整名称，并保留逐行、区分大小写、顺序一致以及数据库查询成功的要求。两入口的故障测试共用同一组输入，包括漏掉最后一项、额外行、同长度的未知版本、重复行、次序错误、大小写变化、含分隔符的单行和查询进程失败。[失败部署步骤](https://github.com/nilesthump/IM-platform/actions/runs/46824102206/job/143265109759)

本次修复者为 `/root/fix_ledger`，Recorder 为 `R-FIX-LEDGER-7974`。以下命令均从分配的任务工作树运行。

| 验证命令 | 本地结果 |
| --- | --- |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 干净基线通过，五个队列，47 个任务。 |
| `python -B -m unittest discover -s tests/contract/group -p test_verification_failures.py -v` | 7 项通过，94.358 秒。 |
| `pwsh -NoProfile -File tests/infrastructure/smoke.ps1 -Profile go` | 使用临时配置的真实 Compose 部署通过 PostgreSQL 迁移、NATS、HTTPS 和 WSS 验证；协商 TLS 1.3。 |
| `python -B tests/e2e/go_tls_messaging.py --profile java` | Java profile 通过迁移账本、TLS 证书、Registry、消息 ACK、Outbox、重试和会话撤销验证。ADR-0004 已延期的好友授权用例仍按原规则报告。 |

数据库迁移、运行器及业务服务在这次修复中没有变更。新提交仍须依次完成两项独立审查、精确提交的托管验证、受保护合入及实际主线验证与同步。


## 迁移名称类型修复

候选 `8315307274e4aebc563161840c2d9cd11846706d` 的常规独立审查由 `/root/final_regular` 完成，结果为 PASS，报告 SHA-256 为 `ecb6354407faba8da2c570ebe30cb7480b93b96d23387985bf93bd87c96012e8`。错误专项由 `/root/final_special` 完成，结果为 FAIL，报告 SHA-256 为 `7a7527e9be143dda8fc4872e2c5e8e01ce9530eaa2fc0545e7a8f32a5639d563`，逐文件清单 SHA-256 为 `41a2fe070bf748369942aea0729a5288b53a6edb5f6adcce7402261683084103`。该提交未推送。

专项向现有 Go 部署验证进程提供三个正确的迁移名称，将第四项分别换为 JSON 布尔值 true 和只含第四个名称的数组。两个进程都错误地返回 0 并输出 PASS。PowerShell 的比较取决于左值类型。修复由 `/root/ledger_type_fix` 完成。部署断言先检查数组长度，再逐项检查字符串类型并以 ordinal 规则比较预期名称。两处验证入口的共享故障向量增加上述两种输入。

| 本地验证 | 实测结果 |
| --- | --- |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 修复前的干净候选通过，5 个队列、47 个任务。 |
| `python -B special-83153072-ledger-types.py`（独立专项留下的复现脚本） | 正常四行退出 0；两个错误输入分别退出 1，均未输出 PASS。 |
| `pwsh -NoProfile -File tests/infrastructure/smoke.ps1 -Profile go` | 真实 Compose 环境通过 PostgreSQL 迁移、NATS、HTTPS 和 WSS，使用 TLS 1.3。 |
| `python -B -m unittest discover -s tests/contract/group -p test_verification_failures.py -v` | 7 项全部通过，111.297 秒，包含两处账本入口的 15 组向量。 |

命令记录见 `R-FIX-LEDGER-TYPE-831`。最终提交需重新取得独立常规审查、错误专项和托管验收。
