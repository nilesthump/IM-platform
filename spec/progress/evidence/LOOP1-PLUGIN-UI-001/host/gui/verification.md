# 群聊受限呈现的真实运行

任务 `LOOP1-PLUGIN-UI-001` 隶属 S4。基线为 [PR132](https://github.com/nilesthump/IM-platform/pull/132) 同步后的 `7cf5d32b08cf98c8a4bf899d8df3c8c1a8c9dd5c`，工作树 `H:/.codex/worktrees/u/IM-platform`，分支 `task/LOOP1-PLUGIN-UI-001`。范围仅覆盖 Chat 活动群新增区域、可见已提交消息的只读详情及相关状态。未改变的画面沿用既有验收。三端视觉决策分开记录。

## 共同条件

从仓库根按下列步骤运行。示例中 `$Q` 是仓库外专属空目录，`$G` 是 `spec/progress/evidence/LOOP1-PLUGIN-UI-001/host/gui`。各次运行必须使用新的输出目录。使用具备 Docker Compose、Python 3.12、cryptography、Node、npm 及本仓库原生工具链的测试机。保持 Python 断言开启。每轮单独启动项目，创建专属临时账号、密钥准入记录与会话，不复用真实数据和长期登录凭据。脚本保留在本候选，较早的端侧提交只标识相应产品来源。

- `tests/clients/group/surface_runtime.py` 和 `surface_fixture.mjs` 沿用公开测试向量。受控发布者在真实 Registry 2.1 提交三个无 BACKEND 文件的签名包并比对回执。SQL 仅布置已接受的授权状态和两条历史行。A 为 Rowan，有资格。B 为 Jamie，同群无取包资格。群主、发布者与审核者另行分配。群主使用既有 HTTPS PUT 选择确定版本。
- 初始群修订为 0。声明式 Field notes / Morning walk 为修订 1。经典脚本 Trail journal 为修订 2，执行前需要原始 CSS 和 BMP。它检查不可见宿主桥、Cookie 与存储内容，检查失败时抛错。用户显式默认后恢复跟随，随后仅撤销、恢复 A 的公开读取资格，群主快照仍为 2。加载不兼容模块样包的修订为 3，恢复经典入口后为 4。B 仍能阅读消息。各 `steps` 记载群主选择，受影响成员的本地结果另见截图和运行回执。
- 两条历史消息依次为旧 PLUGIN 的兼容文本 Field notes · 09:30 和普通消息 See you by the river.。Native 仅从可见消息请求原始引用，引用不触发历史版本执行。Web 只显示会话期间的实时消息。运行尾部检查三个包文件清单和实际读取，并确认该群执行结果、动作回执、尝试和插件 KV 均为零。后台订阅与调度的边界同时依赖既有执行入口和代码审查。数据表计数无法单独证明没有瞬时行为。
- 导航、显式默认、撤权、失联或退出后不继续展示旧视图。可观测的拒绝必须保留原因。加载回执仅证明该次加载阶段。浏览器可能不向隔离页面派发跨来源来宾内部未处理的 Promise 拒绝，观察器单独记录可见异常。不得据此推断来宾后续异步操作成功。

## Web

候选 `5c0df683d3ce0b0e818fdb0d9b77a95030aeed33`，Edge 159.0.4402.55，1440 × 940。[运行回执](web/5c0df683d3ce0b0e818fdb0d9b77a95030aeed33/verified.json)、[浏览器观测](web/5c0df683d3ce0b0e818fdb0d9b77a95030aeed33/browser.json)和[独立审批](web/5c0df683d3ce0b0e818fdb0d9b77a95030aeed33/architect.json)共同绑定锁定构建 `f75ce095bcde674c9ebc9daaaee65ec895a974759586e866bca47d53222dd16b`。原始回执保留 Windows 换行以维持审核哈希。原图不作编辑。

```powershell
python -Xutf8 -B tests/clients/web/surface_tls.py "$Q/web" --mode full
```

实际运行用同字节测试脚本的工作区外版本。Web 01 诊断把账号切换后返回的旧请求归给了 B。改为在请求发起时记下账号，等待登录完成，02 诊断通过。正式 03 运行取得 14 帧。双 HTTPS 站点分别固定本轮证书公钥。观察器只记录拒绝样包的预期语法错误。9 次绑定返回 200，8 次主动释放返回 204，另一次离线释放未确认，界面持续如实提示。断线时仍显示上次同步文案，紧凑模式辅助字偏小。最小字号中文和最大字号日文分别使用冷、暖主题。审阅未涵盖其他窗口尺寸或每一种组合。

## Windows

候选 `bd76d9fd4066938c32d190db018a234576d3306e`，Windows 11 26200，WebView2 159.0.4402.55，窗口 1942 × 1273。[逐帧记录](desktop/bd76d9fd4066938c32d190db018a234576d3306e/verified.json)与[独立审批](desktop/bd76d9fd4066938c32d190db018a234576d3306e/architect.json)绑定 release 可执行文件 `8079ec7b9d446f59917c35f2247606719f6519e04cc89aa8767282b2f97ba4b4`。在 Windows 本机使用已受信的 ASP.NET localhost 开发证书，通过系统 TLS 服务与临时 Caddy 的专用证书链连接。未安装根证书、导出私钥或读取用户密码。

```powershell
npm.cmd --prefix clients/desktop ci --ignore-scripts --no-audit --no-fund
python -Xutf8 -B "$G/desktop/driver/package_desktop.py" "$Q/build"
python -Xutf8 -B "$G/desktop/driver/desktop_capture.py" "$Q/build" "$Q/windows"
```

测试包独立标识 `im.platform.chatqa82f90f63a4de`，本机端口 53634。编译后打包时仅将临时前端产物中的 8443 改为专用端口，另设 Tauri 标识，防止写入原应用存储或登录指针。回执保留修改前后摘要。原生脚本只在验证过路径、进程和标题的主窗口上使用 UI Automation，直接用 PrintWindow 逐次保存。登录账号由标准输入传入。正式运行未增加调试参数。

初次打包把绝对路径当作外部地址，已改为相对目录。第二次包暴露出桌面 React 的具名导出不含 useLayoutEffect，修正为默认对象上已有的方法后重建。诊断过程中曾有 TLS 初始握手失败，控制器在公共根生成后留出 4 秒供临时服务签发证书，保持完整的后续握手与反例。修正了凭据工具空结果的本地化格式、详情展开控件驱动和第二个账号进入 Chat 的步骤。第 07 轮在前一个浏览器异步回收时过早断言目录唯一，失败后测试进程退出又中断回收。后续检查在导航离开后等目录释放，再打开群，同时在每次稳定状态断言可见控件的数量。对该失败轮已退出的 PID 52924 的两个遗留目录与三个临时包的四个应用数据目录逐项核对后清理。

正式第 10 轮通过 16 个状态，6 次自定义显示使用不同独立目录。第 08 帧和第 10 帧视觉及字节相同，采集时刻和浏览器目录不同，期间第 09 帧处于同修订失权状态。最大字号时末条详情按钮下边线在独立滚动区域边缘。原文、详情、发送区仍可见。账号 B 看到修订 4 的默认界面。退出时会话指针为空，本次 PID 46868 的来宾目录归零。

## Android

在 Android Studio 模拟器的全新 Pixel 5 配置上使用真实 APK。受控私有 adb 服务只连接本轮设备，测试进程校验临时 HTTPS 证书，完成后恢复测试进程的 TLS 设置。原始截图与设备参数在下方清单。采集加载时在专用临时数据库里短暂持有选择表锁，通过真实 HTTPS 读取观察核验中界面。

第 01 次冷启动的模拟器时钟落后，新证书尚未生效。后续等待实际生效时间，未解除证书校验。第 02 至 04 次在真实页面定位到 WebView 自动请求站点图标。固定受控来源仅对精确的非主文档图标 GET 返回一次本地无正文响应，其他未列明的加载继续拒绝。第 05 次安装失败，随后等待系统和 WebView 就绪。第 06 次诊断确定禁用本地存储时 WebView 的 localStorage 对象为 null，旧测试脚本读取 length 导致 TypeError。临时诊断内容不作为正常运行结果。

自定义测试包改用单独登记的 Android 1.2.1，明确断言 localStorage 缺失、sessionStorage 为空。脚本摘要为 `18c2c757242044cd36e25f5338c837584a2a71d266d226516cc4255b4c51f405`，包摘要为 `b5945613fdad26c3fcb7d9992efaacc782a038ff3e10b37e0b5d0f8c7e8abd94`。仍走相同签名与验签、资源复核和授权流程。复核桌面源提交与当前默认夹具生成的全部三包输出逐字节相同，SHA-256 为 `937c4324ea808b0a80eb7781130a94fac8293370203f1e5e2fdc90f55acbaefe`。Android 的声明式包、拒绝样包、CSS 和 BMP 与另一组一致。前两端测试运行时使用的是相同语义的默认夹具路径，其旧驱动源码保留于提交 `8a8c56f34e2d951693970f8def1d4460b84541a2`。

第 07、08 次已能完成自定义显示与同修订撤权，但主动断线时进程崩溃。第 08 次记录的 NetworkOnMainThreadException 定位到关闭 TLS 套接字。断开和重连在主线程先释放呈现，再由 IO 调度器操作套接字。第 09 至 12 次虽完成 15 帧仪器流程，但 Android 系统进程稳定性检查未通过。第 11 次起，已识别的群聊使用现有本地化短标题 Group，修正大字号的词中断行。第 12 次仪器结束时系统进程仍稳定，随后系统崩溃栈指向 TaskSnapshotConvertUtil.copySWBitmap 和 SnapshotPersistQueue.writeBuffer。第 13 次仅在测试 Activity 调用 [setRecentsScreenshotEnabled(false)](https://developer.android.com/reference/android/app/Activity#setRecentsScreenshotEnabled(boolean)) 禁用最近任务缩略图，保留原始 UI 截图和完整稳定性断言。产品 APK 与第 11 次相同。

最终运行源为 `55937b58560f01718899fff048a549e0b42dcf7b`，构建命令与执行步骤如下。使用 `tests/clients/gui/native.py` 所列工具链，Android SDK 中已安装 `system-images;android-37.0;google_apis_playstore_ps16k;x86_64`。驱动使用独立的 adb 5189 与 emulator-5596，必须未占用。运行中等待系统服务及证书生效，校验两个 APK 的安装字节与 TLS 信任恢复。

```powershell
python -Xutf8 -B tests/clients/gui/native.py gradle '-PimSendInstrumentation=im.platform.client.plugin.SurfaceRuntimeInstrumentation' assembleDebug assembleDebugAndroidTest
python -Xutf8 -B "$G/mobile/driver/mobile_capture_cause.py" clients/mobile/app/build/outputs/apk "$Q/mobile"
```

第 13 次在 API 37、480 × 800、213 dpi、WebView 145.0.7632.218 的模拟器上验证。安装前已有两条 SurfaceFlinger 启动崩溃记录，系统稳定后开始测试。安装前、仪器前后和收尾时 PID 均为 2691 和 2773，安装后无新增崩溃。5 个自定义显示记录包含来源、阻断网络、第三方 Cookie、DOM 存储、文件及内容访问设置、CSP 与原始资源摘要。APK 为 `eb75c8bbf32f76e2a126e86cb1594b7dfe6aee18007e6cab8a78c29a0e6fe530`，仪器包为 `a1bb090b92e85b57e2b775da3c31e7d58155851b267d0aba3e2ec8273e1e0b87`。见[运行回执](mobile/55937b58560f01718899fff048a549e0b42dcf7b/verified.json)、[逐图清单](mobile/55937b58560f01718899fff048a549e0b42dcf7b/captures/manifest.json)、[仪器输出](mobile/55937b58560f01718899fff048a549e0b42dcf7b/instrumentation.txt)和[独立审批](mobile/55937b58560f01718899fff048a549e0b42dcf7b/architect.json)。

## 本地核验

以下结果仅覆盖实际执行的本地范围。首次双端回归因 PATH 缺少 wat2wasm 在 Wasm 样包编译阶段失败。加入既有测试 WABT 目录后完整重跑，Go、Java 使用相同 Web 制品，授权、失权、旧消息同步、独立站点、WSS、故障注入和跨实现 16 版本恢复通过。ADR-0004 已延期的新增好友授权拒绝不计为通过。首次 Web 客户端源码扫描包含编译目录而失败，在核实产物归属并归档后重跑。不得将本地运行或 Recorder 结果视为受保护分支接受。

以下表格中 Chat 为 `R-UI-CHAT-1219`，Android 为 `R-UI-CHAT-ANDROIDFIX-1219`，数字为命令开始事件。`$D` 是本机运行目录 `C:/Users/21441/.codex/visualizations/2026/12/18/01a286e8-2ed9-7971-9103-2a5f9a259615/chat`。442 在 PATH 追加既有 `$env:TEMP/im-s4-intake-1211-current-01/wabt/node_modules/.bin`。578 使用工作树归档的 Desktop node_modules 作为 NODE_PATH 并将 I18N_OUTPUT_DIR 指向外部目录。群契约测试 42 项通过。全库架构扫描零违规，104 项架构测试中 Windows 按平台跳过 POSIX 符号链接用例，实际执行 Windows 目录联接用例。默认 Gradle 入口与指定测试入口均构建通过，设备实测使用后者。截图审批以各平台对应文件中的源提交、证据和限制为准。Control Acceptance 必须在干净提交上执行。

| 运行与事件 | 命令 | 毫秒 | 退出码 |
| --- | --- | ---: | ---: |
| Chat 126 | `python -Xutf8 -B $D/surface_tls.py $D/web-03 --mode full` | 91297 | 0 |
| Chat 310 | `python -Xutf8 -B $D/package_desktop.py $D/desktop-build-03` | 58015 | 0 |
| Chat 369 | `python -Xutf8 -B $D/desktop_capture.py $D/desktop-build-03 $D/desktop-10` | 151375 | 0 |
| Chat 387 | `python -Xutf8 -B tools/verify_sync_transport.py` | 203 | 0 |
| Chat 389 | `python -Xutf8 -B contracts/websocket/verify.py` | 94 | 0 |
| Chat 391 | `python -Xutf8 -B tools/verify_frozen_architecture.py` | 140 | 0 |
| Chat 393 | `node contracts/plugin-api/verify-registry.mjs` | 188 | 0 |
| Chat 395 | `python -Xutf8 -B contracts/http/verify-group.py` | 390 | 0 |
| Chat 397 | `python -Xutf8 -B -m unittest discover -s tests/contract/group` | 63172 | 0 |
| Chat 442 | `python -Xutf8 -B tests/e2e/parity.py` | 727953 | 0 |
| Chat 526 | `python -Xutf8 -B tests/clients/gui/native.py rust check --offline` | 7172 | 0 |
| Chat 560 | `python -Xutf8 -B tests/clients/gui/native.py gradle assembleDebug assembleDebugAndroidTest` | 44375 | 0 |
| Chat 566 | `python -Xutf8 -B tests/clients/group/verify.py` | 5031 | 0 |
| Chat 568 | `python -Xutf8 -B tests/clients/web/verify.py` | 14078 | 0 |
| Chat 570 | `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 1563 | 0 |
| Chat 572 | `python -Xutf8 -B -m unittest discover -s tests/architecture` | 22375 | 0 |
| Chat 578 | `node tests/clients/i18n/verify.mjs` | 687 | 0 |
| Android 314 | `python -Xutf8 -B tests/clients/gui/native.py gradle -PimSendInstrumentation=im.platform.client.plugin.SurfaceRuntimeInstrumentation assembleDebug assembleDebugAndroidTest` | 19094 | 0 |
| Android 320 | `python -Xutf8 -B $D/mobile_capture_cause.py clients/mobile/app/build/outputs/apk $D/mobile-13` | 258968 | 0 |


首次控制验收在 afed4789 发现 current.md 同一行有两条命令，未满足逐条命令的格式。已分行列明结果，重新从干净提交执行。

## 同会话续期与失败恢复复验

首轮三端审批的范围止于各自的源提交。常规独立审查人 /root/chat_regular 在 `5573d616be956eb62d2343630bcd87512d419751` 给出 FAIL。125 个文件的审查报告为 `$D/release/regular-5573d616be956eb62d2343630bcd87512d419751.json`，SHA-256 为 `6340d6e33a60a7cbccca1db17b06684bb696a04036e13ec6aca813a03f38291a`。R1 指出桌面和 Android 正常刷新会丢失本群显式默认选择。R2 指出 Android 一次复核或渲染失败后停止轮询。该提交未进入错误专项，未单独送交 CI。原有决定与原图均保留。

/root/chat_fix 在 `319a4daaeb4a9a728762ee39f50bf1f9d918dd64` 修复这两个问题。桌面和 Android 在端点、用户、会话及 epoch 一致时只携带显式默认的群标识，原读取器和视图仍释放。身份变更不能沿用该选择。Android 使用已有的十秒复核间隔，仅对在线且可见的同一群恢复检查。离开时取消等待。桌面回归测试在修复前失败，修复后通过。共享代码影响 Web 产物，三端均重新构建并按同一源提交独立复验。

| 平台 | 真实运行及原图 | 限定范围的独立审批 | 审批 SHA-256 |
| --- | --- | --- | --- |
| Web | [14 帧](web/319a4daaeb4a9a728762ee39f50bf1f9d918dd64/browser.json) · [回执](web/319a4daaeb4a9a728762ee39f50bf1f9d918dd64/verified.json) | [审批](web/319a4daaeb4a9a728762ee39f50bf1f9d918dd64/architect.json) | `5aecaa77e327ada3ac9608473f14ade229d063b8361e4ac3ddda7cf7b2243de5` |
| Windows | [17 帧及回执](desktop/319a4daaeb4a9a728762ee39f50bf1f9d918dd64/verified.json) | [审批](desktop/319a4daaeb4a9a728762ee39f50bf1f9d918dd64/architect.json) | `bc7fec4a30a3d49bc91b154c9757759577d6b182dcca9d6ae9f40e6a518acf4e` |
| Android | [18 帧](mobile/319a4daaeb4a9a728762ee39f50bf1f9d918dd64/captures/manifest.json) · [回执](mobile/319a4daaeb4a9a728762ee39f50bf1f9d918dd64/verified.json) · [仪器输出](mobile/319a4daaeb4a9a728762ee39f50bf1f9d918dd64/instrumentation.txt) | [审批](mobile/319a4daaeb4a9a728762ee39f50bf1f9d918dd64/architect.json) | `891c5a9223c4acfceadf3e4933e2d466cdef44d3b01585ed3c76ea782b211a4a` |

- Web 第 04 次 Edge 运行构建为 `9a4b135caf8271b6ac0f195137c7930ff14f2d4047881eb3e3f45577902bbae0`。9 次绑定成功，8 次收到释放回执。离线释放仍有一次未确认，浏览器观察器只记录了拒绝样包的预期语法错误。跨来源内部未派发的异步拒绝仍不可观测。
- Windows 第 11 次用第 04 次打包的 `ddf3f66bf4fed7ef2cec34093aedbe5b94f6af9227be0a06eebad0cd0188efcd`，专用标识 `im.platform.chatqa5bdf76c369d1`，端口 50568。沿用上述流程，将采集命令换为 `python -Xutf8 -B "$G/desktop/driver/desktop_refresh.py" "$Q/build" "$Q/windows"`。新增步骤在设置页点击刷新，核验临时账号会话和 epoch 不变、更新时间已前进。重新打开同群，07-refresh 仍显示 Follow group，独立来宾数为零。六次自定义视图使用不同目录。退出、释放并核验指针后清理本轮两个应用目录。
- Android 第 14 次误用默认的测试入口，未启动群聊测试。指定上文的 SurfaceRuntimeInstrumentation 重新打包并核实清单，第 15 次实测应用 `28e92343531bd6e1855559b568ae20e5f104f50c02396ee7869c815eac583502` 和测试包 `6800de21e04fb5d4b7e193e51a37aba5564b9f0b40269020f5cdc4cf11265e06`。API 37、480 × 800、213 dpi、WebView 145.0.7632.218。安装前有两条 SurfaceFlinger 和一条 NexusLauncher 的崩溃记录。此后无新增，系统 PID 保持 2701 和 2780。六次隔离视图检查通过。06b 验证凭据轮换且本机选择和消息保留。09b 注入一次当前视图的渲染失败回调，09c 在无新修订和无导航时自动恢复，未引发系统进程崩溃。10 使用真实不兼容模块。再次注入回调并离开后观察 12 秒，群面板未重开。退出并换号后不继承显式默认。

修复运行 `R-UI-CHAT-FIX1-1219` 因架构扫描读入尚待取包的 Gradle 产物而以 FAIL 结束，117 个事件结构验证通过。2,833 项报告均位于构建输出。核对归属后归档生成目录，未调整检查器，干净复查为零违规。Windows 架构测试 104 项中按平台跳过 1 项。Chat 700 的只读历史对照因 Recorder 事件锁缺少结束事件，705 重跑成功，712 留下告警。该研究记录不完整，按 FAIL 处理，原事件保留。

复验仍用前述环境。673 的 NODE_PATH 指向本轮桌面依赖，I18N_OUTPUT_DIR 位于工作树外。689 的 WABT 路径与 442 相同。双后端重跑确认两端 Web 构建均为第 04 次的摘要，并验证 16 版本恢复。

| 运行与事件 | 命令 | 毫秒 | 退出码 |
| --- | --- | ---: | ---: |
| Chat 652 | `python -Xutf8 -B $D/mobile_capture_cause.py clients/mobile/app/build/outputs/apk $D/mobile-14` | 125969 | 1 |
| Chat 653 | `python -Xutf8 -B $D/package_desktop.py $D/desktop-build-04` | 89859 | 0 |
| Chat 654 | `python -Xutf8 -B tests/clients/web/surface_tls.py $D/web-04 --mode full` | 112875 | 0 |
| Chat 659 | `python -Xutf8 -B $D/desktop_refresh.py $D/desktop-build-04 $D/desktop-11` | 141735 | 0 |
| Chat 663 | `python -Xutf8 -B tests/clients/gui/native.py gradle -PimSendInstrumentation=im.platform.client.plugin.SurfaceRuntimeInstrumentation assembleDebug assembleDebugAndroidTest` | 13516 | 0 |
| Chat 668 | `python -Xutf8 -B $D/mobile_capture_cause.py clients/mobile/app/build/outputs/apk $D/mobile-15` | 288094 | 0 |
| Chat 673 | `node tests/clients/i18n/verify.mjs` | 906 | 0 |
| Chat 689 | `python -Xutf8 -B tests/e2e/parity.py` | 657672 | 0 |
| Chat 693 | `python -Xutf8 -B tests/clients/group/verify.py` | 5078 | 0 |
| Chat 697 | `python -Xutf8 -B tests/clients/web/verify.py` | 15015 | 0 |
| Chat 702 | `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 1625 | 0 |
| Chat 704 | `python -Xutf8 -B -m unittest discover -s tests/architecture` | 24734 | 0 |

## 桌面续期中和失败后的订阅修复

/root/chat_regular2 常规复审了 `9618a5e9127bc2b6b96a588bcd444e13218e95e7` 相对 PR132 的全部 184 条路径。R1、R2 已修复。R3 阻断 AC14，结论 FAIL。报告 `$D/release/regular-9618a5e9127bc2b6b96a588bcd444e13218e95e7.json` 的 SHA-256 为 `395725da588af7cb31ad3e5f80fafbb3792f2133aef10554c76ae3948f23df2c`。该版未进入错误专项或单独提交 CI。

/root/chat_fix2 仅在 `0f84cc8f7c261e5569f0ebea43196ff02c718acd` 修改桌面工作区及桌面群回归。会话刷新会更新操作编号。用该编号过滤长期订阅曾导致刷新中和可重试失败后忽略当前群提示及断线，即使保留着同一会话。现在用代次、认证实例和已绑定会话判定长期回调归属，绑定时仍拒绝过期操作。旧套接字及旧视图也不能使新会话过期。

R-UI-CHAT-1219-FIX2-DESKTOP 在事件 98 使用新版测试和精确旧实现。真实编译的 Workspace、Send、Sync 和宿主加载签名自定义包，数据库、IPC、认证和网络输入受控。仅正常对照组能复核并在断线时释放。续期等待中、续期保留旧会话但失败两组都漏掉群复核和关闭。修复后事件 100 的三组都执行一次群复核，断线后离线，关闭正确的视图并清空绑定。另检查重新绑定、换账号或端点、退出后的迟到回调。事件 94 的桌面错误测试也通过，事件 96 缺少测试辅助函数，不作故障依据。该运行以 122 个事件完成结构验证。

Windows 第 12 次沿用上述真实采集步骤，使用第 05 次构建，临时标识 `im.platform.chatqa923b43f3b6fb` 和端口 60815。可执行文件为 `575d34611696b192da791f902f1fa612830f20fd17147d628f549c463f8b6898`。[17 帧与运行回执](desktop/0f84cc8f7c261e5569f0ebea43196ff02c718acd/verified.json)和[独立批准](desktop/0f84cc8f7c261e5569f0ebea43196ff02c718acd/architect.json)覆盖同会话刷新、正常断线重连和原视觉矩阵。两类续期故障由受控回归覆盖。审批 SHA-256 为 `8105ae9b3a339e03edc64db3d91b0463d03f2b885dc73a604ed4b2d3cbc3d2d9`。

Android、Web、共享源码及其采集依赖与 `319a4daaeb4a9a728762ee39f50bf1f9d918dd64` 逐文件相同，沿用上节 Web 14 帧、Android 18 帧及双后端同一 Web 产物的结果。批准的画面范围和上文限制仍适用。三端总计 49 帧，旧审阅证据保留。桌面依赖在构建后归档，扫描仅校验源码。下表 Fix2 指上述桌面修复运行，Chat 指协调者运行。

| 运行与事件 | 命令 | 毫秒 | 退出码 |
| --- | --- | ---: | ---: |
| Fix2 100 | `python -Xutf8 -B tests/clients/group/verify.py` | 4204 | 0 |
| Fix2 108 | `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 1234 | 0 |
| Fix2 110 | `python -Xutf8 -B tools/verify_sync_transport.py` | 141 | 0 |
| Fix2 112 | `python -Xutf8 -B contracts/websocket/verify.py` | 94 | 0 |
| Chat 788 | `python -Xutf8 -B $D/package_desktop.py $D/desktop-build-05` | 60797 | 0 |
| Chat 792 | `python -Xutf8 -B $D/desktop_refresh.py $D/desktop-build-05 $D/desktop-12` | 141531 | 0 |
| Chat 793 | `node tests/clients/i18n/verify.mjs` | 1391 | 0 |
| Chat 804 | `python -Xutf8 -B tests/clients/group/verify.py` | 4875 | 0 |
| Chat 806 | `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 1468 | 0 |
| Chat 808 | `python -Xutf8 -B -m unittest discover -s tests/architecture` | 21188 | 0 |

## Web 和 Android 固定引导的网络限制

第三轮常规独立审查人 /root/chat_regular3 核对 `dc58b64ecf3a5ce2365dc42268196ebcca46036f` 的 203 条路径。R1 至 R3 已通过复审。R4 指出 Web 未在来宾入口前限制 WebRTC，Android 缺少等效防护证据。结论 FAIL，未进入错误专项或单独提交 CI。报告 `$D/release/regular-dc58b64ecf3a5ce2365dc42268196ebcca46036f.json` 的 SHA-256 为 `319aeca6a6963111b6ac0cced3f4679bdc61acfac431a468628548b2ccf11156`。该审核仅检查本地能力状态，未发起或观察到实际外联。依据冻结 §8.2 及 [CSP 的 WebRTC 独立检查](https://www.w3.org/TR/CSP3/#directive-webrtc)，原有资源请求限制不足以单独证明该能力不可用。

/root/chat_fix3 在 `3ca3ed40cbc310265e0ad205e17243f5b5c5d943` 使 Web 和 Android 在插入入口前与 Windows 一样，将 RTCPeerConnection、webkitRTCPeerConnection 和 WebTransport 固定为不可写、不可配置的 undefined。失败时中止加载、通知宿主并保留原异常。原始签名样包、CSP、权限和接口保持不变。R-UI-CHAT-FIX3-1219 的旧实现对照失败，事件 82 在修复后通过。新测试以惰性值和模拟插入点运行两份实际引导，断言能力状态，且任一锁定步骤抛错时不插入入口。拒载用例将第三个属性设为不可配置。未尝试真实网络连接。修复运行的 110 个事件通过结构验证。

- Web 第 05 次真实 Edge 双站点运行取得 [14 帧](web/3ca3ed40cbc310265e0ad205e17243f5b5c5d943/browser.json)和[回执](web/3ca3ed40cbc310265e0ad205e17243f5b5c5d943/verified.json)。构建 `a5cf1f0d5f54d835331c55ac3071892982751173be9a3f2cf482558b8197c0bc` 与 Go、Java 两轮验证一致。9 次绑定，8 次确认释放，另一次离线未确认。可见异常为拒绝样包的预期语法错误。[独立批准](web/3ca3ed40cbc310265e0ad205e17243f5b5c5d943/architect.json) 的 SHA-256 为 `34552b35b6fc4be8ad45c368e8d1950239fbee00760ee68142c37801b90d4d05`。
- Android 第 16 次在 API 37、480 × 800、213 dpi、WebView 145.0.7632.218 上取得 [18 帧](mobile/3ca3ed40cbc310265e0ad205e17243f5b5c5d943/captures/manifest.json)、[运行回执](mobile/3ca3ed40cbc310265e0ad205e17243f5b5c5d943/verified.json)和[仪器结果](mobile/3ca3ed40cbc310265e0ad205e17243f5b5c5d943/instrumentation.txt)。应用和测试 APK 分别为 `2960c4b687c813e689cf71d80e5ae81dd887e025e83ef92859c0bc74ef20ad3f` 和 `dd518cffe092a0fdaf5b853824764caff9db4b8694fdd9feb4e9994cf851f0dc`。安装前两条图形服务和一条启动器崩溃记录，此后未新增。PID 保持 2872 和 2953。六次隔离视图检查通过，09b 仍是注入回调。[独立批准](mobile/3ca3ed40cbc310265e0ad205e17243f5b5c5d943/architect.json) 的 SHA-256 为 `be6a6955cd7a5b08d88ac1ad7c0c9a3bf1f14049a1f61b8d29d330d77b5f94ed`。
- Windows 与共享源码、签名夹具和驱动均与 `0f84cc8f7c261e5569f0ebea43196ff02c718acd` 相同，沿用第 12 次的实际 17 帧和独立审批。当前 49 帧覆盖三端同一范围，历次审批、原图和限制均保留。离线能力断言与实际运行分别取证，视觉决定只覆盖相应画面。

Chat 863 使用与 442 相同的 WABT 目录，验证了双后端和 16 个版本的恢复。架构测试 104 项按 Windows 平台跳过 1 项。独立双审与托管验收须绑定包含以上证据的最终提交。

| 运行与事件 | 命令 | 毫秒 | 退出码 |
| --- | --- | ---: | ---: |
| Chat 852 | `python -Xutf8 -B tests/clients/gui/native.py gradle -PimSendInstrumentation=im.platform.client.plugin.SurfaceRuntimeInstrumentation assembleDebug assembleDebugAndroidTest` | 50218 | 0 |
| Chat 853 | `python -Xutf8 -B tests/clients/web/surface_tls.py $D/web-05 --mode full` | 111875 | 0 |
| Chat 857 | `python -Xutf8 -B $D/mobile_capture_cause.py clients/mobile/app/build/outputs/apk $D/mobile-16` | 298079 | 0 |
| Chat 863 | `python -Xutf8 -B tests/e2e/parity.py` | 674094 | 0 |
| Chat 867 | `python -Xutf8 -B tests/clients/group/verify.py` | 7766 | 0 |
| Chat 869 | `python -Xutf8 -B tests/clients/web/verify.py` | 16047 | 0 |
| Chat 871 | `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 1687 | 0 |
| Chat 873 | `python -Xutf8 -B -m unittest discover -s tests/architecture` | 25750 | 0 |

## 采集失败处理及重跑

`dd0bd7030a3cca35262b3f143a2c916378b73d5a` 经 /root/chat_regular4 常规独立审查 PASS，/root/chat_error 错误处理专项 FAIL。两份 242 路径报告位于 `$D/release`，依次为 `regular-dd0bd7030a3cca35262b3f143a2c916378b73d5a.json` 和 `error-dd0bd7030a3cca35262b3f143a2c916378b73d5a.json`，SHA-256 依次为 `e140a755067090dc3c91285f861af0c7bef8ce1a50321521580baf627e5c6a01`、`8510b1bccbfce656060153c8e0bf95c4491508eb4e06f6ce2965a6a712fdf8f8`。此提交未单独推送或触发 PR 验收。原有 Web 和 Android 采集记录只作历史证据。本轮使用下列新记录。

/root/chat_fix4 在 `3d86bad98a6a62166842e2c30fbe3f4579bdefaa` 仅修改 Web 观察器和 Android 采集驱动。R-UI-CHAT-FIX4-1219 的 48 和 50 复现原故障。中间检查还发现关闭时收到的迟到事件可能未被判定，PID 稳定检查也可能提前结束。使用完整日志、强制成功的命令和完整稳定期，按次保留错误。保留旧版代码的提交为 `dd0bd7030a3cca35262b3f143a2c916378b73d5a`。

- E1 的旧驱动可能将失败的日志命令返回的空或部分输出与基线判同。现在启动探针只接受成功结果，重新观察连续八次。最终核对所有权，日志读取失败仍清理已确认的专属设备，错误传播，不能写出通过回执。事件 94 以真实 Python 驱动和受控进程、设备、文件替身覆盖空及部分输出、超时、原始错误、清理、组合失败与成功等 11 组，328 毫秒，退出码 0。
- E2 的旧观察器可能在浏览器关闭前写出局部通过结果，还会被诊断和关闭错误覆盖原始异常。新观察器保留原始及附加失败，关闭后检查迟到事件，全部成功才写回执。事件 100 用 Node 和 Playwright、文件替身验证原始异常对象、组合、关闭顺序和迟到事件等 13 组，79 毫秒，退出码 0。两条命令的内联脚本分别为该运行对应事件的 `argv` 在 `-c`、`--eval` 之后的逐行内容。修复运行 122 个事件结构验证通过。
- Edge 第 06 次实际 [14 帧](web/3d86bad98a6a62166842e2c30fbe3f4579bdefaa/browser.json)与[回执](web/3d86bad98a6a62166842e2c30fbe3f4579bdefaa/verified.json)对应原 Web 构建 `a5cf1f0d5f54d835331c55ac3071892982751173be9a3f2cf482558b8197c0bc` 和更新后的观察器。9 次绑定，8 次确认释放，另一次离线未确认。[独立审批](web/3d86bad98a6a62166842e2c30fbe3f4579bdefaa/architect.json) 的 SHA-256 为 `4530e991eec5e1d37b0655ee5b47a253c9fe05ec74594f506b503c50915b6b97`。
- Android 第 17 次使用 [18 帧](mobile/3d86bad98a6a62166842e2c30fbe3f4579bdefaa/captures/manifest.json)、[回执](mobile/3d86bad98a6a62166842e2c30fbe3f4579bdefaa/verified.json)和[仪器结果](mobile/3d86bad98a6a62166842e2c30fbe3f4579bdefaa/instrumentation.txt)。两份 APK 均来自第 16 次相同的构建，重新核验了源码树、归档哈希与本次安装字节。模拟器启动时 PID 变化，重新计满稳定期后安装。安装前已有四条 SurfaceFlinger 和两条系统应用崩溃记录。安装后无新增，PID 保持 5019 和 5092。设备与 ADB 已退出。09b 是注入的回调，10 是真实不兼容模块。[独立审批](mobile/3d86bad98a6a62166842e2c30fbe3f4579bdefaa/architect.json) 的 SHA-256 为 `4f128198d5ab512a63143c86398387848666568c2564aac62587143c8377cbd6`。

三端产品与签名夹具未改，沿用第 12 次 Windows 17 帧和双后端 Chat 863。当前验收输入为上述 Web、Android 新实测及该 Windows 运行。设备与界面限制仍适用。下面的 `$APK` 是前述第 16 次应用和仪器包归档后的 `outputs/apk`。独立双审和托管验收必须重新绑定同一最终提交。

| 运行与事件 | 命令 | 毫秒 | 退出码 |
| --- | --- | ---: | ---: |
| Chat 926 | `python -Xutf8 -B tests/clients/web/surface_tls.py $D/web-06 --mode full` | 100562 | 0 |
| Chat 929 | `python -Xutf8 -B $G/mobile/driver/mobile_capture_cause.py $APK $D/mobile-17` | 268906 | 0 |
| Chat 940 | `python -Xutf8 -B tests/clients/group/verify.py` | 4844 | 0 |
| Chat 942 | `python -Xutf8 -B tests/clients/web/verify.py` | 13813 | 0 |
| Chat 944 | `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 1516 | 0 |
| Chat 946 | `python -Xutf8 -B -m unittest discover -s tests/architecture` | 21047 | 0 |
