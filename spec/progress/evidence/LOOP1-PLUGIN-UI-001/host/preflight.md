# 群会话呈现的端侧制品复验

2026-12-18，任务 `LOOP1-PLUGIN-UI-001` 仍在 active。工作树 `H:/.codex/worktrees/u/IM-platform`，分支 `task/LOOP1-PLUGIN-UI-001`。本轮从 PR129 已验收的实际主线 `597759fc13589aa32964ab6731b5073dd7987f38` 开始。独立整合人 /root/hosted_check 的[收据](pr129-main-audit.json) SHA-256 为 `5554f2dc0d32c95d14bbadfcab537816da3fc65d68e791959cce9b51d6712a5c`。复核了候选 `a0828dc4b753f9ee116eef584a245f020525aa67` 的两份独立报告、push 50215739941 第 2 次、PR 50215787687 第 2 次、实际 main 50219851095 第 1 次及同步收据的摘要，原分支和 782 个本地路径保留。

## 验收范围与实现

范围提交 `602ee833` 在产品改动前列出新的客户端路径和后续 GUI 矩阵。/root/host_kotlin 提交 `11ee7a79b8acb89f0faaaa538554a372d057c381`。/root 提交 `4d60d52c0cf1d82d0f1c9b5154f5a20d643d4ed6`。未改契约、架构、数据库、后端或已批准的视觉表现。

- 依据 §6.1、§8.1–8.2、ADR-0019 及 Registry 2.1，TypeScript 为 Web 与 Desktop 共用，Android 由 Kotlin 独立实现。复用客户端解析器，新模式仅供显式选择。WSS 仍拒绝 null。对 8 MiB 范围内的大量小对象也限制解析节点数，512 个值足够容纳两份各 32 行的文件表与清单。快照修订按无符号十进制和安全整数范围读取。
- 宿主从可信账号和群构造请求，绑定请求标识、版本、用途及群投影的摘要。制品校验覆盖两类纯 UI 的结构、平台、API、槽位和权限配对、RFC 8785 包摘要、Ed25519 分离签名、逐文件摘要、顺序、路径、类型、资源大小、CSP 和入口。声明权限不授予额外动作。只返回文字、方向和间距等有界数据或自定义包已核验的标志。没有返回脚本、执行代码或向后端订阅。
- 新请求先移除旧结果，同修订仍复验。显式默认只读快照，不取包。已验证包也须再读当前快照，防止取包期间实例呈现授权被单独撤回。撤销时先废弃在途结果。无权、丢失选择、旧修订、无验签能力或错误不恢复旧视图，不写群配置。业务已知拒绝具有明确原因，意外异常传播。
- 当前只实现宿主 SDK 的加载边界。实际应用仍须提供会话绑定的 HTTPS 传输、触发刷新和释放、界面及隔离容器。接口回调须验证目标、拒绝重定向和缓存、限制读取大小、保留鉴权与网络错误。当前未接入 Chat 入口，无用户界面或产品投放结论。

## 首次常规审查与修复

/root/sdk_regular 对候选 `7495c062421954151c19a2465d61e8ce2d9b133b` 给出 FAIL。旧请求的取消回调可在新请求尚未登记时同步重入，导致账号退役后，遗漏的在途请求又发布已校验的结果。该提交没有单独推送或触发验收。原报告在本次收据目录 `regular-7495c062421954151c19a2465d61e8ce2d9b133b.json`，SHA-256 为 `89b2fd5fc19935fb439bd29d2d96aa7086882b8424c8b19c30bebd1328ab4565`。

/root/sdk_fix 独立修复提交 `3dd40049bbf5cf52ef1f1b9259122147089eea31`。复用 AbortController 标识当前请求，先确立所有权再触发取消，读取、错误处理及发布按当前所有权决定。补充同步重入、退役和默认选择回归。Android 和签名策略不变。研究运行 `R-UI-SDK-FIX-1218` 中，`python tests/clients/group/verify.py` 用新回归测旧代码退出 1，修复后退出 0（事件 52、60，41109、3703 毫秒）。修复者另复验了 Registry、group、Send、Sync 和架构用例，npm 权限和编译产物影响的两次失败均已复跑通过。API 37 补试宿主图形模式也未完成启动。下表和运行区别保留首次候选前的验证历史。修复后重新执行 `python V/edge.py`，研究事件 326，7969 毫秒，退出 0。更新后的 `surface.js` SHA-256 为 `19f33bf0e83183c770b2d92aa54463a949df95ffaebabe9dfcac63c590c69922`。按最终提交检查新的独立双审。复跑 `python V/real.py` 的本机回执存入同一收据目录 `tls-<sha>.json`，若缺失则复跑。不得以首次候选的结果代替后续验证。

## 可复验结果

本机脚本目录 `V=C:/Users/21441/.codex/visualizations/2026/12/18/01a286e8-2ed9-7971-9103-2a5f9a259615/host`，从工作树执行。Python 使用 3.12.14，参数 `-Xutf8 -B`。编号为独立研究目录下 `R-UI-HOST-1218` 的命令启动事件，Android 构建使用 `R-UI-HOST-KOTLIN-1218`。研究记录只用于追溯命令。

| 命令 | 事件 | 毫秒 | 退出 | 观察 |
| --- | ---: | ---: | ---: | --- |
| `node contracts/plugin-api/verify-registry.mjs` | 167 | 282 | 0 | 两代登记、签名与授权向量 |
| `python contracts/http/verify-group.py` | 169 | 453 | 0 | 35 正、30 反 |
| `python tools/verify_frozen_architecture.py` | 171 | 156 | 0 | 架构来源通过 |
| `python tests/clients/group/verify.py` | 144 | 5422 | 0 | 严格编译、原群行为、签名包、重签异常包、显式默认、撤权和在途作废 |
| `python V/edge.py` | 146 | 8422 | 0 | Edge 159 实际 Web Crypto，两类制品及同修订撤权 |
| `python V/real.py` | 181 | 421641 | 0 | Go、Java 两次完整对等测试，各增加 20 次 SDK 验证 |
| `python tools/verify_client_send.py --scope shared` | 189 | 3016 | 0 | WSS、数字、重复字段 |
| `python tools/verify_client_sync.py --scope shared` | 191 | 2843 | 0 | Sync、错误传播及清理 |
| `python ci/check_architecture.py --scope all --json` | 204 | 1625 | 0 | 无违规 |
| `python -m unittest discover -s tests/architecture` | 206 | 24078 | 0 | 98 通过，Windows 跳过 1 项 |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 209 | 36875 | 0 | 5 个队列，48 个任务，产品提交干净 |
| `python tests/clients/web/verify.py` | 212 | 15281 | 0 | 既有 Web 构建、行为和外观回归 |
| `python tests/clients/gui/native.py gradle '-PimSendInstrumentation=im.platform.client.plugin.SurfaceChecks' assembleDebug assembleDebugAndroidTest` | Kotlin 44 | 19359 | 0 | 测试 APK 两份资源与原始契约向量逐字节相同 |
| `python V/device.py 34` | 163 | 106422 | 0 | API 34 真实应用测试，缺少系统验签时明确拒载 |
| `python V/device-dex.py` | 231 | 91937 | 0 | API 37，原 Kotlin 源码与同一组测试断言在 Android 上验签成功 |


### 运行区别

Edge 测试以锁定的 TypeScript 工具链编译 NodeNext 模块，用临时浏览器配置和仅监听回环的静态服务加载。用受控回调返回两份真实签名向量及同修订空投影。结果 `verified-and-revoked` 各一次，浏览器未运行包内脚本。编译后 `preflight.js` 和 `surface.js` 的 SHA-256 分别为 `71b757c8555794799331c87bdd32f315fb29d603c930d111f94260ba8db963d0` 与 `309e905eb94363cda03da2258db9ecddf67b4dad8fa384203b13914477613175`。

HTTPS 复验把 WABT 1.0.39 加入本次进程 PATH。临时运行器 `V/real.py` 调用 `tests/e2e/parity.py`，在 `exercise_artifact_reads` 原断言成功后追加 `V/real.cjs`。使用 Node 24.16 与已编译的实际共享模块，分别选择 WEB 和 DESKTOP。测试账号凭据经匿名管道传入，复用该环境生成的公开根证书，正常验证主机名和证书，不改系统信任。每种包观察正常成员、撤权成员、群主、已恢复成员、仅撤实例权的成员。有选择时先后两次读快照并取包一次，空选择只读快照。原有跨端测试、备份和清理均通过，ADR-0004 延期项未计通过。两套后端使用同一份原 Web 构建产物 `6c5294dae0e050d5fafac1427b89d3945526566e4eaadb26b6b9446373807679`。SDK 是单独编译的模块，不能据此认定已接线到 Web 应用或 Tauri 窗口。

Android 临时 x86_64 模拟器使用 API 34 Google APIs UE1A.230829.050/12077443 和 API 37 Google Play 16K CP21.260330.005/15181570。调试 APK 与测试 APK 的 SHA-256 依次为 `1043ba3ef89f26f40624f090826bb84f6cdc9805a7bb90ccee5ca5fe13a2a09e` 和 `d43e300c4c0a4a379dd7fa802b16a5767324b0401a30ebd77deb0252413a1d0c`。在安装测试中用 `adb shell am instrument -w im.platform.client.test/im.platform.client.plugin.SurfaceChecks`。API 34 为 `ed25519=unavailable`、`result=PASS` 和 -1。正向独立 DEX 复验以 kotlinc 编译原 Wire、Preflight 和 Surface，使用 `SurfaceChecks.kt` 的检查正文。入口改为同步完成的 Kotlin continuation，测试资源由文件加载。D8 编译后通过 `app_process` 运行，要求 SDK 37 和 `ed25519=verified`。API 37 的同一对 APK 仍未完成整包测试。非流式安装成功后，系统的 SurfaceFlinger 在 RegionSamplingThread 中因图形缓冲区断言退出，仪器报告系统崩溃。进一步尝试关闭虚拟屏幕与调整 GLDMA 参数时系统服务也中断。独立 DEX 结果只证明本次端侧复验逻辑，不用于替代完整应用验证。

### 已遇到的问题

- 任务检查最初无法发现带命令前缀的验证入口，已改成可识别格式。TypeScript 首次编译发现集合推断过窄，显式标注后通过。第一次真实 HTTPS 测试错误假定系统根列表只含一个证书，后改为复用该次测试生成的公开 CA。生成目录导致架构检查失败，核对所有权、真实路径、Git 跟踪状态后仅清理本轮 Gradle 和 npm 产物，复验通过。
- Android 首次传参缺引号、测试向量未装入、中途依赖文件未齐均在最终构建修复。API 37 首次安装服务未就绪，随后遇系统重启、安装管道中断及软件渲染启动超时，诊断读取亦超时。未计入通过。
- 研究登记采用 prospective_resume，启动前读取没有完整轨迹。只读调查首次使用了无效角色及提前关联未启动运行，纠正后完成。Kotlin 写者状态查询遇事件锁后重试通过。未改写原始研究证据。

## 仍需处理

1. Windows 的独立 WebView2 创建、隔离和释放能否直接引用已锁定的 webview2-com 0.39.1、windows 0.62.2？现有间接锁定不授权直接引用。
2. Web 的受限来源怎样按次、按摘要提供包内资源和撤权？当前 HTTPS 获取返回需要宿主凭据的 JSON，签名 CSP 要求外部脚本来自自身来源。不能放宽 CSP、向来宾透露凭据或公开私有资源。
3. 如何在兼容旧端并保持 ACK 和资格的前提下提供历史 PLUGIN 版本和 fallback TEXT？当前 Sync v1 与 WSS v1 仅提供 TEXT。

以上受影响部分为 `BLOCKED_BY_ARCHITECTURE`，需 Human 决定并完成冻结验收。仍须在当前任务按端接入群会话入口、实际授权适配与隔离，证明纯 UI 的后端加载、执行、订阅、后台任务均为零，并按已声明矩阵取得真实截图审批。默认不执行脚本，不推断资格，不用预检结论代替整机验收。

本阶段按分支最终 SHA 在 `C:/Users/21441/.codex/visualizations/2026/12/18/01a286e8-2ed9-7971-9103-2a5f9a259615/host/release/` 查验 regular-<sha>.json、error-<sha>.json 和 integration-<sha>.json。常规独立审查、另一新审查人的错误专项均通过后才推送，核对候选 push、PR、受保护合入、实际 main 的适用作业与步骤及主目录安全同步。缺失时先完成缺失环节。

## 本机复验脚本摘要

- `real.py` SHA-256 `90560a1d1cd7bd01629bb8892548bfe7114a510c249bc0a7ad3e572de635ea45`
- `real.cjs` SHA-256 `425517378b40160314fd42fdf750b53968b859398f1ec358e99884e92ec0857c`
- `edge.py` SHA-256 `5828145f6149032c5498141768d5dadb05e716985f17eb44ad0aeeea3d298a99`
- `device-dex.py` SHA-256 `58f53f02ebbab858052e919cf08580172f3d3f00b54695bbe5f20c88c91bc58b`
- `apk37-screen-off.py` SHA-256 `789dafff81d5626932ef9361fc9fc4dfb46205ac8706f33c9007321035659ba6`
