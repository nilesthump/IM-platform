# LOOP1-PLUGIN-FIX-001 · Android GUI Architect 审批

**PASS**。批准下列 Android API 37 实测的 Chat 群视图、消息详情、宿主投票和回退展示。两套后端各 17 个状态、19 个 PNG，共 38 个正式原件。范围外的瞬时状态和其他页面不作新批准。

2026-12-21，独立审查者 `/root/architect_mobile`，新上下文，未参与此候选实现、修复、构建、采集、常规审查或错误专项。按 `spec/acceptance/client-gui.md`、当前任务 GUI Matrix、规范 §6.1、§6.5–6.6、§8–9、§20、ADR-0006、0019、0020、0022 审阅。只读检查已分配的 Codex 工作树，根目录与 `spec/progress/current.md` 所列一致。分支 `task/LOOP1-PLUGIN-FIX-001`，范围 `9bf6e7b2302c030b6bb7c77d72ac22abba92525e..4af9abf4cabc3554b1269d4a5f6a95dad5f636f7`。审前、审后 HEAD 均为后者，工作目录和暂存区干净，无未跟踪文件。未改检出内容，没有远程操作。

## 本次批准的原件和构建

本节以 `spec/progress/evidence/LOOP1-PLUGIN-FIX-001/` 为基准。截图目录为 `gui/mobile/433c406c429760e20717a29a24cb67fcce05d350/<profile>/captures/`。下表锁定该目录的完整 `manifest.json`，逐图以清单中 `screenshots[].path` 和 `sha256` 为准。收据为同一 profile 下的 `verified.json`。均以候选 Git blob 计算 SHA-256，与直接查看的工作树字节一致。

| profile | 完整清单 SHA-256 | 收据 SHA-256 |
| --- | --- | --- |
| go | 6dafa8134b2ecbcc668b03ee69b77c82f0701b5d5aa4d89cadcc5002b8e0d58c | ead3bf2890a2e7bc73fdf19429d001ba838c51c22c98e85979ea20ed38b9bcf8 |
| java | 695a50bf3523850fdf8b8e6dabf33f36536b5472e377105c3b44839d9e953fb1 | 197c9974bcf1171819e016c92d7cd2c0bf8f1df35f5b393234561d537a25f61d |

- Android 产品 `843698fd6b1ab41eb3c13ac09edf9815ed2770e4` 的 `clients/mobile/app/src/main` 至审查候选无差异。干净构建源 `cc1704fe6d77f5e079739259879efafa293d528d`，正式采集源 `433c406c429760e20717a29a24cb67fcce05d350`，收录证据的候选 `4af9abf4cabc3554b1269d4a5f6a95dad5f636f7`。构建后仅驱动的设备描述及后端标识记录、检查和归档变化，客户端、样包、测试、后端和部署未变。
- 两端同一调试 APK `005680f9dd0b7e042f342647671729e2cf08913cba4eed07f560043260aa1a45`，测试 APK `8e0e9930a24c8b7ea3d2984f4c309ab3bc3f2c45fea1c3a56b5ad3db87e21a0d`。核对收据、安装后字节校验代码和实测记录。临时 APK 已清理，本人未另行构建或启动设备。
- 按 `product/gui-verification.md` 的 Android 节复现。Windows 11 26200，JDK 17、Gradle 8.9、Python 3.13.14，Android Studio Pixel 5 AVD，Android 17 API 37 x86_64，CP21.260330.005/15181570，480 × 800 px 竖屏，213 dpi，三键导航，WebView 145.0.7632.218。两轮 Rowan 临时账号、群、消息独立，清单的群和第 5 条消息均与相应收据一致。Go 消息 `80e25cbd-649c-47d8-b59f-4f803d8c3b98`，Java 消息 `12e08e2f-6237-4b48-ae61-d7b3ca753575`。原图中只见受控昵称、测试消息和公开插件引用，未见口令、令牌、私人数据或个人票据。
- 在文档所列跟踪输入的外部构建目录执行 `python -Xutf8 -B tests/clients/gui/native.py gradle -PimSendInstrumentation=im.platform.client.plugin.SurfaceRuntimeInstrumentation assembleDebug assembleDebugAndroidTest --offline`，记录 48.636 秒、退出 0。按文档布置 APK 和 build.json，使用各自新输出目录，运行 `python -Xutf8 -B spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/mobile/driver/mobile_capture.py <go 或 java> <构建目录> <新输出目录>`。正式 go-2 与 java-3 的原执行记录分别为 313.269、336.438 秒，均退出 0。仪器从系统 UI Automation 直接截屏为 PNG，ADB 拉取后再核对。各轮原图内尺寸与清单一致。
- 初次 java-1 因 AVD 分区空间不足退出 1，7.457 秒，`gui/mobile/failed/java-1/failure.json` 的截图集为空。更换隔离目录后恢复。go-1、java-2 虽退出 0，设备描述覆盖了后端名，保留在构建源 SHA 对应目录。其 38 张图只核对完整性，不予采用。查验驱动修正采用 deviceProfile、bootWebView 和后端一致性断言，两端均完整复跑。各收据冷启动系统进程异常列表在安装前后相同，不能据此推断整个模拟器绝对稳定。

## 逐页与状态决定

按文件序号将 Go、Java 同名两图并排核对。12、17 各含一张 `-reference`，下列结论均适用于两个 profile。01–13 为 Cold AI，英语，16 / 1。主题和语言使用真实宿主偏好，测试消息和来宾资源保持原语言。

| 原图 | 检查与结论 |
| --- | --- |
| 01-empty | PASS。返回、群名、菜单与 Connected 位于顶栏。修订 0 的 Inactive 与正文空态分开，底部空输入框和禁用发送未被挡住。 |
| 02-declarative | PASS。修订 1，Field notes 与 Morning walk 在群视图内以字重区分，仍可见 Default view，未与下方空消息混淆。 |
| 03-custom | PASS。修订 2，Trail journal 和地点时间完整，受限内容在白底区域终止，未覆盖群标题、切换或输入。 |
| 04-default | PASS。修订仍为 2，切换后原来宾消失，Default view 文本与 Follow group 操作方向明确。 |
| 05-revoked | PASS。重新跟随后撤权，Inactive 与修订 2 明示现状，没有遗留内容。群导航和输入仍在。 |
| 06-restored | PASS。恢复后再现 Trail journal。Morning walk. 作为消息单独显示，昵称、气泡、Sent 和 Message details 可辨。 |
| 07-echo | PASS。修订 3 的 Echo 预览位于聊天区上方。命令和一条 Echo 回复各有气泡及详情入口，未将预览误充消息。 |
| 08-fallback | PASS。第 5 条消息“午餐 · 米饭 / 面条”与命令分开，可直接阅读。详情入口位于该条 Sent 旁，群区仍是 Echo。 |
| 09-poll | PASS。打开已提交消息详情，标题、原文、Plugin preview、分隔线、宿主问题和两个零票选项有明确层次。未选时无确认按钮，返回群视图独立于预览。 |
| 10-selected | PASS。首次触点 (240,492) 在面条项内，勾、Selected 和底色共同指示选项。两项仍为 0。单独出现 Confirm vote，第二触点 (240,567) 位于此按钮内，均在来宾外。 |
| 11-counted | PASS。确认后显示 Your vote was counted，米饭 0、面条 1，按钮转为只读，无再次确认入口。票数与选项对应，未显示其他人身份。 |
| 12-withdrawn 及 reference | PASS。撤回资格后回到 Message details，文字明确交互不可用、原文保留。无旧预览、选项和汇总。插件 ID、1.0.0、分行的原 renderer 摘要和 Close 完整。 |
| 13-vote-restored | PASS。恢复资格、关闭并重开原消息后仍为 0 / 1，已计票、只读。Go 与 11 字节相同，收据另记撤回和恢复步骤。截图本身不能证明执行顺序。 |
| 14-cold-min | PASS。简体中文，Cold AI 14 / 0.8。预览与宿主结果清楚分开，小字的票数、状态、插件 ID 和返回控件可读。 |
| 15-warm-max | PASS。日语，Warm Creative 22 / 1.2。大字标题、题目、已计票提示、两项票数与返回群视图均完整，无交叠。插件元数据延伸至首屏以下，正文使用 verticalScroll，返回按钮独立可达。本图未展示滚动后的全部引用。 |
| 16-warm | PASS。英语，Warm Creative 16 / 1。与 11、13 对照，强调色由冷蓝变暖，标题、预览、汇总和返回维持相同位置与含义。 |
| 17-upgraded 及 reference | PASS。Warm Creative 16 / 1，英语。实例升级到 1.0.1、修订 2 后拒绝原投票交互。仍显示原文、1.0.0 以及与 12 一致的完整摘要，错误句和 Close 可见。 |

两端 12、17 的补图分别与本状态主图哈希相同。检查驱动是在定位摘要前后各截图一次，摘要已在可视区，未将重复画面计为额外状态。失权和升级均有 Poll HTTP 403，身份仍是第 5 条消息。原渲染器摘要为 `ad4d5a3f4147040dbf0de125364e28f4fa16c7753af295809500c336e08d552a`。依据清单和驱动，群来宾与详情来宾切换时释放原视图。每套 15 条隔离观察均只列 ui/ 文件，停用网络、文件、内容、DOM 存储和第三方 Cookie。截图不能自行证明隔离或权限。

每套收据的 packages 和 steps 与同 profile 的正式 Web、Desktop 收据一致。两个纯 UI 在各步 backend、subscriptions、claims、executions、actions、storage 计数均为 0。最终 Echo 执行 3 次、Action 1 次，Poll 执行 3 次、Action 2 次、私有记录 1。界面上的一条回复、一次计票和撤权后无交互与这些记录相符。未重新判定事务、幂等、ACK 或协议。

## 加载、例外和旧图边界

本轮只有 Chat 内的群会话页面和该页的消息详情弹窗。`Messages.kt` 在同一选中会话中调用 `HistoryDialog`，没有新路由。空态见 01 和 09 的零票，受限内容加载结果见 02、03、06、07、09，错误见 12、17，成功和恢复见 11、13。没有给已经有原文和两个必选项的详情虚构空问题。通用群区域的等待和失败展示沿用未变的 Compose 组件。复核了以下界限。

- `spec/progress/evidence/LOOP1-PLUGIN-UI-001/host/gui/mobile/3d86bad98a6a62166842e2c30fbe3f4579bdefaa/architect.json` 的 SHA-256 是 `4f128198d5ab512a63143c86398387848666568c2564aac62587143c8377cbd6`。核对原批准和 18 张原件摘要，另查看其 03-loading、09b-failed、11-cold-min、12-warm-max。03 为受控等待时显示 Verifying…，09b 为模拟来宾停止回调的 Could not load。只对照群视图通用状态、宿主切换区和输入区布局，旧修订和旧来宾内容均不作新证明。FIX 的 `ui/components/Surface.kt` 只改变详情弹窗，`Messages.kt` 只改传入此弹窗的参数。
- 没有单独捕获 `MessagePoll` 等待预览时的 Loading…、提交中、受理待计票的瞬间，也没有 503 后重开重试或 409 冲突的真实 GUI 图。本次把 Chat 页的等待、加载完成、失败和恢复分别核对，不把群视图等待当作新投票详情截图。13 是 403 恢复后已计票的重开，不能证明提交结果不明时的重试。任务矩阵要求的确认、失权、失败、切换和原文恢复已有对应实测，对未单拍的状态不扩展视觉结论。
- `spec/progress/evidence/LOOP1-PLUGIN-FIX-001/product/clients.md` 的 API 37 verifier 采用相同应用 APK，测试 APK 与正式采集不同。`clients/mobile/app/src/androidTest/kotlin/im/platform/client/plugin/SurfaceChecks.kt` 的 checkPolls 使用受控响应检查 503、丢失响应、损坏回执、重开待核实状态、拒绝换项、四次提交身份唯一、受理转计票和 409。上述为行为回归，不计入真实后端截图数。
- 对照拟归档的 `spec/progress/evidence/LOOP1-PLUGIN-FIX-001/product/gui-prior.md`，审阅副本 SHA-256 为 `4b7eb3470659cf02e43f7d6f05e09f7a7d98073233ae527fab0654ab7647610a`。核过其中 14 个 Android 原图引用和另一个群选择器原件，逐图路径、哈希依该表。旧索引的源码截至 `f6bedc80eb3b7a15ec5d41a97465cf777881efde`，至本候选 Android 主源码相同。P-Android 01、08、09 只对照默认布局、离线历史和重连。I 中登录、好友、设置、AI 与个人插件页，R 中续期、退出和到期，AS 中发送、失败和原请求重试，G 中群选人只对应原审范围。FIX 仅添加投票请求、详情与宿主意图，三语各新增 18 条文案，上述页面主体和旧词条未变。旧 Friends 不覆盖后续无结果判断，群选人也不替代好友页。历史材料不证明本次登录生命周期、API 37 APK、消息点击、业务包加载或投票行为。

## 本轮只读验证

外部 Research Recorder `R-ARCH-MOB-4af9abf4`，父运行 `R-FIX-01a29629`。下列用时取命令结束事件，单位毫秒。Python 检验使用 `python -Xutf8 -B -c`，完整参数在各结束事件之前的命令开始事件。逐图目视通过 view_image 直接打开原件，无编辑流程，不计入命令时间。

| 结束事件 | 命令或检查 | 毫秒 | 退出 |
| --- | --- | ---: | ---: |
| 15 / 17 / 19 / 21 | `git status --short --branch --untracked-files=all`、`git diff HEAD`、`git log -6 --format=%H %s`、`git rev-parse --show-toplevel HEAD` | 67.810 / 59.459 / 31.867 / 30.889 | 全 0 |
| 23 | `python -Xutf8 -B tools/verify_frozen_architecture.py` | 113.973 | 0 |
| 25 | `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 24586.969 | 0 |
| 33 | `git cat-file --batch` 读取候选 mobile 的 86 个文件，Python 校验原始字节、PNG、收据、清单和跨端样包与步骤 | 330.924 | 0 |
| 35 / 37 | 旧图索引首次按两列解包混合表格报 ValueError，按实际行列数读后复核原件和源码，无输入修改 | 116.358 / 268.420 | 1 / 0 |
| 39 / 41 / 43 / 45 | 检查旧图含选人、真实截屏与安装驱动、宿主布局、原审 18 个摘要及语言资源 | 137.155 / 158.825 / 68.018 / 299.196 | 全 0 |
| 47 / 49 | 重查 Git 根、提交、分支与工作树状态 | 30.960 / 70.923 | 全 0 |
| 51 | `git diff --exit-code cc1704fe6d77f5e079739259879efafa293d528d 4af9abf4cabc3554b1269d4a5f6a95dad5f636f7 -- clients/mobile plugins tests backend deploy` | 31.436 | 0 |
| 53 | 核对 Android 受控响应测试和对应仪器报告 | 68.441 | 0 |

本决定仅对上述视觉切片有效。后续若改变显示、交互或影响这些状态的代码，须重拍并重新审批。集成后须另核产品树与批准构建的对应关系。常规独立审查、错误处理专项、精确提交的托管 CI、集成验收、主仓库同步和 S4 Gate 仍由各自的机制判定。
