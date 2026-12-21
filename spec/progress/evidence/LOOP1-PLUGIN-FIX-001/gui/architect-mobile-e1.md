# LOOP1-PLUGIN-FIX-001 · Android E1 独立视觉审批

**PASS**。批准候选 `855a6ad674aa5c818b1ae085d7dd37e59d5dc972` 的 Android Chat 群会话和消息详情视觉切片。Go、Java 各 18 个状态、20 个原始 PNG，共 40 个文件。两个环境均在确认后诚实显示“Vote unconfirmed”，重开原详情才显示已计票。撤权、升级拒载和回执损坏有明确不同的文案。本次未实拍网络超时。Java 先前两次在投票确认前中断的问题仍待核查。

2026-12-21 UTC，审查者 `/root/architect_mobile`。本人负责过上一轮 Android 视觉审批，本轮另开 Recorder 并逐张重新审阅。未参与产品或 E1 实现、修复、构建、实机采集、常规独立审查或错误专项。只读核对已分配的 Codex 工作树，Git 根与 `spec/progress/current.md` 一致。分支 `task/LOOP1-PLUGIN-FIX-001`，本次复核范围为旧审批候选 `4af9abf4cabc3554b1269d4a5f6a95dad5f636f7` 至上述 HEAD。审前和审后 HEAD 相同，暂存区和工作树干净，无未跟踪文件。唯一任务在 review，S4 OPEN。依据 `spec/acceptance/client-gui.md`、当前任务 GUI Matrix、规范 §6.1、§6.5–6.6、§8–9、§20 及 ADR-0006、0019、0020、0022。未修改检出内容，未远程写入。

## 原件、来源与复现

本轮正式证据根为 `spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/mobile/43d3702480e95b4160353700c197e66bc482eefc/`。各后端的 `captures/manifest.json` 以 screenshots 中的 path 和 sha256 绑定全部原图。收据、清单和每个图均以审查 HEAD 的 Git blob 重算 SHA-256，直接查看的工作树原件与 Git 字节相同。

| 文件 | Go SHA-256 | Java SHA-256 |
| --- | --- | --- |
| verified.json | ae6b3facad0507abe7fc48a113390823982e6ac3ee3665b6a636851e5b9f3723 | e5a11af1cbe06a9267a02476237f01439d54fa72355fa260727115764dcbcc3a |
| captures/manifest.json | e14b4f0ea4d5aaa9354443e6c5df69920288d07fc6e5f46b90c5d911ef29666a | 80e5d351a59720e87cb6280dd6e8f96bd37299da7af8284aa76b59f4a300dc27 |
| captures/10b-unconfirmed.png | 2ce5285e413205e6522a0cdd42f1294a264b41258dc9da1f02f7666fe0c82eec | e9e1bfd6090538b4d19bd68c7f3326bf771ebb0fd9d501e969cb8a40f966a9c4 |
| captures/11-counted.png | c116befe97982744468cce21eaad33016a4129a8c42aff045a8e394f5ec44d12 | ccd428eadba5d923223d36eaff157dd9a74e6f8d3e0d1be4665d19f71a231546 |

- 产品修复 `a11717377e131d82e8052943eb7d92eb22b4233f` 至审查 HEAD 的 Android 主源码未变。构建和采集源为 `43d3702480e95b4160353700c197e66bc482eefc`，此后客户端、服务端、签名样包、部署、契约及运行驱动与候选一致。两后端共用同一应用与测试 APK。已直接重算两份外部构建文件 SHA-256，分别为 `c9e4d8460e16dd1737b0a7478c1ba4fe66a9054167604ed472e6eb73f9e9bb66` 和 `da956cb79946089ea4e4a1d2418647179222ce363be287159b36391453cb7457`。安装字节核对来自原采集驱动，本次未再启动模拟器。
- 按 `spec/progress/evidence/LOOP1-PLUGIN-FIX-001/product/gui-verification.md` 的 Android 原始环境和 Android 补测 E1 段复现。Windows 11 26200，Python 3.13.14，JDK 17、Gradle 8.9，Android Studio Pixel 5 模拟器 Android 17 API 37，480 × 800 px，213 dpi，竖屏三键导航，Android System WebView 145.0.7632.218。每轮独立临时账号、群和项目。Rowan 为受控测试身份，图中未见真实凭据、私人数据、令牌或其他人的个人票据。
- 构建命令 `python -Xutf8 -B tests/clients/gui/native.py gradle -PimSendInstrumentation=im.platform.client.plugin.SurfaceRuntimeInstrumentation assembleDebug assembleDebugAndroidTest --offline`，采集者命令耗时 50.068 秒，退出 0。按复现文档放置 APK 与 build.json，执行 `python -Xutf8 -B spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/mobile/driver/mobile_capture.py <go 或 java> <构建目录> <新输出目录> --damage-receipt`。正式 go-3 为 301.120 秒，java-3 为 344.198 秒，均退出 0。实拍来自 UI Automation 对正在运行的 APK 截图。
- 核对 `tests/clients/group/poll_runtime.py` 和 Android 仪器。Caddy 临时规则只在对应群的投票 POST 收到上游 HTTP 200 时将响应体替为 `{}`。两个 receiptFault 的群、方法、状态和替换内容匹配。第 5 条原消息 Go 为 `270dc490-281c-4995-86fa-6392bf6db232`，Java 为 `dd4f0799-d825-4c60-825f-39b98cba7910`。从 09 至 17 的消息身份、原版 1.0.0 与渲染器摘要 `ad4d5a3f4147040dbf0de125364e28f4fa16c7753af295809500c336e08d552a` 保持一致。

## 逐页决定

逐张直接查看两套同名原图，以下均为双后端 PASS。01–13 是 Cold AI、英语、16 / 1，含 10b。12 与 17 各有一张 reference 补图。

| 图号 | 观察 |
| --- | --- |
| 01 | 顶部群名、返回、菜单和 Connected 与修订 0 的 Inactive 分层。正文空态与底部禁用发送清楚可辨。 |
| 02、03 | 修订 1 的 Field notes 在群区域按标题和内容排列。修订 2 的 Trail journal 放在独立白底区域，地点时间完整，未遮挡导航或输入。 |
| 04、05、06 | 显式默认时显示 Follow group，撤权时显示 Inactive，无残留来宾。恢复时重新出现 Trail journal，聊天消息、Sent 和 Message details 在其下独立可读。 |
| 07、08 | 修订 3 的 Echo 预览位于群区，命令和一条回复各有独立气泡。Poll 命令及“午餐 · 米饭 / 面条”原文可区分，从该原文进入详情。 |
| 09 | 详情弹窗依次显示原文、带标识的插件预览、横线、宿主问题及两项零票。未选时没有确认控件，返回操作与投票区分离。 |
| 10 | 触点 (240,492) 在面条项内。勾号、Selected 和选中色共同表明选择，双方仍显示零票。单独出现 Confirm vote，第二触点 (240,567) 在该按钮内，两次均在预览区之外。 |
| 10b | 原文下明确写 Vote unconfirmed，随后为插件 ID、原版本和分行的完整摘要。Close 清晰，预览、选项、票数、确认和重试均消失。未显示已计票、加载失败或失权。清单为 schema、awaitingVote=true，两次触控，无个人投票结果与汇总。 |
| 11 | 关闭 10b 并从同一条消息重开，出现 Your vote was counted，米饭 0、面条 1，选项只读，无二次确认。清单中 awaitingVote=false、COUNTED、canVote=false，触控总数仍为二。 |
| 12 及 reference | 失权后明确提示 Interactive view unavailable. Original text retained.，保留原文、版本、引用和关闭操作。无汇总或交互。清单为 poll HTTP 403，区别于 10b 的回执不明。 |
| 13 | 恢复授权重开仍为只读 0 / 1。Java 画面与 11 哈希相同，恢复的先后关系依据运行步骤。 |
| 14 | Cold AI 14 / 0.8，简体中文，原文、预览、已计票提示、数字和返回群视图可读。 |
| 15 | Warm Creative 22 / 1.2，日语，大字标题、结果、选项和返回均未重叠。底部插件元数据延至滚动区下方，未实拍该字号下滚动后的完整引用。 |
| 16 | Warm Creative 16 / 1，英语。与 11 的颜色不同，布局、返回及汇总语义一致。 |
| 17 及 reference | 暖色英语 16 / 1。实例升级到 1.0.1、修订 2 后原详情收到 403。仍可阅读 1.0.0、原文和原摘要，无新版交互。12 和 17 的引用已在屏内，各自补图与主图相同，不重复计状态。 |

各后端的 packages 与 11 个 steps 均与同端 E1 Web、Desktop 及原正式 Android 收据一致。两类纯 UI 在各步的六项后台计数均为 0，调度资格为否。各端 Echo 最终 3 次执行、1 项动作，Poll 3 次执行、2 项动作、1 份私有记录。每端 observer.vote 含唯一 accepted，群主未投、读到 [0,1]。每端 16 条受限视图观察均只列 ui/ 文件并关闭网络、文件、内容、DOM 存储和第三方 Cookie。关联运行记录支持界面判断，截图本身不证明事务、权限、隔离或幂等。

## 历史依据与未决问题

- `spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/architect-mobile-4af9abf4.md` 的 SHA-256 为 `535041775f157fb2ecb0a84d2c9e533cd5fc0050f98ca8ab0ac6374f4c270c82`。其引用的历史索引已收录在 `spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/gui-prior.md`，SHA-256 为 `4b7eb3470659cf02e43f7d6f05e09f7a7d98073233ae527fab0654ab7647610a`。两份均重核。相较上次审批，主源码只涉及 Poll 请求阶段、ViewModel 与详情错误文案映射。登录、好友、设置、普通文本状态、离线历史、Sync 和未变群组件沿用旧审批限定范围。未改的群等待 Verifying… 另核 `spec/progress/evidence/LOOP1-PLUGIN-UI-001/host/gui/mobile/3d86bad98a6a62166842e2c30fbe3f4579bdefaa/captures/03-loading.png`，SHA-256 为 `98bed69bc2196df8f2451d5a562a64e9fc611effe9956b11f16d93bc40335932`。本轮新批准全部以新正式集为准。
- 10b 仅实拍英语下的损坏回执。网络超时、丢失响应、显式原请求重试、409 冲突、详情加载中和等待计票的瞬时画面未单拍。受控仪器和阶段文案测试只作行为参考。14–16 展示已计票布局，不据此声称实拍了三语未确认状态。
- 同一证据根 `failed/` 保留 go-1、go-2 冷启动导航配置失败，分别 91.238、69.638 秒，退出 1，无图。java-1 和 java-2 分别 343.679、346.247 秒，退出 1。各 9 张中断原图的清单和哈希已核对，均未计入正式集。两轮均停在 selected，未按确认，Echo 有 1 次领取、1 项动作、0 次成功执行，Poll 为 2 次执行、1 项动作。java-2 两次只读采样均在 Core 见 Corrupt Plugin Host response，位置含 WasmDispatch.java 第 282 行。两份采样哈希均为 `02895b1a2465b871fca3e27e2b1a82b4b240cc777916a0ecafff9babe8384252`。现场未触发回执替换，无法由这些计数断定根因，第三轮成功未排除交付风险。

## 只读核验命令

外部 Recorder `R-ARCH-MOB-E1-855a6ad6`，父运行 `R-FIX-01a29629`。以下为命令结束事件，单位毫秒。Python 只读检查使用 `python -Xutf8 -B -c`，完整参数在对应前一开始事件。view_image 逐张查看不计入命令耗时。

| 事件 | 命令或检查 | 耗时 | 退出 |
| --- | --- | ---: | ---: |
| 9、11、13、15 | `git status --short --branch --untracked-files=all`、`git diff HEAD`、`git log -5 --format=%H %s`、`git rev-parse --show-toplevel HEAD` | 117.283 / 85.564 / 51.318 / 40.988 | 均 0 |
| 17 | `python -Xutf8 -B tools/verify_frozen_architecture.py` | 177.346 | 0 |
| 19 | `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 28987.489 | 0 |
| 21、23 | 读补测清单、失败记录和采样，核对运行驱动、改动范围 | 93.225 / 211.127 | 均 0 |
| 25 | Python 经 `git cat-file --batch` 核对 73 份文件，含 40 张正式图、18 张中断图、正式收据与清单，比较三端步骤及历史索引 | 560.944 | 0 |
| 27、29 | 重算两份 APK，核对 E1 源码差异、回执替换条件、恢复路径、独立计数和旧图 | 370.890 / 113.755 | 均 0 |
| 31 | `git diff --exit-code 43d3702480e95b4160353700c197e66bc482eefc 855a6ad674aa5c818b1ae085d7dd37e59d5dc972 -- clients backend plugins tests deploy contracts spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/mobile/driver` | 60.709 | 0 |
| 33、35 | 复查工作树、分支、根目录和 HEAD | 195.620 / 69.382 | 均 0 |

后续如改动影响这些画面或状态，应重新采集并审批。此结论不处理 Java 间歇故障，不代替产品双审、托管 CI、受保护集成、主线验证、同步或 S4 Gate 判定。
