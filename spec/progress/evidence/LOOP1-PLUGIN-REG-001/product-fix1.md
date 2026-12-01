# Registry GET 产品修复验证

/root/product_regular 在候选 `053adc0fe85656bd2c83472a49380d25b8d2dfc4` 的[常规审查](product-regular-053adc0f.md)发现两处可复现的双端差异。原报告 SHA-256 为 `c0807466e2282886c35abada8db7321dc36bb8ac418bcaa28c8253485df82964`。该候选未送专项或触发托管 CI。

/root/product_fix 在已分配根 H:/.codex/worktrees/reg/IM-platform、任务分支 task/LOOP1-PLUGIN-REG-001 完成产品修复 `45d2fe88389208c0b4e3680caf18036ae770712d`。基线为 PR116 actual main `21b9e363b005f48d5a8c61abca8dd144fb1715f8`。本地修复验证由写者执行。

## 修复与真实入口用例

Java Gateway 和 Core 的 Tomcat 连接器保留编码斜线，两个角色分别指定允许的 Registry GET 原始路径。连接器的前置检查根据方法、完整路径和第一个编码斜线的位置，仅允许末段含编码斜线。Gateway 转发原始 URI，Core 先划分原始路径段，再解码版本。共享传输支持只处理 HTTP 路径编码。Java 直接通过已有固定 Java/Spring 配置编译，既有 Servlet 容器来自同一锁定依赖树。

真实 PostgreSQL 分别保存 `release/2025`、`release%2F2025`、`registry/registry` 三个旧版本。每条数据都有内层清单完全对应的 ZIP、独立包摘要、原配对组件、实际卷文件与逐版本授权。两端均核对被授权用户的 200 完整响应、包原字节和原摘要拼写，以及其他账号的 403。Java 通过真实 Caddy 入口额外发送四种不符合允许范围的编码斜线请求（更换方法、非 Registry 路径、对话段、插件段），均返回 400。

查询校验在判断无歧义关联后返回错误。未知参数交换前后顺序、重复用途或空 expectedHash 时，两端均在认证前返回 400 VALIDATION_FAILED 并回显合法唯一 requestId。重复同一 ID、两个不同 ID 和非法 ID 均返回 400 与重新生成的规范 UUID。

## 本地命令

TLS 测试按 Go、Java 顺序，共用一次性快照目录 `C:/Users/21441/AppData/Local/Temp/reg-product-fix1-01a22c11`。下表中的 SNAP 指此完整路径。两端均验证了 CA 与主机名、HTTP/WSS 流程及测试资源清理。友好关系拒绝的 ADR-0004 既有延后项保留。停写的 Go 数据库与文件卷在另一个 Java 项目恢复；八个引用逐个校验，其中一项缺失、一项损坏的独立注入均检出，其余六项继续通过。

| 命令 | 退出 | 耗时 | 可复核结果 |
| --- | --- | --- | --- |
| `python -Xutf8 -B tests/e2e/go_tls_messaging.py --profile go --registry-handoff SNAP` | 0 | 103.859 s | Go TLS 全程及快照；stdout SHA-256 `eef3cb0f56e7778d2eb5e5c0f0c663510847cd7f6bfa5ef1e86b9f2310ab06eb` |
| `python -Xutf8 -B tests/e2e/go_tls_messaging.py --profile java --registry-handoff SNAP` | 0 | 111.625 s | Java TLS、跨实现恢复；stdout SHA-256 `603625a4cf99afa8da76600a4965a733954b94c1f9b879fbf740380d83f530ad` |
| `docker compose -f deploy/compose.yaml -p reg-product-fix1 --profile java build core-java` | 0 | 109.984 s | 固定镜像中的 Maven 构建 |
| `DB_TEST_ENABLE=1 python -B -m unittest discover -s tests/database -v` | 0 | 15.047 s（含容器创建与清理） | 网络隔离 PostgreSQL 16；13 项、零跳过；stderr SHA-256 `eb8ab9f1bd3dad099e064036b9b97e55fc8353b337b699064e391aefbc04e493` |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 0 | 1.937 s | PASS |
| `python -Xutf8 -B -m unittest discover -s tests/architecture -q` | 0 | 36.422 s | 99 项，一项按平台跳过 |
| `go -C backend/go test ./...` | 0 | 5.266 s | Go 包测试成功 |
| `node contracts/plugin-api/verify-registry.mjs` | 0 | 0.156 s | 5 个签名包、28 负例、25 获取、20 登记步骤 |
| `python -Xutf8 -B contracts/plugin-api/verify.py` | 0 | 0.094 s | v1 的 79 个向量及 16 项变异控制 |
| `python -Xutf8 -B -m unittest discover -s tests/ci -q` | 0 | 7.828 s | 42 项，四项按环境跳过 |
| `python -Xutf8 -B -m unittest discover -s tests/contract/group -q` | 0 | 30.296 s | 29 项通过 |
| `pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` | 0 | 6.687 s | 9 项公开操作及兼容检查成功 |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 0 | 30.125 s | 提交 45d2fe88、status_entries=0、任务仅在 review |

首次在沙箱中发起 Docker 构建时无权读取 buildx 配置，退出 1；获准使用本机 Docker 后同命令通过。首次工作树尚有本次修改，恢复检查按其干净提交要求退出 1；提交后重跑通过。研究记录 `R-REG-product-fix1` 关联原审查 `R-REG-053-reg`，父运行 `R-REG-01a22c11`。以上结果供最终 SHA 的两次独立审查及托管验收使用。产品同步与 S4 Gate 仍待协调者执行。
