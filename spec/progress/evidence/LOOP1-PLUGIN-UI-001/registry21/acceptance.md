# Registry 2.1 双后端接入

PR125 主线为本切片基线，哈希和验收见 [独立整合记录](pr125-main-audit.json)。用户在确认三端产品需要群呈现快照和管理员按预期修订更新操作后选择“批准准备这两项契约，并继续 Go/Java 的 Registry 2.1 产品接入”。两项操作的候选表示及授权条件见[契约草案](presentation-contract-draft.md)及[OpenAPI 草案](presentation.draft.openapi.json)。

在干净的任务工作树，`pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` 通过。共 5 个队列和 48 张任务卡，工作树状态与 diff 均为空。实现研究记录为 R-GO-REG21。

## 产品和兼容范围

产品提交 `cb5d5e8a03544387c0293ce99f9272531e7ba9f2` 以原始签名清单的格式选择 Schema，由同一格式的冻结定义生成回执的 validatorVersion。三类受理制品共用内容、签名、发布者绑定、不可变版本与幂等登记检查。Go 和 Java 的 GET 均按请求成员、群或空间、用途、确切版本和原发布者当前资格读取。获取包后是否能在某端呈现仍需宿主和实例授权。

## 本地运行

| 命令 | 观察结果 |
| --- | --- |
| `go -C backend/go test ./...` 及 `go -C backend/go test ./core -run "^TestRegistry" -v -count=1` | Go 1.26.6，两个命令退出 0。Registry 单测直接验证 5 个 2.0 与 3 个 2.1 签名制品及回执，检查独立停写配置。这个本地 Go 单测命令没有启用外部 PG/NATS 测试环境。 |
| `javac --release 21` 编译两份 Java Registry 产品文件，随后运行签名向量探针 | 研究记录 R-JAVA21-1212B 中 5 个 2.0、3 个 2.1、跨版本冲突签名包、旧 Get 形状与 9 项拒绝均通过。实际部署入口另由 parity 验证。 |
| `python -Xutf8 -B tools/verify_frozen_architecture.py`、`python -Xutf8 -B contracts/plugin-api/verify.py` 和 `node contracts/plugin-api/verify-registry.mjs` | 均退出 0。v1 共有 79 个结果、16 个变异对照。2.0 的 5 个正例、28 个负例、25 个读取和 20 个登记转换通过。2.1 的 3 个正例、9 个负例、23 个授权及宿主案例、14 个混合转换通过。 |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` 与 `python -Xutf8 -B -m unittest discover -s tests/architecture` | 初次发现任务卡缺少 `allowed_paths` 的 SRC-07 声明。补充后全范围 PASS，0 违规。99 项架构测试中 98 项通过、1 项平台条件跳过。 |
| `DB_TEST_ENABLE=1 PGHOST=127.0.0.1 PGUSER=postgres PGDATABASE=postgres python3 -Xutf8 -B -m unittest discover -s tests/database -v` | PostgreSQL 16.14，17 项通过，0 项跳过，26.738 秒，包括 2.1 引用拒绝有损回退。[数据库复验收据](pg16-migration.json) |
| `docker compose -f deploy/compose.yaml --profile go --profile java config --format json` | 读取两个 Core 的实际环境与只读 Schema 挂载。未设开关时均为 false；仅开 2.0 和仅开 2.1 的配置分别传给两端。 |
| `python -Xutf8 -B tests/e2e/parity.py` | 候选在两个实际 Compose 环境使用同一份 Web 构建，493.047 秒，退出 0。[双端 HTTPS 与恢复收据](registry21-tls-acceptance.json) |

parity 在 Windows Docker 引擎 29.5.2、Compose 5.1.4、Caddy 2.11.4 和 Node.js 24.16.0 上运行。复验须让 Docker、Node.js、npm 及 WABT 的 `wat2wasm` 命令可用。脚本为每个 profile 分配独立项目、端口与本地 CA，自动建立 PostgreSQL、NATS 和配置，并在实际 Core 服务切换两种写入配置。

两端均签发三类 2.1 回执，拒绝 9 类不合法输入，逐次验证收件成员与原发布者绑定。2.1 停写时新请求身份返回 503，已授权同一请求可重取原回执。同期真实 2.0 新登记成功。Go 的 PostgreSQL 与 A01 备份恢复到 Java 后逐项核对 16 个版本，缺失和损坏测试均产生预期结果。两端项目清理完成。此套件仍按 ADR-0004 单列历史暂缓的好友添加拒绝案例。

## 未决工作与恢复

两项拟议群呈现操作已校验 OpenAPI 3.1 的 GET、PUT 与全部 10 个引用。草案规定 `plugin.changed` 通知触发按权限重新获取，修订前置条件只用 GET 的群配置修订。正式冻结、Core 新操作、三端产品接入与 S4 Gate 待后续分别验证。

最终候选在产品提交之后仅补部署说明、草案语义与验收证据。按[执行状态](../../../current.md)的最终提交查独立常规审查、错误处理专项和托管集成收据。
