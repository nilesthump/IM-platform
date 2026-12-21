# LOOP1-PLUGIN-FIX-001 实际 Chat 运行记录

## Web

2026-12-21，/root/host_readiness 在 `task/LOOP1-PLUGIN-FIX-001` 的已分配工作树 `H:/.codex/worktrees/u/IM-platform` 验证 Edge。产品为 Web 和共享层 `c3e502b1e337deb83db1fb2ce138b7512dc5ff1b`、Go `1fba3655f375b27762d13a6c11f8bd1f611f194a` 与 Java `a6d2feccde42564e0fe6a7a846a09423c6741df6`。本次只改测试和记录。两后端采用同一组[签名输入](fixtures.md)。每次从干净提交构建，完成后再次核对源码状态与构建哈希。

### 复现

Windows 11 26200，Edge 159.0.4402.55 无头模式，1440 × 940，设备缩放 1。使用 Python 3.13.14、cryptography、Node 24.16.0、npm、现有 Playwright、WABT 和 Docker Compose。在仓库根执行以下命令。$D 为会话工作目录，输出子目录必须未使用。首轮使用 web-01 和 --profile both，复跑如下。

```powershell
$D = 'C:/Users/21441/.codex/visualizations/2026/12/21/01a29629-dc0a-78e0-a43a-40d967360b84'
$env:PATH = "$D/wabt/node_modules/.bin;$env:PATH"
python -Xutf8 -B tests/clients/web/poll_tls.py "$D/web-02"
```

脚本沿用锁定构建输出、临时 Caddy 证书与独立渲染站点。先验证本轮证书链和域名，以及不可信链、错误主机名必须失败。Edge 只使用这两个站点的本次证书公钥固定值。每个 profile 单独建项目、群及受控测试账号。A 为新注册的 Rowan，Alice 为一次性夹具，画面上的公开昵称、用户名和标识只属于该项目。登录数据从标准输入传给驱动，未归档口令、令牌或私有日志。退出时逐项检查并清理项目容器和卷。

### 运行与失败

- 第一轮使用 `8d4033ba2c68f3086aeabec230823dd3071280bc`。命令退出 1，耗时 187.215 秒。保留 [Go 17 帧](../gui/web/8d4033ba2c68f3086aeabec230823dd3071280bc/go/browser.json)和[后端记录](../gui/web/8d4033ba2c68f3086aeabec230823dd3071280bc/go/verified.json)。Java 在登录后 32 秒内未进入 Online。[断开原图](../gui/web/8d4033ba2c68f3086aeabec230823dd3071280bc/java/diagnostic.png) 的 SHA-256 为 `211056ade58a7d7e2ed6f1fbeb82162668d5962b9576772a63bc0aab6cb298e4`。原测试按随机端口发布 HTTPS，但临时 Java 配置沿用了 8443。Gateway 对浏览器 WSS 按 publicOrigin 校验。第二轮仅将临时 Java 配置指向本项目实际 HTTPS 地址，保留 Gateway 代码、Origin 头和 TLS 校验。未改旧断言。
- 第二轮使用 `e96265406030888003de08a3f263d436c2278ed2`，退出 0，耗时 236.175 秒，两个 profile 均为 17 帧。两轮 Web 构建 SHA-256 均为 `5c1ba4d54e1456e981e073dde05d807dbfd01e52d4107dfb25ab2251215a706e`。原图按以下清单读取，后端记录保留原始 Windows 换行。Recorder `R-FIX-HOST-WEB-01a29629` 的事件 52–53 和 80–81 对应两次命令。

| 后端 | 逐帧文件名、哈希、主题及观察 | 运行收据及 SHA-256 |
| --- | --- | --- |
| Go | [browser.json](../gui/web/e96265406030888003de08a3f263d436c2278ed2/go/browser.json) | [verified.json](../gui/web/e96265406030888003de08a3f263d436c2278ed2/go/verified.json) · `3a642946776e31937d09c4b87fde81009fc9d3535ca153a22e72c7e748583101` |
| Java | [browser.json](../gui/web/e96265406030888003de08a3f263d436c2278ed2/java/browser.json) | [verified.json](../gui/web/e96265406030888003de08a3f263d436c2278ed2/java/verified.json) · `d0264b87c22c72be4c7883042e2240f9ec46b29fd9120c848d6872ab7c97d443` |

### 操作与观察点

1. A 登录后从 Chat 会话列表打开受控群。帧 01–06 从修订 0 未选择开始，群主依次选择声明式与自定义，修订为 1 和 2。A 切换默认、跟随。仅撤回 A 的自定义 PUBLIC 资格，确认视图移除后恢复。发送 `Morning walk.` 等待确认，此时两种业务插件尚未安装。
2. 帧 07–08 由群主在原群安装 Echo 和 Poll，选择 Echo 使群修订为 3。A 在输入区发送 `/echo Hello`，只收到一次 `Echo: Hello`。发送 `/poll 午餐` 后按原文本 `午餐 · 米饭 / 面条` 定位实时第 5 条消息。没有补历史。
3. 帧 09–11 从该条消息打开详情，见原版标识和 renderer 哈希。用 Edge 真实点击宿主选项“面条”，核对选票和尝试仍为零。单独点击 Confirm vote，观察一次 POST 200。A 显示已计票，群主读到 [0,1] 和自身未投票。每个项目仅一次 accepted，私有记录与同事件 Action 一致。
4. 帧 12–13 仅撤回 A 对 Poll 1.0.0 的 TEST 同意，保留 PUBLIC。观察详情 403、投票区退回群 Echo、原文仍可读。恢复同意，关闭后重新打开详情，保留已计票状态。帧 14–16 从设置切换 Cold AI 中文 14px 紧凑、Warm Creative 日文 20px 宽松和英文 16px 舒适，返回 Chat 再打开详情。其余早期帧为 Cold AI 英文 16px 舒适。消息列表滚至底部，大字号下较早的内容须滚动阅读。
5. 帧 17 把 Poll 升级至 1.0.1，实例修订变为 2，群修订仍为 3。旧交互失效，原版本、渲染器和回退文本保持。最后退出并检查浏览器仅保留批准的外观与语言键。每端各记录 28 次绑定和释放响应、48 次独立站点资源响应。检查单个 iframe 的 sandbox、credentialless、CSP、无引用来源，来宾请求不携带宿主授权或 Cookie。未观测到页面异常或非预期响应。观察范围限 Edge 暴露的事件。

### 纯 UI 与业务对照

`verified.json` 内 packages 记录插件、版本、用途和摘要。steps 记录各步骤群修订、实例版本和修订、六项持久观察。消息面板显示的修订属于 Poll 实例。实例活动与群选择分别核对。

- 纯 UI 时间窗始于登记前，止于仅两纯 UI 安装、真实展示、撤权恢复及第 1 条消息入库后。PostgreSQL 在消息提交后观察到两次不同时间的源扫描。对实际消息、Outbox、事件源、已启用实例和同版制品做连接，保留两条纯 UI 实例，符合 BUSINESS 的候选数为 0。Go 的 `core/wasm_dispatch.go` 与 Java 的 `core/im/WasmDispatch.java` 都在建立调度任务之前按该类型筛选，其他谓词只会减少候选。两端生命周期准备也先区分业务与纯 UI。
- 独立 Plugin Host 的执行和加载均需先收到 Core 的 HTTP run 再成功领取。观察同一容器和进程的 Linux TCP 累计量。登记前和窗口结束时两端均无已建立连接，主动和被动建立计数均保持 1，收发段数均保持 10。由此窗口内无新增调用、加载或执行。两纯 UI 的后台调度上界及订阅计数也为 0。业务正对照使用同一观察器，实际候选变为 Echo 和 Poll 两个，主动和被动建立计数均升至 3，Go 收发段变为 34/38，Java 为 51/55。流量只用来验证窗口边界，业务执行数取自实际执行结果。
- 最终两端 Echo 各 3 次成功执行、1 条 Action、无存储，Poll 各 3 次成功执行、2 条 Action、1 份私有记录，均无在途领取。两纯 UI 的后台制品、订阅、领取、执行结果、Action 和存储均为 0。业务正例在所有客户端验证后还须重跑完整 parity。

### 验证和后续

`node --check tests/clients/web/poll_browser.mjs`、`python -Xutf8 -B tests/e2e/test_parity_failures.py`（4 项）、`python -Xutf8 -B ci/check_architecture.py --scope all --json` 和 `python -Xutf8 -B -m unittest discover -s tests/architecture` 均退出 0。架构零违规，104 项测试中 103 项通过，Windows 平台跳过 1 项。已核对 52 张原图的大小、字节哈希，以及三份成功记录的各阶段配置和样包一致性。旧证据未改。

尚待两端原生实测、三端独立 Architect 审批、最终提交常规独立审查和错误专项、托管 CI、受保护合入及实际主线安全同步。当前 S4 OPEN。

## Windows Tauri

2026-12-21，/root/desktop_driver 在分支 `task/LOOP1-PLUGIN-FIX-001` 的指定工作树 `H:/.codex/worktrees/u/IM-platform` 采集。干净提交 `0921af560126631e0d2a2b1c108fa45365c21b64` 构建，两个 profile 的最终采集均在干净提交 `37491d112e48659b942cd435b4dbeeca0dbd418a`。两者之间仅修正本轮取证驱动，已核对 clients/desktop、clients/shared、后端及共用运行器无差异。产品来源同前述 Web 记录。未改产品或公共契约。

Windows 11 26200，x86_64-pc-windows-msvc，Tauri release、WebView2 159.0.4402.72、Python 3.13.14。使用 UI-001 的 [打包脚本](../../LOOP1-PLUGIN-UI-001/host/gui/desktop/driver/package_desktop.py)、[窗口驱动](../../LOOP1-PLUGIN-UI-001/host/gui/desktop/driver/desktop_window.ps1) 与 [TLS 转发器](../../LOOP1-PLUGIN-UI-001/host/gui/desktop/driver/devhost.ps1)。包仅替换隔离应用标识和编译资产中的 localhost 测试端口。原资产和隔离资产哈希在每份清单 build 中，EXE SHA-256 均为 `e16ebfe4245631569fb74a0be012c0be47f8b3a69f74c53ab6935ba713561abb`。未安装证书，localhost 已有系统开发证书的私钥留在提供程序中。每轮验证临时 Caddy CA、主机名和对应 Gateway 身份，错误域名和不可信链均拒绝。真实 WSS 使用原生 Tauri 来源。

### 复现与边界

用上文会话目录 $D 和已有工具链，在干净的 37491d11 仓库根运行。首次打包时 clients/desktop 的 node_modules、dist 和 src-tauri/gen 均不存在。下列指令按单个 profile 复现，采集目录必须新建。打包步骤对应本轮 Recorder 的事件 21，退出 0，64.852 秒，保留已有 STATIC_VCRUNTIME 弃用提示。

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
$env:CARGO_NET_OFFLINE='true'
$env:PATH="$D/wabt/node_modules/.bin;$env:PATH"
$W="$D/windows"
$Old='spec/progress/evidence/LOOP1-PLUGIN-UI-001/host/gui/desktop/driver'
$New='spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/desktop/driver'
npm.cmd --prefix clients/desktop ci --ignore-scripts --no-audit --no-fund
python -Xutf8 -B "$Old/package_desktop.py" "$W/build-1"
python -Xutf8 -B "$New/poll_desktop.py" go "$W/build-1" "$W/go-3"
```

[本轮驱动](../gui/desktop/driver/poll_desktop.py) 以 [UI Automation](../gui/desktop/driver/poll_controls.ps1) 操作受控窗口。只从验证过的专用 EXE 的进程和标题匹配的句柄采集原生 PrintWindow 图像，实测外框 1942 × 1273。语言 en。登录数据通过标准输入交付。画面中的 Rowan 和 Alice 及公开标识只属于各轮临时群。每轮专用项目退出时核验容器及卷已释放。已退出登录、核验测试凭据槽未占用，等待来宾数据目录归零。复用同一 EXE 前只清理本轮创建的两个随机专属目录，目录名见 build.identifier，分别位于 APPDATA 与 LOCALAPPDATA 下。确认路径、创建时间和归属，拒绝重解析点和既有目录。Java 的采集命令为 `python -Xutf8 -B "$New/poll_desktop.py" java "$W/build-1" "$W/java-2"`。临时构建文件已逐一核验并移出工作树。

### 运行结果与失败迭代

研究运行 `R-FIX-Desktop-01a29629`。表内序号是结束事件。每次均按相同参数形式运行，最后的输出子目录对应轮次。失败时驱动立即停止，已采集的 14 帧保留原图和 SHA-256。

| 轮次 | 事件 | 秒 | 退出 | 记录 |
| --- | --- | ---: | ---: | --- |
| go-1 | 27 | 100.232 | 1 | [5 帧](../gui/desktop/failed/go-1/failure.json)。0921af56 写入后立即读草稿不匹配。453cbde4 改成 5 秒内等待读回同一内容，之后才调用 Send。 |
| go-2 | 37 | 16.166 | 1 | [未启动客户端](../gui/desktop/failed/go-2/failure.json)。453cbde4 首次 Gateway 健康探测收到 TLSV1_ALERT_INTERNAL_ERROR。37491d11 沿用 UI-001 首探测前等 4 秒，不吞握手失败。 |
| go-3 | 49 | 186.736 | 0 | [17 帧与清单](../gui/desktop/37491d112e48659b942cd435b4dbeeca0dbd418a/go/verified.json) SHA-256 `c35e0d670070b44f87be9a06d0f9f24543324d2e5d04f293c9d764f893bdb92a` |
| java-1 | 58 | 151.067 | 1 | [9 帧](../gui/desktop/failed/java-1/failure.json)。已选择、尚未确认，20 秒内未核实预期的 5 次成功执行。临时项目释放前未记录逐实例结果，原因未确认。 |
| java-2 | 69 | 224.177 | 0 | [17 帧与清单](../gui/desktop/37491d112e48659b942cd435b4dbeeca0dbd418a/java/verified.json) SHA-256 `77b53316262ad1c6badd1e29c764a4a1cab01308b7d4837eb683c87fc930d722`。沿用原 SHA、EXE、超时、全部断言，换新临时项目重跑。 |

另一次查看研究事件时把 JSONL 当作单个 JSON 文档解析，事件 42 退出 1。改为逐行只读解析后恢复。未修改原始记录。

### 按帧核对

1. 01–06 打开 Chat，进入受控群。先看无选择和声明式 Field notes，再看自定义 Trail journal，切换 Default view 后 Follow group，撤回并恢复自定义 PUBLIC 资格。恢复后发 `Morning walk.`。空状态、声明式、默认和无权状态均无来宾。自定义包先检查未暴露宿主桥接、可见私有存储和 Cookie，再校验签名样式与图片。每端在 17 帧中观察到 10 个不同的来宾目录，每次至多一个可见独立控件。转到 Settings 或登出后检查目录清空。
2. 07–08 安装业务样包，群修订至 3。发送 `/echo Hello`，只收一条 `Echo: Hello`。发送 `/poll 午餐` 后，第 5 行为 PLUGIN 文本投影 `午餐 · 米饭 / 面条`。09–11 点击第 5 行 Message details，核对原版和 renderer 哈希，消息面板为 Poll 实例修订 1。点击“面条”后观察到勾选与 Confirm vote，确认前选票和尝试均为 0。单独点击确认后两项不可再次操作，画面显示本人已计票与 [0,1]，受控群主读到相同汇总且本人未投票。只出现一次 accepted，私有记录和 Action 收据对应同一票。
3. 12–13 撤回 Poll 1.0.0 的 TEST 同意，消息面板还原群 Echo，原文与原版引用仍可读。恢复后收起再打开详情，仍计一票。14–16 进入设置调整字号和间距，每次返回 Chat 再开详情。01–13 为 Cold AI 16/1，14 为 Cold AI 14/0.8，15 为 Warm Creative 22/1.2，16–17 为 Warm Creative 16/1。历史列表滚至底部，最大字号时需要向上滚动查看消息气泡。17 升级至 1.0.1，实例修订 2，群修订仍为 3，已移除互动控件，旧引用仍指向 1.0.0。
4. 两份收据的 packages、steps 每步群及实例修订、执行计数与 Web 成功记录逐项一致。两次独立源扫描后纯 UI 可调度数、订阅、加载与执行均为 0。两端 Plugin Host 的纯 UI 窗口收发段数保持 10/10，业务正对照分别为 34/38 与 51/55。Echo 各执行 3 次、1 项 Action，Poll 各执行 3 次、2 项 Action 和 1 份私有记录。已核对 48 帧原图的尺寸和文件哈希。

清理构建文件后 `python -Xutf8 -B ci/check_architecture.py --scope all --json` 和 `python -Xutf8 -B -m unittest discover -s tests/architecture` 退出 0，架构无违规，104 项中 103 项通过，Windows 跳过 1 项，保留 maxsplit 弃用提示。以上仅为本地实测。Android 双后端、三端独立 Architect 决定、最终候选双审、托管、集成与主线同步待办。

## Android

2026-12-21，/root/android_mapping 在同一分支和已分配工作树，以 Android 产品 `843698fd6b1ab41eb3c13ac09edf9815ed2770e4`、以上 Go 与 Java 产品、同一组[签名样包](fixtures.md)运行。构建及首批采集来自干净 `cc1704fe6d77f5e079739259879efafa293d528d`，收据字段修正后正式采集来自干净 `433c406c429760e20717a29a24cb67fcce05d350`，两次提交间 `clients/mobile` 无差异。未修改客户端产品、协议、共享场景或判定条件。

### 环境与复现

使用 Windows 11 26200、Python 3.13.14、cryptography、外部 WABT、Docker Compose 和 [native.py](../../../../../tests/clients/gui/native.py) 选择的 JDK 17、Gradle 8.9 与 H:/Android SDK。每次运行借用 [UI-001 设备管理](../../LOOP1-PLUGIN-UI-001/host/gui/mobile/driver/mobile_capture_cause.py) 新建 Pixel 5 模拟器。Android 17 API 37，镜像 `system-images;android-37.0;google_apis_playstore_ps16k;x86_64`，CP21.260330.005/15181570。三键导航，竖屏 480 × 800 px，213 dpi。SwiftShader，无快照。ADB 独占 5189，模拟器独占 5596、5597。只对临时设备反向转发 8443 至测试项目的动态 HTTPS/WSS 端口。应用内实际 Android System WebView 145.0.7632.218，见每份 manifest.webView。

在新建的 C 盘临时目录保留以下 Git 跟踪输入的相对路径，使用 `git ls-files` 与 `shutil.copyfile` 复制 `clients/mobile`、`tests/clients/gui/native.py`、`contracts/fixtures/group/presentation.json`、`contracts/fixtures/registry/surface-v2.1.json` 和 `contracts/fixtures/registry/poll-v2.2.json`。在临时目录执行以下命令，63 个 Gradle 任务成功，保留既有 Kotlin 警告。

```powershell
python -Xutf8 -B tests/clients/gui/native.py gradle -PimSendInstrumentation=im.platform.client.plugin.SurfaceRuntimeInstrumentation assembleDebug assembleDebugAndroidTest --offline
```

将 `clients/mobile/app/build/outputs/apk` 复制到新建外部目录 `$D/mobile-build-1/apk`。在其上一级写入 UTF-8 LF 的 `build.json`，结构见收据的 build。candidate 为构建源提交，seconds 为本次隔离构建耗时 48.636 秒，appSha256、testSha256 分别取实际 `debug/app-debug.apk` 和 `androidTest/debug/app-debug-androidTest.apk` 的 SHA-256。本轮四次有效安装共用同两份原始文件，分别为 `005680f9dd0b7e042f342647671729e2cf08913cba4eed07f560043260aa1a45` 与 `8e0e9930a24c8b7ea3d2984f4c309ab3bc3f2c45fea1c3a56b5ad3db87e21a0d`。安装后逐字节核对。临时构建目录已移除。

在干净仓库根执行。$D 沿用 Web 节中的会话目录，H:/Android 下的运行数据目录均按轮次独立创建，重现时另选未使用名称。每次结束核对 SHA-256 后只移走自己的测试输出并移除空目录。

```powershell
$env:PATH="$D/wabt/node_modules/.bin;$env:PATH"
$driver='spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/mobile/driver/mobile_capture.py'
python -Xutf8 -B $driver go "$D/mobile-build-1" "H:/Android/Chat37Fix-01a29629-go2/mobile-go-2"
python -Xutf8 -B $driver java "$D/mobile-build-1" "H:/Android/Chat37Fix-01a29629-java3/mobile-java-3"
```

[驱动](../gui/mobile/driver/mobile_capture.py) 等待设备时间进入临时证书有效期。受控 Rowan 账号和测试信任材料只经标准输入传入应用私有目录。仪器读取后移除输入，关闭时检查恢复信任并清理临时文件。每轮重建独立的群和账号，图片中的昵称与可见标识仅属于相应临时项目。驱动通过专用设备执行 `am instrument -w -e mode fix -e runId <本次随机标识> -e sourceSHA <当前提交> im.platform.client.test/im.platform.client.plugin.SurfaceRuntimeInstrumentation`。结束时检查应用登出、Compose 容器和卷释放、ADB 转发撤销、系统进程稳定与崩溃缓冲区前后一致，关闭本轮设备和 ADB 服务。

### 运行记录

研究运行 `R-FIX-AndroidCapture-01a29629`。表中秒数取命令结束事件，首轮包含隔离构建。各收据含本次驱动单独计时、安装依据与清单 SHA-256，清单逐帧保存原图哈希、设备、主题、语言、字号间距、操作、版本、消息与实例信息。未提交设备日志、口令、令牌或证书。

| 轮次 | 事件 | 秒 | 退出 | 收据与原图 | 收据 SHA-256 |
| --- | ---: | ---: | ---: | --- | --- |
| go-1 | 37 | 375.760 | 0 | [收据](../gui/mobile/cc1704fe6d77f5e079739259879efafa293d528d/go/verified.json) · [清单](../gui/mobile/cc1704fe6d77f5e079739259879efafa293d528d/go/captures/manifest.json) | `288c455911f5eb74a51cd1ef8f1d020ee156d59fef021ee7795d8bb4be1c306b` |
| java-1 | 43 | 7.457 | 1 | [失败](../gui/mobile/failed/java-1/failure.json)，无安装和截图 | `081fdecd0f443c977ffa93184e9c9bbc406b2b7a4bebf19925f6f19ec273ec5f` |
| java-2 | 59 | 345.526 | 0 | [收据](../gui/mobile/cc1704fe6d77f5e079739259879efafa293d528d/java/verified.json) · [清单](../gui/mobile/cc1704fe6d77f5e079739259879efafa293d528d/java/captures/manifest.json) | `250d0e88a1ad0111a17a8fa7c9b9ecc3573a6c4dbe60e9f5d4f413b1f74ae937` |
| go-2 | 71 | 313.269 | 0 | [正式收据](../gui/mobile/433c406c429760e20717a29a24cb67fcce05d350/go/verified.json) · [清单](../gui/mobile/433c406c429760e20717a29a24cb67fcce05d350/go/captures/manifest.json) | `ead3bf2890a2e7bc73fdf19429d001ba838c51c22c98e85979ea20ed38b9bcf8` |
| java-3 | 81 | 336.438 | 0 | [正式收据](../gui/mobile/433c406c429760e20717a29a24cb67fcce05d350/java/verified.json) · [清单](../gui/mobile/433c406c429760e20717a29a24cb67fcce05d350/java/captures/manifest.json) | `197c9974bcf1171819e016c92d7cd2c0bf8f1df35f5b393234561d537a25f61d` |

- go-1 和 java-1 的最后一项路径分别为 `$D/mobile-go-1` 和 `$D/mobile-java-1`。java-1 创建用户分区时 C 盘可用 5824.06 MB，模拟器需要 7372.80 MB。java-2 改用新建 `H:/Android/Chat37Fix-01a29629-java2/mobile-java-2`，其余条件不变。四次启动成功的设备在安装前均检查系统进程稳定。系统镜像冷启动时记录过 surfaceflinger、System UI 或 Nexus Launcher 退出，详见 preInstallCrashProcesses。安装后无新增记录，无客户端和 WebView 崩溃。
- 事件 26 在查看研究运行时错用未传入子进程的路径变量，退出 1。随后从正确会话目录读取。事件 58 在预检首轮收据时发现旧设备脚本使用 profile 表示硬件描述，合并时覆盖后端名称。go-1、java-2 的后端由命令及运行记录核实，原收据保持不变。go-1 与 java-3 的 WebView 启动初探测为空，安装前已等到实际服务稳定。正式驱动保留 deviceProfile 和 bootWebView，校验合并后 profile 与请求后端相同，重新执行了完整场景。

### 逐帧核对

1. 01–06 从 Chat 打开在线群，顶部依次出现修订 0 空白、修订 1 的 Field notes、修订 2 的 Trail journal、显式默认。跟随群后撤回 PUBLIC 资格，恢复后发送 `Morning walk.`。空白、声明式、默认和失权状态均无来宾。采用独立运行器两次活跃扫描、调度候选与 Plugin Host TCP 对照检查纯 UI，安装业务样包前收发段数保持 10/10，正式 Go、Java 的业务正对照分别为 32/36 和 53/55。
2. 07–08 群修订 3 的 Echo 置于消息区上方。输入 `/echo Hello` 后只收到一条 `Echo: Hello`，再发 `/poll 午餐`，第 5 条已提交消息显示原文“午餐 · 米饭 / 面条”。09 由该行 Message details 打开独立弹窗，群来宾已释放。原文、插件预览、宿主操作区和可滚动的原版引用分层展示。检查全部窗口中只有一个活跃 WebView，文档源隔离、仅暴露 ui/ 资源，网络、文件、内容、第三方 Cookie 和 DOM 存储均禁用。
3. 10–11 在宿主按钮边界内且在 WebView 外，注入两次实际触屏按下和抬起。先点“面条” (240,492)，看到勾选与确认按钮。服务端断言 5 次业务执行成功、投票尝试和票数均为 0 后，再点 Confirm vote (240,567)。仅 1 次 accepted，记录、私有键与 Action 收据对应同一票。本人已计票，米饭 0、面条 1，群主读到同一汇总且未投票。Echo 最终执行 3 次、1 项 Action，Poll 最终执行 3 次、2 项 Action 和 1 份私有记录。
4. 12 撤回 TEST 同意，13 恢复后关闭再开详情，仍计一票。01–13 为 Cold AI 16/1、英语。14–16 沿用仪器内真实外观和语言设置接口，关闭并重新从第 5 行打开弹窗，分别验证 Cold AI 14/0.8 中文、Warm Creative 22/1.2 日文、Warm Creative 16/1 英语。最大字号下需滚动查看下方引用。17 升级到 1.0.1，实例修订 2，群修订仍为 3。12、17 均观察到 Poll HTTP 403、旧来宾释放、无投票控件、群 Echo 恢复，原文、1.0.0 与旧 renderer 哈希可读。各补拍一张检查引用后的原图，引用已在屏内时无需滚动。每轮 17 个状态共 19 张原图。
5. 四轮完整采集的 packages 和 steps 与相应后端的正式 Web 与 Windows 收据逐项相同。四套清单与 76 张未编辑的 PNG 均核对 SHA-256。`python -Xutf8 -B ci/check_architecture.py --scope all --json` 和 `python -Xutf8 -B -m unittest discover -s tests/architecture` 均退出 0。架构无违规，104 项中通过 103，Windows 跳过 1 项 Linux/POSIX 符号链接测试，保留 maxsplit 弃用警告。以上仅为本地验证，独立 Architect 决定、最终候选双审、托管验证、集成及主线同步仍待完成。

## Web 补测 E1 投票回执损坏

2026-12-21 UTC，/root/host_readiness 在已分配工作树的 `task/LOOP1-PLUGIN-FIX-001` 上，从干净的测试提交 `78b648d5d4360a316613c8f9f1580f1f7ca1cd25` 构建。该提交包含 E1 产品修复 `a11717377e131d82e8052943eb7d92eb22b4233f`。沿用 Web 一节的 $D、PATH、PowerShell、隔离 TLS 项目及签名输入。Windows 11 26200、Edge 159.0.4402.55 无头模式、1440 × 940、设备缩放 1、Python 3.13.14 和 Node 24.16.0。

```powershell
python -Xutf8 -B tests/clients/web/poll_tls.py "$D/web-e1-01" --damage-receipt
```

首轮双后端退出 0，共 258.140 秒。两轮核对的同一 Web 构建哈希为 `833c2b8290cdb0df84d92085d489d012b697df0287cd9c0750af6c7becce3641`。两个项目分别验证 TLS 正反例，运行结束均确认容器和卷已移除。每组 18 张原图，保留原有 17 个状态，在 10 和 11 之间新增一张。所用昵称和账号来自一次性夹具。仅保存应用视口、浏览器清单及后端观察值，检查 JSON 无口令、令牌和请求凭据。全部 PNG 按清单复核尺寸与 SHA-256，清单本身按后端记录的 browserReceipt 复核。旧证据未覆盖。

| 后端 | 清单与原图 | 后端记录 SHA-256 |
| --- | --- | --- |
| Go | [清单](../gui/web/78b648d5d4360a316613c8f9f1580f1f7ca1cd25/go/browser.json) · [未确认](../gui/web/78b648d5d4360a316613c8f9f1580f1f7ca1cd25/go/10b-unconfirmed.png) · [重开](../gui/web/78b648d5d4360a316613c8f9f1580f1f7ca1cd25/go/11-counted.png) | [`f5d1581d37821e981edd1c77e500866319bfea854e81bd74950ecc84219a1761`](../gui/web/78b648d5d4360a316613c8f9f1580f1f7ca1cd25/go/verified.json) |
| Java | [清单](../gui/web/78b648d5d4360a316613c8f9f1580f1f7ca1cd25/java/browser.json) · [未确认](../gui/web/78b648d5d4360a316613c8f9f1580f1f7ca1cd25/java/10b-unconfirmed.png) · [重开](../gui/web/78b648d5d4360a316613c8f9f1580f1f7ca1cd25/java/11-counted.png) | [`59acca98e6979fd72dcb797d56ce50d0ebdf9b1c7991a182850b09716b99e8c9`](../gui/web/78b648d5d4360a316613c8f9f1580f1f7ca1cd25/java/verified.json) |

1. 共用运行器默认关闭故障。显式调用 `run(profile, target, damage_receipt=True)` 时，创建本轮专用群后、打开客户端前，向该项目 Caddy 的 localhost 站点加入一条规则，复用原 Gateway 上游与请求过滤。仅匹配本群完整的 `POST /v1/groups/{group}/messages/{uuid}/poll`，只在真实上游返回 200 后把响应改为无回执字段的 `{}`，保留 200、JSON 和 no-store。回读配置并记录规则哈希。GET、WSS、/loads、其他群及非 200 应答保持原路径。投票过程中不重载配置。
2. 10 先由宿主按钮选择面条，确认前后台均为零尝试、零票。实际点击确认后，Edge 校验唯一投票响应的完整路径、状态、类型、缓存头和响应体，消息号与第 5 条 PLUGIN 一致。10b 显示 `Vote unconfirmed` 且故障码为 `wire`，投票控件已移除，群 Echo 恢复，原文“午餐 · 米饭 / 面条”、1.0.0 和原渲染引用仍可见。11 由同一消息关闭再打开详情，显示 `Your vote was counted`，米饭 0、面条 1，不能再投。两轮均验证同一用户、群、消息和请求的唯一 accepted 尝试与选票、record_vote 动作及私有记录一致，独立群主 GET 得到 [0, 1]、本人未投。完成全部场景后仍只有一次尝试。
3. 两组签名输入和 11 步的群修订、实例及执行计数分别与 `e96265406030888003de08a3f263d436c2278ed2` 的正式 Web 记录一致。纯 UI 阶段 Plugin Host 收发段均保持 10/10，业务正对照 Go 为 34/38，Java 为 53/55。群修订最终为 3，Echo 执行 3 次、1 项动作，Poll 执行 3 次、2 项动作和 1 项私有记录。12–17 继续覆盖撤权、恢复、冷色中文 14px 紧凑、暖色日文 20px 宽松、暖色英文 16px 及升级至 1.0.1 修订 2。撤权和升级后仍单独校验 HTTP 403。最大字号下查看较早消息需要滚动。
4. `python -Xutf8 -B ci/check_architecture.py --scope all --json` 由 Python 子进程执行并解析，退出 0、零违规，含解析 2.231 秒。`python -Xutf8 -B -m unittest discover -s tests/architecture` 退出 0、23.512 秒，104 项通过 103、Windows 跳过 1 项，保留 maxsplit 弃用警告。此次实拍仅覆盖已提交后的回执字段损坏，未模拟网络超时。原生两端复测、最终双后端 parity、独立视觉审批、两项独立审查与托管验收待办。

## Windows 补测 E1 投票回执损坏

2026-12-21 UTC，/root/desktop_driver 在已分配的 `task/LOOP1-PLUGIN-FIX-001` 上，从干净提交 `ea62dc21f8955efb6ecf60054ceaeb38729d817f` 构建并采集。包含 E1 产品修复 `a11717377e131d82e8052943eb7d92eb22b4233f`。沿用上文 Windows Tauri 的 $D、$Old、$New、工具链和隔离步骤。Windows 11 26200、WebView2 159.0.4402.72、Python 3.13.14，窗口 1942 × 1273。构建退出 0，63.746 秒。Release EXE 的 SHA-256 为 `9255ead06dafbee6278040d988158a223355ec147354aaff7ea7e848f20984f8`。临时应用标识与 localhost 端口见各轮记录的 build 字段。构建后逐文件核验并移出 468 个本轮生成文件。

```powershell
$W="$D/windows-e1"
npm.cmd --prefix clients/desktop ci --ignore-scripts --no-audit --no-fund
python -Xutf8 -B "$Old/package_desktop.py" "$W/build-1"
python -Xutf8 -B "$New/poll_desktop.py" go "$W/build-1" "$W/go-1" --damage-receipt
python -Xutf8 -B "$New/poll_desktop.py" java "$W/build-1" "$W/java-1" --damage-receipt
```

每次均在登录前由共用运行器配置本群投票 POST 的成功回执替换，规则与 Web E1 相同。受控窗口通过 Windows UI Automation 操作，未在客户端注入脚本或拦截原生 HTTPS 响应。故障证据来自 Caddy 的配置回读、真实 UI、数据库和另一个账号的 GET。未模拟网络超时。原始 17 帧默认流程保留，只有传入开关时多拍 10b。每次退出后核对专用凭据槽、来宾目录、临时项目容器和卷，仅清理本轮两个受控应用目录。复跑只更换已使用的输出子目录和一次性项目，保持同一 EXE、断言、等待时限与原生传输。

研究运行 `R-FIX-Desktop-E1-01a29629`，表内序号是命令结束事件。

| 轮次 | 事件 | 秒 | 退出 | 原始记录 |
| --- | ---: | ---: | ---: | --- |
| go-1 | 23 | 207.030 | 0 | [18 帧与清单](../gui/desktop/ea62dc21f8955efb6ecf60054ceaeb38729d817f/go/verified.json) SHA-256 `46d8adae6109cc8457df98ae191576bba841434824bcc03a800c7948a8eb1de1` · [未确认](../gui/desktop/ea62dc21f8955efb6ecf60054ceaeb38729d817f/go/10b-unconfirmed.png) · [重开](../gui/desktop/ea62dc21f8955efb6ecf60054ceaeb38729d817f/go/11-counted.png) |
| java-1 | 27 | 167.197 | 1 | [9 帧与停止位置](../gui/desktop/ea62dc21f8955efb6ecf60054ceaeb38729d817f/failed/java-1/failure.json)。20 秒内未核实 5 次成功执行，项目释放前没有逐实例采样。 |
| java-2 | 39 | 154.146 | 1 | [9 帧及两次只读采样](../gui/desktop/ea62dc21f8955efb6ecf60054ceaeb38729d817f/failed/java-2/failure.json)。同一断言失败。 |
| java-3 | 51 | 219.779 | 0 | [18 帧与清单](../gui/desktop/ea62dc21f8955efb6ecf60054ceaeb38729d817f/java/verified.json) SHA-256 `9e60f99bd76c807d552e748c0f60570999d1e68edfc343450166a7d339b9c9ad` · [未确认](../gui/desktop/ea62dc21f8955efb6ecf60054ceaeb38729d817f/java/10b-unconfirmed.png) · [重开](../gui/desktop/ea62dc21f8955efb6ecf60054ceaeb38729d817f/java/11-counted.png) |

### Java 两次未完成执行

两次均在第 9 帧、已选择面条且尚未按确认时，`chat.action('selected')` 对 `effects(5, 0)` 的 20 秒断言失败。均未发起投票。第二和第三轮的外部观察命令启动原驱动，并按子进程号和 Compose 项目名限定本轮 PostgreSQL。第 9 帧出现约 2 秒后，只读核对含第 5 条 PLUGIN 的群。若再等 7 秒仍未出第 10 帧，再查一次并统计 Core 与 Plugin Host 各自最后 600 行中的固定错误类别。未保存原始日志。查询按实例关联 plugin_lifecycle、wasm_action_receipts 和 wasm_execution_results，执行结果按 outbox_events 的消息身份对应 messages.seq。采样记录的列为插件 ID、启用状态、有无领取、动作总数、按顺序列出的消息序号及执行结果。

第二轮两次均见 Echo 一条动作、领取未清、执行结果零条。Poll 的第 2 和第 4 条消息成功执行，无领取。Core 日志中 `Wasm delivery unconfirmed`、`IOException` 和 `ERROR` 各出现一次，Plugin Host 对应计数均为零。可定位到 Java Core 的 WasmDispatch.scan 中记录投递未确认的分支，具体抛错位置、异常详情及根因未核实。保留不确定领取，未人工清除或跳过检查。[第三轮样本](../gui/desktop/ea62dc21f8955efb6ecf60054ceaeb38729d817f/java/observations.json) 中，Echo 已成功执行第 2、3、4 条消息，Poll 成功执行第 2、4 条消息，均无在途领取。第三轮正常进到第 10 帧，未再触发失败时的异常类型和堆栈采集。两次失败仍是待核实的间歇性风险。

### 两组 E1 画面核验

1. 沿用 Windows Tauri 一节的 01–10 操作。实际选择面条，确认前两项均为零票，数据库无投票尝试。仅按一次 Confirm vote。10b 显示 Vote unconfirmed，宿主选项、确认和重试按钮均已移除，原文、1.0.0 与原始 renderer 哈希仍在。第 10、10b 和 11 帧各只有一个可见来宾，目录均不同，依次为 Poll、Echo、Poll。
2. 拍下 10b 后，查询唯一 accepted、选票、record_vote 收据和私有记录，另一个账号 GET 得到 [0,1] 和自身 NONE。关闭后从第 5 条原消息重开详情，11 显示 Your vote was counted，米饭 0、面条 1，两个选项都不可再投。完成 12–17 的撤权、恢复、两主题与字号间距极值、换版后仍仅一次尝试。各帧语言 en，Cold AI 16/1、14/0.8 和 Warm Creative 22/1.2、16/1 对应原 Windows 序号。大字号下查看历史需要滚动。
3. 两份正式记录的 packages 和 11 个 steps 与相应 E1 Web 及旧版正式 Windows 清单逐项一致。两纯 UI 的后端计数仍为零，最终 Echo 3 次执行与 1 项动作，Poll 3 次执行、2 项动作和 1 份私有记录。核对 36 张正式及 18 张失败原图的尺寸和 SHA-256，签名包和规则摘要保留于清单，旧记录未改。架构检查 `python -Xutf8 -B ci/check_architecture.py --scope all --json` 由 Python 子进程执行解析，退出 0、零违规。`python -Xutf8 -B -m unittest discover -s tests/architecture` 26.515 秒退出 0，104 项中 103 项通过，Windows 跳过 1 项，保留 maxsplit 弃用提示。

本次复测未变更产品，独立 Architect 对新画面的结论和最终候选双审均待办。Android、最终双后端 parity、托管、受保护集成和主线同步仍待完成。

首次暂存检查因新增只读采样摘要使用 CRLF 退出 1。仅将第 3 轮 observations.json 以 LF 归档，逐项比对 JSON 值一致。未改正式清单和图片。

## Android 补测 E1 投票回执损坏

2026-12-21 UTC，/root/android_mapping 从 `task/LOOP1-PLUGIN-FIX-001` 的干净提交 `43d3702480e95b4160353700c197e66bc482eefc` 构建、安装和采集，含 E1 产品修复 `a11717377e131d82e8052943eb7d92eb22b4233f`。测试驱动仅在收到 `--damage-receipt` 时启用补测。提交前以默认验证逻辑回读原正式 Go、Java 清单，均通过 19 帧和 SHA-256 核对，原图与清单未变。补测使用共用运行器的受控 Caddy 规则，仅在本临时群投票 POST 的上游已返回 200 后将回执替为 `{}`。未在客户端拦截请求或读取原始回包，未模拟网络超时。

### 复现与记录

沿用上文 Android 隔离构建及设备参数，$D 为同一会话目录。本次在 Windows 11 26200 使用 Python 3.13.14、Pixel 5 模拟器 API 37、480 × 800 px、213 dpi 和 Android System WebView 145.0.7632.218。隔离构建执行 `python -Xutf8 -B tests/clients/gui/native.py gradle -PimSendInstrumentation=im.platform.client.plugin.SurfaceRuntimeInstrumentation assembleDebug assembleDebugAndroidTest --offline`。研究运行 `R-FIX-AndroidE1Capture-01a29629` 的事件 13 退出 0，50.068 秒，63 项 Gradle 任务成功。按上文约定在 $M/build-1 保存两份 APK 和 build.json。应用与仪器 SHA-256 分别为 `c9e4d8460e16dd1737b0a7478c1ba4fe66a9054167604ed472e6eb73f9e9bb66` 和 `da956cb79946089ea4e4a1d2418647179222ce363be287159b36391453cb7457`。已核对安装字节，所有重跑使用同一构建，未改变时限、样包或断言。

```powershell
$M="$D/mobile-e1"
$env:PATH="$D/wabt/node_modules/.bin;$env:PATH"
$driver='spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/mobile/driver/mobile_capture.py'
python -Xutf8 -B $driver go "$M/build-1" "$M/go-3" --damage-receipt
python -Xutf8 -B $driver java "$M/build-1" "$M/java-3" --damage-receipt
```

每轮独立使用新的设备和临时项目。表中秒数来自命令结束事件。成功收据含 11 步的签名包及实例、群修订、执行计数和清单摘要，清单逐张记录尺寸与哈希。

| 轮次 | 事件 | 秒 | 退出 | 记录 |
| --- | ---: | ---: | ---: | --- |
| go-1 | 15 | 91.238 | 1 | [失败](../gui/mobile/43d3702480e95b4160353700c197e66bc482eefc/failed/go-1/failure.json)，导航配置退出 224，未安装 APK |
| go-2 | 17 | 69.638 | 1 | [失败](../gui/mobile/43d3702480e95b4160353700c197e66bc482eefc/failed/go-2/failure.json)，导航配置退出 20，未安装 APK |
| go-3 | 27 | 301.120 | 0 | [收据](../gui/mobile/43d3702480e95b4160353700c197e66bc482eefc/go/verified.json) SHA-256 `ae6b3facad0507abe7fc48a113390823982e6ac3ee3665b6a636851e5b9f3723` · [清单](../gui/mobile/43d3702480e95b4160353700c197e66bc482eefc/go/captures/manifest.json) · [未确认](../gui/mobile/43d3702480e95b4160353700c197e66bc482eefc/go/captures/10b-unconfirmed.png) · [重开](../gui/mobile/43d3702480e95b4160353700c197e66bc482eefc/go/captures/11-counted.png) |
| java-1 | 33 | 343.679 | 1 | [9 帧与分实例计数](../gui/mobile/43d3702480e95b4160353700c197e66bc482eefc/failed/java-1/failure.json)，确认前执行数未收敛 |
| java-2 | 41 | 346.247 | 1 | [9 帧与分实例计数](../gui/mobile/43d3702480e95b4160353700c197e66bc482eefc/failed/java-2/failure.json) · [首次采样](../gui/mobile/43d3702480e95b4160353700c197e66bc482eefc/failed/java-2/observations-1.json) · [再次采样](../gui/mobile/43d3702480e95b4160353700c197e66bc482eefc/failed/java-2/observations-2.json) |
| java-3 | 46 | 344.198 | 0 | [收据](../gui/mobile/43d3702480e95b4160353700c197e66bc482eefc/java/verified.json) SHA-256 `e5a11af1cbe06a9267a02476237f01439d54fa72355fa260727115764dcbcc3a` · [清单](../gui/mobile/43d3702480e95b4160353700c197e66bc482eefc/java/captures/manifest.json) · [未确认](../gui/mobile/43d3702480e95b4160353700c197e66bc482eefc/java/captures/10b-unconfirmed.png) · [重开](../gui/mobile/43d3702480e95b4160353700c197e66bc482eefc/java/captures/11-counted.png) |

go-1、go-2 分别以 `H:/Android/Chat37FixE1-01a29629-go1/go-1`、`H:/Android/Chat37FixE1-01a29629-go2/go-2` 为输出目录。两次均在冷启动配置三键导航时退出，未触发业务。核对 C 盘可用空间后把后续设备临时位置改到会话目录，专属设备和 H 盘临时目录已释放。设备在安装前观察到系统组件冷启动退出，安装后缓冲区无新增进程，未见应用及 WebView 崩溃。一次另行读取进度时 Recorder 报事件流被锁，退出 2。后续读取已恢复，原采集的起止事件和失败记录均保留。

java-1 和 java-2 均在第 9 帧后点选“面条”，等待 `selected` 的 5 次成功执行超过 20 秒，此时尚未按确认。项目释放前仅 Poll 有 2 次成功和 1 项动作，Echo 有 1 次领取、1 项动作、0 次执行。该现象与 Windows 对应采样一致，未清除领取。java-2 起由 Python 子进程按相同参数执行原驱动。若 `selected` 在 5 秒后仍未完成，则按本次子进程 PID 和 Compose 项目、服务标签限定本轮 Java Core 与 Plugin Host。各读取末尾 600 行，仅保存白名单类别计数与文件行号。再过 7 秒仍未完成时复查一次。java-2 两次均见 Core 的 `Wasm delivery unconfirmed`、`IOException`、`Corrupt Plugin Host response`、`ERROR` 各 1 次，`WasmDispatch.java` 第 201、223、282 行，Plugin Host 对应计数均为 0。第 282 行位于 Core 接到 Host HTTP 200 后对执行结果对象的结构校验。此处尚未发起用户投票，未触发 E1 回执替换。无法由这些统计确定具体不合规字段或根因，未保存原始日志、请求、响应正文、令牌或登录信息。java-3 正常完成 selected，未触发上述辅助采样。同版通过未排除前两轮观察到的间歇故障。

### 两组 E1 画面核验

1. 01–10 沿用 Android 原流程，点选“面条”后，服务端仍无投票尝试和选票。10 的宿主确认按钮仅触控一次。10b 显示 `Vote unconfirmed`，仪器记录 `schema` 和 `awaitingVote=true`。原文“午餐 · 米饭 / 面条”、1.0.0 和旧渲染引用可见。已检查 Poll 来宾释放，投票选项、确认与重试按钮均已移除，群 Echo 恢复到修订 3。
2. 保存 10b 后查得唯一 accepted，与同一票的 record_vote 和私有记录一致。群主读到 [0,1]，自身 NONE。关闭弹窗并从同一第 5 条消息打开详情，11 显示 `Your vote was counted`，米饭 0、面条 1，不可再次投票。完成撤权、恢复和升级后仍只有一次尝试。
3. 每轮正式记录 20 张原图，主题、语言、字号与间距沿用 Android 一节，10b 为 Cold AI 16/1 英语。两轮的 packages 和 11 个 steps 均与同后端的 Web、Windows E1 和原正式 Android 逐项一致。纯 UI 后端计数保持零。最终 Echo 3 次执行、1 项动作，Poll 3 次执行、2 项动作和 1 份私有记录。原图尺寸、SHA-256 与归档字节均已核对。`python -Xutf8 -B ci/check_architecture.py --scope all --json` 和 `python -Xutf8 -B -m unittest discover -s tests/architecture` 均退出 0，架构零违规。104 项中 103 项通过，Windows 跳过 1 项，保留 maxsplit 弃用提示。

本次仅更新 Android 仪器、驱动、证据和交接。独立 Architect 对 E1 画面的决定、最终双后端 parity、候选双审、托管、受保护集成与主线同步仍待完成。
