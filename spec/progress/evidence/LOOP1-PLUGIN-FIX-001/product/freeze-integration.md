# 业务插件消息和投票契约的独立验收

分支 `task/LOOP1-PLUGIN-FIX-001`，已附加工作树 `H:/.codex/worktrees/u/IM-platform`。冻结提交 `62724cba192590756f1b72f896ee5af4947edb93` 同提交常规与错误处理专项均 PASS。PR138 合入后实际主线 `9bf6e7b2302c030b6bb7c77d72ac22abba92525e` 已验收并同步到 H:/IM-platform，保留原分支和 783 个本地路径。

[PR138](https://github.com/nilesthump/IM-platform/pull/138) 基线 `1c1ee47f083f7e40ff5dca978a9f15800be193cf`。合入签名、父提交顺序、严格保护和文件树 `ded30f1b0747f3e57f56e4bc45c089e7019bd10a` 均已复核。主目录原分支 `recovery/s1-handoff-20261001` 和索引保持。任务分支也已快进到实际主线。

## 审查和实测

[冻结验证](../freeze/verification.md) 保留首轮常规审查 FAIL 与两处修复。修复后 /root/regular_62724cba 与 /root/error_62724cba 依次独立检查同一候选的 36 个 Git 对象。错误专项逐项记录 60 处保留处理，另在 PostgreSQL 16.14 注入延迟提交和审计失败，验证受理、事件、票、私有状态和回执的原子性。/root/integration_62724cba 独立核对两次审查、受保护合入、42 个作业的日志和检出号以及两处同步。

- `pwsh -NoProfile -File tests/infrastructure/smoke.ps1 -Profile go` 与 Java 同命令换用 `-Profile java`，均退出 0。按 CI 使用各自的临时配置，验证实际迁移、NATS、HTTPS 和 WSS。
- `python -Xutf8 -B tests/e2e/parity.py` 退出 0，816.58 秒。两种 profile 运行同一 Web 构建 `a5cf1f0d5f54d835331c55ac3071892982751173be9a3f2cf482558b8197c0bc`。核实临时容器与卷已清理。此处覆盖已有协议。ADR-0004 延后项未计入通过。
- 同步后 `python -Xutf8 -B tools/verify_frozen_architecture.py` 和 `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` 均退出 0，任务 active，干净工作树。

## 托管验收

| 范围 | 已核实的单次完整运行 | 结果 |
| --- | --- | --- |
| 推送 | [第 3 轮](https://github.com/nilesthump/IM-platform/actions/runs/50718323472/attempts/3) | 14 项成功 |
| PR138 | [第 1 轮](https://github.com/nilesthump/IM-platform/actions/runs/50718401251/attempts/1) | 14 项成功 |
| 实际主线 | [第 4 轮](https://github.com/nilesthump/IM-platform/actions/runs/50724355915/attempts/4) | 14 项成功 |

各轮核对分类、所需作业、137 个成功步骤及 3 个不适用的桌面平台步骤。推送第一轮和主线第一轮在初始健康检查收到 TLS 内部告警，推送第二轮及主线第二、三轮在 Go 冒烟握手收到 EOF。保留失败及对应 Gate，原样整轮重跑。额外三次本地 Go 冒烟均通过，临时 Caddy 报告运行至 localhost 证书签发间隔分别为 90.42、24.52、13.69 毫秒。没有托管机签发时间，不能确认失败原因。没有放宽 TLS、改动断言或拼接各轮成功作业。

## 收据

会话目录 `C:/Users/21441/.codex/visualizations/2026/12/21/01a29629-dc0a-78e0-a43a-40d967360b84/`。研究记录单独保存。自动审批以记录含阻断意见和失败结论为由拒绝将常规审查研究运行标为 PASS，`R-FIX-REGULAR-62724cba` 已按 BLOCKED 结束，64 个事件校验通过。旧候选的 FAIL 原样保留，新候选常规收据经独立核对为 PASS。辅助解析失败后用原始输出复核。首次下载日志因终端控制字符被拒，之后直接读取字节取摘要。验证生成的缓存按提交源码逐字节重编译确认后归档，已重新核验干净检出。

| 外部文件 | SHA-256 |
| --- | --- |
| `regular-62724cba192590756f1b72f896ee5af4947edb93.json` | `a5a0c199aa8b09724d44af316846114bc77b7683dbf5efee058a878db248bd6d` |
| `error-62724cba192590756f1b72f896ee5af4947edb93.json` | `cc371c05b617a579325672d309383904d83c7703eb7de0c52471a2567a527be1` |
| `integration-62724cba192590756f1b72f896ee5af4947edb93.json` | `1c13909eaefe64d347ddaaea78f431c1f0e61f3758d41efbc156b31ffbdee85b` |
| `scope-62724cba192590756f1b72f896ee5af4947edb93.json` | `7ece9e2dc3d510679b49f3f75ed0d6c82ad43db8d1f280056a4f8a67a9c4f190` |
| `preserved-before-62724cba192590756f1b72f896ee5af4947edb93.json` | `ae3e1f8a68e057526505e87415fb67aa32f33143d4ae6c5a405b4ddfba0361d6` |
| `failed-main-50724355915-attempt1.json` | `be442c4bd3dfed649b4e204bd43ad7643bf2109741b40c691b492df25fbaa719` |
| `failed-main-50724355915-attempt2.json` | `ab74055b717c016524505d3897ff090f04ca8062dcd7becab060d773b09bceee` |
| `failed-main-50724355915-attempt3.json` | `aac55c5acd8ec0f16d4484023839ab0d5a74afd4b6f637cb9300e05332c3f12a` |
| `failed-push-50718323472-attempt1.json` | `8b4f6b6c9cd0fc2c1de578b8676260e4e01073ee9f190202ccf83ba7ae1324ee` |
| `failed-push-50718323472-attempt2.json` | `a280da3829a5fcf395b489094c8b45265f71fffd62c0f80e3653aacd80c83fff` |
| `hosted-main-50724355915-attempt4.json` | `1a9453336d6e4a9c82a654021bfdcb738f203fd2d155bf8351f447e77ec86e4f` |
| `hosted-pr-50718401251-attempt1.json` | `7d49dba678c2adbc93b54392b4d0c7ea10485b0acd293f1c81cc0daf3444e0cf` |
| `hosted-push-50718323472-attempt3.json` | `229c4a127c17a61520b20ab2e91eb74842db25f805edf53776e5e2ffb033d82f` |
| `gate-hosted-main-50724355915-attempt4.json` | `28916ee8caa4053733f8b84521f4564b8f423cbddc1da61dfd663074b9364754` |
| `gate-hosted-pr-50718401251-attempt1.json` | `abef5c2e321bc846453534e8b3946e96bfd7f2efa9fdf8addc8f8efd64f21f1f` |
| `gate-hosted-push-50718323472-attempt3.json` | `8207be1022cce1aac177765800a0d5f80d3cbd6c3acbadf2004149fcf7598884` |
| `sync-9bf6e7b2302c030b6bb7c77d72ac22abba92525e.json` | `5f0c6a505d3445a3ba4708af69c5c40e9e35e1a46175d14bad23a9a96ebcc91d` |

本次仅接受冻结。三端真实交互和两套后端的产品验收仍须完成。不得向旧客户端增加发送权限，也不得以读取历史代替操作授权。
