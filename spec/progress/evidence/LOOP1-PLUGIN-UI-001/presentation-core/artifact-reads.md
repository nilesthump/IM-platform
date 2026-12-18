# 群快照与签名制品取用

## 基线与范围

2026-12-18，工作树 `H:/.codex/worktrees/u/IM-platform`，分支 `task/LOOP1-PLUGIN-UI-001`。PR128 候选 `71e7326429ee24b1e8268cc8e0dfe945fd959359` 已由 /root/surface_regular 和 /root/surface_errors 依次通过。复核了两份报告的 SHA-256、候选分支、顺序和独立性。/root/surface_hosted_audit 的[整合收据](pr128-main-audit.json) SHA-256 为 `8523914bd71798c81b37e615fd47701521f873749a75382964eae31f76354550`。

push 50123060891 第一次、PR 50123140196 第三次和实际 main 50130523851 第一次各有 9 项选中、94 步成功。Web、Desktop、Mobile 和 compatibility 未选中。复核了三份作业收据与同步收据的摘要、受保护主线的两个父提交、相同树和主目录 HEAD。实际 main `19618ce15a5569dc65f36c3e4103f0625ee22d4e` 与 GitHub 主线一致。同步时保留原分支和 782 个本地路径。原任务分支已快进到该基线后再开始本次变更。

## 同群分别验证两种权限

提交 `f2562c978464d5c1063272f7ee8ed036ee3d02de` 只涉及 `tests/e2e/presentation_tls.py` 和 `tests/e2e/go_tls_messaging.py`。已有并发写入用例在竞争结束后只检查胜者。新用例另建隔离测试群，复用此前通过 Registry 真实登记的两个签名制品及测试安装准备，不改变并发、回执和 Sync 续读的原断言。安装和授权由测试数据库准备，未验证 LIFE 安装流程。

| 群配置 | 成员持有两项权限 | 只撤成员取包资格 | 恢复资格后只撤实例呈现权 |
| --- | --- | --- | --- |
| 修订 1，声明式 UI | 快照固定 PUBLIC、版本和摘要，完整签名包与向量一致 | 相同取包 URL 返回 403，快照同修订为空，群主仍能获取 | 快照同修订为空，Registry 仍可取包 |
| 修订 2，自定义 UI | 同样验证完整签名包 | 相同取包 URL 返回 403，快照同修订为空，群主仍能获取 | 快照同修订为空，Registry 仍可取包 |

Go 和 Java 分别通过上述断言。完整对等测试复用了 Web 构建 `58bc0ef831639eecea2a71fec77db588a5b32a93e13efe05b96aebcb6b017577`，从 Go 恢复到 Java 后验了 16 个版本及两个独立故障。既有 ADR-0004 好友添加拒绝仍延期。原 Wasm 测试对纯 UI 的执行记录和动作表断言仍通过。三端实际打开后的加载、执行、订阅、后台任务四项计数仍待验证。

## 本地命令

Python 为 3.12.14，按任务卡使用 `-Xutf8 -B`。迁移用例经既有临时运行器启动隔离 PostgreSQL 16.14，容器只读挂载工作树。首次 parity 的 Go 两项新断言通过，随后 Wasm 因 PATH 中无 wat2wasm 退出。将上轮 WABT 1.0.39 的可执行目录临时追加到进程 PATH，重新从头运行成功。

| 命令 | 退出码 | 结果 |
| --- | ---: | --- |
| `python -Xutf8 -B tools/verify_frozen_architecture.py` | 0 | 规范、历史 PDF 与 ADR 校验通过 |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 0 | 无违规 |
| `python -Xutf8 -B -m unittest discover -s tests/architecture` | 0 | 98 项通过，Windows 跳过 1 项 POSIX 用例 |
| `python -Xutf8 -B contracts/http/verify-group.py` | 0 | 35 个正例与 30 个反例 |
| `pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` | 0 | 20 个错误码 |
| `node contracts/plugin-api/verify-registry.mjs` | 0 | 2.0 和 2.1 均通过 |
| `python -Xutf8 -B contracts/plugin-api/verify-instance-grants.py` | 0 | 20 个结构、23 个用途与权限用例 |
| `python -Xutf8 -B -m unittest discover -s tests/contract/group -v` | 0 | 33 项通过 |
| `DB_TEST_ENABLE=1 python3 -Xutf8 -B -m unittest discover -s tests/database -v` | 0 | 19 项通过 |
| `go -C backend/go test ./...` | 0 | 全包通过，使用缓存 |
| `python -Xutf8 -B tests/e2e/parity.py` | 1 → 0 | 120188 ms 后因缺编译工具中断，复跑 397344 ms |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 0 | 测试提交干净，5 队列、48 任务，唯一 active |

本轮 Coordinator 记录为 `R-UI-1218-COORD`，复跑输出对应第 96 项事件，含文件哈希与提交号。测试写者为 `R-UI-1218-GROUP-ARTIFACT`。启动前读取按 prospective_resume 标为不完整。首次提示管道和 PowerShell 参数绑定失败后改用原文文件登记、Python 入口执行。两次只读调查因复用已绑定提示 ID 失败，均重新按同一原文注册。写者的首次架构输出管道提前关闭，完整复跑通过。研究记录独立于产品接受。

## 宿主输入和待决策处

- 可信输入来自当前 Session 下的群快照及带指定用途与摘要的 Registry 获取。Registry 2.1 的 `manifest.signerKey` 携带原始 Ed25519 公钥。端须独立核验包、清单、签名及文件，并重验当前资格。只持有签名包不能授予呈现权。
- Windows 处于 `BLOCKED_BY_ARCHITECTURE`。PR124 独立控件原型直接使用 webview2-com 0.39.1 和 windows 0.62.2。二者在 Desktop Cargo.lock 中为间接依赖，现行 §6.1 的 native_packages 与 `ci/check_architecture.py` 的直接依赖检查不允许引用。最小问题是是否只为 ADR-0019 独立 WebView2 控件的创建、隔离与释放批准这两项直接绑定。宿主业务及授权留在 TypeScript，来宾不引入 Tauri IPC。
- Android 设备能力检查分别在两个临时 x86_64 Android Studio 模拟器上运行，未安装或修改产品应用。API 34 Google APIs rev14（UE1A.230829.050/12077443）对 Ed25519、EdDSA 两个名称调用 KeyFactory 和 Signature 均返回 NoSuchAlgorithmException，设备检查退出 4，外层脚本退出 1，没有验过任何包。API 37.0 Google Play 16K rev4（CP21.260330.005/15181570）使用 AndroidOpenSSL，声明式、自定义、业务三份签名均通过，对应三份篡改均被拒绝，退出 0。未验证其他镜像。无法验签时应明确拒载并恢复宿主默认，不能跳过签名检查。
  - 复验输入取 `contracts/fixtures/registry/surface-v2.1.json` 中 positive 的 signingInput UTF-8 原文、request.package.signature 和 manifest.signerKey。把 Base64 解码后的 32 字节公钥加上 X.509 SPKI 前缀 `302a300506032b6570032100`，用 Kotlin 调用系统 KeyFactory.getInstance("Ed25519") 和 Signature.getInstance("Ed25519")，对每项验证原文，再将首字节异或 1 后重新初始化并要求验签返回 false。
  - 本地以 Android Studio kotlinc 编译，SDK build-tools 37.0.0 D8 转换。两台设备均经 `adb -s emulator-5586 shell CLASSPATH=/data/local/tmp/check-ui-sig.jar app_process /system/bin CheckKt` 运行，使用隔离 adb 端口 5174。外部复验脚本在 `C:/Users/21441/.codex/visualizations/2026/12/18/01a286e8-2ed9-7971-9103-2a5f9a259615/`，分别为 `provider_check.py` 和 `provider_37.py`，研究事件 97、103。早期两次探测未正常退出且临时路径被占用，进程退出后已清理。最终复验分别捕获上述明确结果。
- WSS v1 和 Sync v1 只传 TEXT。0001 中 PLUGIN 行有 fallback_text，但 Go 的 `core/sync.go` 读取 text_body，Java 的 `core/im/Sync.java` 拒绝非 TEXT 行。现有消息保留原文与带版本的历史插件消息回退需分别验收。未修改现行消息格式、ACK 或读取授权。
- Web 独立来源仍须在签名 CSP 下仅加载已核验的包内入口，绑定本次窗口和授权生命周期。客户端目录不在当前双后端切片的 allowed_paths 内。本次无产品视觉变化、截图审批或客户端宿主通过结论。

本轮为 UI 任务的双后端取包与撤权验证。按最终提交 SHA 在 `C:/Users/21441/.codex/visualizations/2026/12/18/01a286e8-2ed9-7971-9103-2a5f9a259615/release/` 查收 `regular-<sha>.json`、`error-<sha>.json` 和 `integration-<sha>.json`。依次核对独立常规审查、另一位新审查人的错误处理专项、适用的候选及实际 main 作业与步骤、受保护合入和主目录同步。缺一项先补该环节。当前提交不预写独立通过结论。

继续同一 active 任务。客户端生产路径未在当前切片开放。先确认三端切片的精确文件和 GUI 证据矩阵。Windows 直接绑定须有 Human 决定并完成冻结验收。按端检查签名、同修订撤权、默认优先、隔离和历史文本回退。Web 选择只驻内存。