# Web 和 Windows Chat 本地验证

在已附加的 `H:/.codex/worktrees/u/IM-platform`，分支 `task/LOOP1-PLUGIN-FIX-001`，/root/client_mapping 从干净的 `df3399d4d4a93dd57b28330f8eaade337776b5a7` 提交到 `c3e502b1e337deb83db1fb2ce138b7512dc5ff1b`。主目录 `H:/IM-platform` 最后已接受同步点仍为 `9bf6e7b2302c030b6bb7c77d72ac22abba92525e`。本切片未推送、未同步。

## 职责和验证边界

- 共享 plugin-sdk 在原验签逻辑核对 2.1 与 2.2 的声明、角色、配对和字节，只把获准 UI 资源交给现有隔离视图。客户端不执行 Wasm。群配置和消息实例各自取证，未选择群视图或本地选择默认不影响某条消息的独立授权。
- 可信宿主只从当前群在线、可见、已提交行的消息详情取得历史引用并核对原文，再读取当前投票。匹配原群、消息、版本、renderer 和完整配对。原引用本身无权开票。加载前、确认前和状态刷新时均再次读取。Web 使用原隔离站点、消息专属 loads 和原 DELETE。Desktop 复用独立 WebView2 与 native_https。每次切换先关闭上一视图。
- 选择和确认在宿主处理，来宾收不到选票或凭据。首次确认后保留请求号和选项，传输失败、503、回执损坏会关闭视图并保留原文。重新打开详情看到 NONE 不能证明未提交，只能显式重试原票。冲突不允许换票。GET 确认本人受理、计票或失败，绝不从计数推断个人状态。待核对记录只在内存中，同端点、用户、Session 和 epoch 刷新令牌可续用，结束会话后清除。没有引入跨进程存储。
- 三端英语、简体中文和日语资源共九份。Android 本次仅改文案。未改公共契约、旧消息读写、ACK、游标、服务端、原生权限或依赖。

## 本地复测

以下最终运行均退出 0。Windows 设置 PYTHONDONTWRITEBYTECODE=1 和 PYTHONUTF8=1。所有 npm、编译与测试产物放在仓库外。架构测试有一个平台跳过，未计入通过。

| 命令 | 结果 |
| --- | --- |
| `python -Xutf8 -B tests/clients/group/verify.py` | 编译 Web、Desktop 与共享逻辑。正反签名、独立授权、过期绑定、只读、选择确认、503 原请求重试、损坏回执、409、失权、未知错误和跨会话隔离通过。 |
| `python -Xutf8 -B tests/clients/web/verify.py` | 锁定依赖构建、客户端架构、历史、离线、切换账号、鉴权、外观、异常传播通过。 |
| `python -Xutf8 -B tests/clients/i18n/verify.py` | 键与占位符一致，含回退负例。 |
| `python -Xutf8 -B tests/clients/gui/native.py desktop` | 共享协议和 Desktop npm 构建、真实 SQLx 及受控 HTTPS/WSS 的分页、回滚、重连、证书拒绝通过。 |
| `node tests/clients/errors/desktop_render.mjs` 与 `python -Xutf8 -B tests/clients/gui/native.py rust check --offline --locked` | Desktop 渲染错误回归与 Rust 检查通过。 |
| `python -Xutf8 -B tools/verify_frozen_architecture.py` 与 `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 冻结校验通过，全部职责检查无违规。 |
| `python -Xutf8 -B -m unittest discover -s tests/architecture` | 共 104 项，Windows 跳过 POSIX 符号链接 1 项。保留既有 maxsplit 弃用警告。 |
| `git diff --check`、`git diff --cached --check`、`pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Development` | 提交前通过。 |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 起点与产品提交的干净树恢复通过，任务 active。 |

受控 Windows 原生验证在系统临时目录按原路径放入 clients/shared、clients/desktop、tools/verify_client_sync.py、tests/clients/gui/native.py、tests/clients/errors 以及 tests/clients/sync 下 shared.mjs、desktop.mjs、tls_fixture.py。跳过 node_modules、dist、target 和 gen，运行上表三条原生命令，CARGO_NET_OFFLINE=true，结束后释放临时目录。首轮 staging 漏带 stream_cleanup.mjs，补齐现有测试输入后重跑。早期 TypeScript Set 推断过窄导致构建失败，明确字符串类型后重新编译并重跑。

另在临时目录使用 Web 锁定构建的 shared/plugin-sdk/src/preflight.js，将 `tests/e2e/fixture_tls.py` 的 `packages()` 逐份按原 requestId、pluginId、version 和 packageHash 传给 WEB 与 DESKTOP 预检。2.1 选择 PUBLIC 和 conversation_surface，2.2 选择 TEST 和 message_renderer。声明式、纯自定义、Echo、Poll 与 Poll 1.0.1 共 10 次通过。摘要与[真实样包记录](fixtures.md)相同，所有交付给来宾的文件均位于 ui/。此项只验证真实字节预检。

## 真实 GUI 交接

在 Go 和 Java 各自的真实群内发送 `/poll 午餐`，对回复 `午餐 · 米饭 / 面条` 打开“消息详情”。检查原文保留，固定区域切为“消息投票”，选项被选中后出现“确认投票”。操作必须使用真实鼠标、触摸或键盘。观察“已受理，等待计票”与“你的投票已计入”，若受理时间过短可对照服务端记录。刷新周期 10 秒。点击“返回群视图”或收起详情恢复群面板。撤权、停用或升级后确认旧引用保留而互动消失。Web 与 Desktop 可核对 `.group-surface` 上的 data-slot、data-reason、data-revision、data-version，宿主选项在 `.poll-panel`，失败在原消息的 `.poll-fallback`。

仍需 Android 产品及模拟器实测、Java 等价实现、双 profile 联调、真实三端截图和独立 Architect 结论。最终候选同提交常规与错误专项均待独立审查，尚无产品托管 CI、受保护集成和主线同步。S4 OPEN。写权交回 /root。

# Android Chat 本地验证

/root/android_mapping 在同一已附加工作树和分支从干净的 `9caace1f6194c6cb4b4555f1bbbd084d63e3d401` 提交到 `843698fd6b1ab41eb3c13ac09edf9815ed2770e4`。日期 2026-12-21。此处记录客户端实现、原生构建和临时模拟器预检。实际两套后端驱动的 Chat 触摸、呈现、投票和截图仍待验收。未推送、未同步。已同步主线仍是 `9bf6e7b2302c030b6bb7c77d72ac22abba92525e`。研究运行 `R-FIX-Android-01a29629`，父运行 `R-FIX-01a29629`。

## Android 职责和故障处置

- Kotlin 复用本机 Ed25519、签名 CSP、完整清单、逐文件哈希及只给受限 WebView 的 UI 资源集合。2.1 业务包可使用会话区。2.2 按实际声明单独授权会话区和消息区。业务包必须有同版后端及渲染器。校验 Wasm v1 文件和段边界后不交给视图，不引入 Android Wasm 执行。设备无验签能力时拒载。
- 真实入口为 Chat 中 SENT 行的“消息详情”。沿用原文、序号和引用检查。群内插件引用触发独立 Poll 读取，复核身份、用途、版本、渲染器、包摘要、实例修订和选项。先关闭群视图再加载消息视图，原有个人默认选择保留。预检后、确认前和每十秒复核当前授权。使用单独受限的 Poll JSON 解析模式。普通消息、WSS、ACK、Sync、本地历史和游标未改。
- 可信 Compose 显示问题、选项、汇总和确认。来宾只有原有的加载结果通道。投票与复核复用 HTTPS 原会话。超时、传输失败、503、无效回执或未能核实进度时，关闭交互并保留原文。按消息在内存中保留已提交请求号和选项。重读 NONE 只允许显式重试原请求。409 禁止换票，个人状态仅来自授权 GET。刷新凭据只在同端点、账号、Session 和 epoch 下保留未核实请求。关闭会话释放请求身份。失权、换版、切页或网络切换撤销绑定。受控协议错误和传输故障保留明确失败，未知异常继续传播。
- 仅增加测试资产和仪器测试。没有更换网络栈、原生权限、WebView 通道或三语言资源。普通消息和私聊详情不发投票请求。

## 本机命令及结果

以下最终运行均退出 0。Windows 进程设置 PYTHONDONTWRITEBYTECODE=1、PYTHONUTF8=1。归档根目录为 `C:/Users/21441/.codex/visualizations/2026/12/21/01a29629-dc0a-78e0-a43a-40d967360b84`。

| 命令 | 本地结果 |
| --- | --- |
| `python -Xutf8 -B tools/verify_frozen_architecture.py` 与 `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 恢复起点干净。产品提交后再次执行 Acceptance，任务仍在 active。未提交时 Development 通过。 |
| `python -Xutf8 -B ci/check_architecture.py --scope all --json`、`python -Xutf8 -B -m unittest discover -s tests/architecture`、`python -Xutf8 -B -m unittest discover -s tests/contract/group` | 无架构违规。104 项架构测试在 Windows 跳过 1 项，跳过未计通过。群契约 55 项通过。 |
| `node contracts/plugin-api/verify-registry.mjs` 和 `pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` | 2.0、2.1、2.2 及 HTTP 兼容检查通过。 |
| `python -Xutf8 -B tests/clients/i18n/verify.py` 和 `python -Xutf8 -B tests/clients/group/verify.py` | 语言包、宿主、绑定和既有 Web、Desktop、Android 网络限制测试通过。 |
| `python -Xutf8 -B tests/clients/gui/native.py gradle -PimSendInstrumentation=im.platform.client.plugin.SurfaceRuntimeInstrumentation assembleDebug assembleDebugAndroidTest --offline` | 使用现有 Gradle 8.9 和 JDK 17，最终 63 个任务，46 秒。既有 StorageInstrumentation 和 ReadOriginChecks 警告保留。测试包三份契约资产与输入相同。 |
| `adb shell am instrument -w -e mode verifier -e samples fix im.platform.client.test/im.platform.client.plugin.SurfaceRuntimeInstrumentation` | API 37、480 × 800、213 dpi、WebView 145.0.7632.218。专属设备与私有 ADB。仪器 PASS，ed25519=verified，返回码 -1。安装后校对两 APK 原字节。5 个输入包摘要均与[样包证据](fixtures.md)相同。 |

构建在系统临时目录按原路径放置 clients/mobile 下 Git 源文件、两份 Registry 和一份群呈现向量以及 tests/clients/gui/native.py，结束后仅归档结果。已核对 12 个提交文件与最终输入清单。最终应用和测试 APK 在 `android-build-2/apk`，SHA-256 分别为 `005680f9dd0b7e042f342647671729e2cf08913cba4eed07f560043260aa1a45`、`a63a2da4614fdee19e735f5d0cc9c6b9f70439f9e218ea499ec1b6a3dd805d65`。输入清单 `android-build-2/inputs.txt` 摘要 `b8652606e423f6ed199ef7fbe41efb2e4f71751565b7cdfc495468ab59a7760b`。仪器记录 `android-build-2/verifier-2/evidence/result.json` 摘要 `dfaba6572279b4027a5fad1abb65f8ef094a3ece17d20585ede5e51c97c7929b`。

沿用 [UI 临时设备驱动](../../LOOP1-PLUGIN-UI-001/host/gui/mobile/driver/mobile_capture_cause.py) 的 device()。使用既有 WABT 和测试键执行 fixture_tls.packages()，将五份请求的 JSON 放入专属调试安装的私有 files/fix-samples.json。仅验证模式加 samples=fix 时读取并删除本文件。比对预检摘要及拒绝后端资源交付。投票状态机另用受控响应验证原身份、消息不匹配、修订变化、无权投票、503、丢失响应、损坏回执、409 以及只读和计票状态。没有使用真实账号投票或真实后端作为本次仪器的响应来源。

首次仅跑 verifier，仪器通过后外层临时目录清理遇 emulator.log 被占用，整条命令退出 1。设备和专属 ADB 已停，残留输出确认后移至 android-build-1/verifier-1/runner-output。最终日志直接写入会话外部目录，设备和 ADB 正常关闭。最终设备安装前已有 surfaceflinger 和 SystemUI 崩溃记录，实测窗口无新增崩溃，系统进程号稳定。

## 后续双后端 GUI

使用真实 Chat 打开对应群并观察 GroupPanel 群修订。选择声明式、纯自定义、Echo 视图，发送 `/echo Hello`。发送 `/poll 午餐` 后，滚动至回复 `午餐 · 米饭 / 面条` 所在消息，点该行的“消息详情”。HistoryDialog 保留原文和引用，MessagePoll 在受限预览外显示两项。真实点击某项，截取选中状态，再点“确认投票”。用授权 GET 和服务端计数对应受理与计票。检查“返回群视图”、群默认选择、同意撤销、换版、离线和历史回退。仪器观察 vm.panel、vm.detail、vm.poll 和 guest.active。Dialog 拥有独立窗口，操作与采集须定位当前弹窗，不能只遍历 Activity 的根视图。原在线 UI-001 仪器场景保持原用途，正式 FIX 采集还需适配共享驱动。

写权交回 /root。Java、真实 GUI 与双后端协议、Architect 确认、最终同提交常规及专项审查、托管 CI、集成和同步均待办。S4 OPEN。
