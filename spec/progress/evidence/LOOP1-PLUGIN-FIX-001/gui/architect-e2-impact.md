# LOOP1-PLUGIN-FIX-001 · E2 对三端 GUI 证据的影响

**PASS，按原决定的界面和构建范围引用 E1，无需重拍。** 三端都保留了投票回执缺少字段后显示“投票结果未确认”、重开原详情再显示“已计票”的路径。E2 改变了部分网关及进度故障的状态选择。这些新输入使用既有界面，未给已拍场景增加新状态、文案、操作或布局。**未实拍 502、网络中断或超时。** 旧图仅证明 E1 真实运行中拍到的状态，不证明 E2 网关曾在现场发出 502，也不作为 E2 新构建的运行截图。

2026-12-21 UTC，/root/architect_edge 独立核对增量。我是此前 Web 视觉审批人，未参与实现、修复、驱动、采集或本候选的产品双审。原桌面审批人为 /root/architect_tauri，原 Android 审批人为 /root/architect_mobile。本次直接重新查看三端 Go 和 Java 共 12 张关键原图，复算全部 112 张正式原图的 SHA-256，未编辑图片或重新启动三端采集。依据 spec/acceptance/client-gui.md 的旧图引用规则、当前卡 GUI Matrix、冻结正文 §6.5、§9.4、§20 及 ADR-0022。本决定仅涉及证据影响，任务仍在 review，S4 OPEN。精确最终候选的常规独立审查、错误处理专项、托管验收、集成与同步另行判定。

## 固定范围

分支 task/LOOP1-PLUGIN-FIX-001。比较 a51b04229117beba13dc6ff5cc6b7ed6b667846b 与 d83db345b7c3f17e1dd6716b1b1e60a9cb150354。已核对分配的 Git 根。实查工作树为 ffc6a2b3bc0e6a9a50780a0544803552ffe29437，前后状态均干净。它在 E2 之上只改了 spec/progress/current.md、spec/tasks/review/LOOP1-PLUGIN-FIX-001.md 及本任务 product/verification.md。代码、收据与图片按 E2 的 Git 对象固定。最近已接受主线为 PR138 的 9bf6e7b2302c030b6bb7c77d72ac22abba92525e。

E2 与前一候选只有以下五处变化。各端表列 E1 采集源至 a51b0422 的对应客户端、共享层、两后端、部署、契约、样包和 tests/clients/group 均无差异。

- clients/shared/plugin-sdk/src/poll.ts 调整已发出投票后仍待确认的故障集合。明确的 POST 400、401、403、409、500 清掉当前发送标记，409 仍走原冲突处理。提交前 502 不进入未确认。提交后空 502 或回执后进度查询 502 使用 poll.unconfirmed。403 优先进入 poll.unavailable。
- clients/mobile/app/src/main/kotlin/im/platform/client/plugin/Poll.kt 按明确的 POST 失败码清除 awaitingVote。该端 ui/components/Poll.kt 仅改 pollFailureLabel 的原因映射，保留失权优先和提交前加载失败。MessagePoll 的 Compose 组件树未变。
- tests/clients/group/host.cjs、clients/mobile/app/src/androidTest/kotlin/im/platform/client/plugin/SurfaceChecks.kt 增加受控响应和恢复断言。没有改实拍驱动、布局、翻译、字号、间距、导航或呈现资源。

## 原批准集与哈希

下列相对路径从 spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/ 起算。每个采集目录下分别是 go/ 与 java/。Web 用 browser.json 的 screenshots，桌面用 verified.json 的 captures，Android 用 captures/manifest.json 的 screenshots。Web 与 Android 的清单分别匹配同目录 verified.json 的 browserReceipt 和 manifestSha256。已逐项对照原审批中的收据、清单、构建与关键原图哈希。两种后端使用各端表列的同一构建，以下均为 E1 哈希。

| 原决定与采集目录 | 原审批文件 SHA-256 | 原构建 SHA-256 |
|---|---|---|
| architect-web-e1.md · web/78b648d5d4360a316613c8f9f1580f1f7ca1cd25/ | 27693921a40c3730cd6fa548ef4c9018bdc8aeb7f5faa9092520a0addee76a8b | 833c2b8290cdb0df84d92085d489d012b697df0287cd9c0750af6c7becce3641 |
| architect-desktop-e1.md · desktop/ea62dc21f8955efb6ecf60054ceaeb38729d817f/ | 962d1326444a58bf9926f859a100b9d161ebb8428408212e52a4f20f4d551f80 | 9255ead06dafbee6278040d988158a223355ec147354aaff7ea7e848f20984f8 |
| architect-mobile-e1.md · mobile/43d3702480e95b4160353700c197e66bc482eefc/ | 9d539312d0788e69548bdfcb991220c5b3731352f68a546afc0a698b4ee56771 | c9e4d8460e16dd1737b0a7478c1ba4fe66a9054167604ed472e6eb73f9e9bb66 |

| 原图目录与群前缀 | 10b-unconfirmed.png SHA-256 | 11-counted.png SHA-256 |
|---|---|---|
| Web go/ · a7bf1f05 | c142efdbc120a4d568fe742c343faea02e412277272c1c884e0eb8b0d09370c9 | 4c22f7066cb3546c5a9d3885b8a6b4efd85fc0c7c3824d613e7b952a2a04f311 |
| Web java/ · 286724a6 | 32deb7ad01461c19f934a5b65a4e5d2338968bb72e7a38120b43f3826ad8b018 | afcdeecd2c905562628c29c110b25d1b6b95822440e8e236e2a7ee15a38c6ce7 |
| 桌面 go/ · 86e0b102 | 910dffbd68f5b71635d4e121e7f9658ba77ade58f29d2e9bf4cb68ac0085d784 | a258e4a95f799ddd42c230ac1a3830fa49e46c254afeb2a998c95860f217b83e |
| 桌面 java/ · f23fa262 | 9026214d4e0344db6c4b1a5ce74f71cead9c3736a78266cbe377751a6fb8865b | 913dda3fe0e5d7f95de7644ea8223663d9aa7460bd4d2e7f07f52b674aacd91a |
| Android go/captures/ · 5c872c1b | 2ce5285e413205e6522a0cdd42f1294a264b41258dc9da1f02f7666fe0c82eec | c116befe97982744468cce21eaad33016a4129a8c42aff045a8e394f5ec44d12 |
| Android java/captures/ · 2980a6e1 | e9e1bfd6090538b4d19bd68c7f3326bf771ebb0fd9d501e969cb8a40f966a9c4 | ccd428eadba5d923223d36eaff157dd9a74e6f8d3e0d1be4665d19f71a231546 |

六份 verified.json 的 11 步均为 declarative、custom、revoke、restore、echo、poll、selected、counted、withdraw、restoreVote、upgrade。按 `json.dumps([r['packages'],r['steps']],sort_keys=True,separators=(',',':')).encode()` 重算，六份 SHA-256 均为 74161efd515b1707fb63be831a5e11b88cff2ef32032acfa697f99e4ab82e4d5。核实每个 observer.receiptFault 均对应其专用群的投票 POST，上游 200、代理交回 {}。10b 插在 selected 与 counted 之间。六份 observer.vote 均只有一个 accepted，汇总 [0,1]，旁观者 NONE。后端事实取自收据，不由图片推断。

## 界面影响决定

- **Edge，18 × 2 张可沿用。** 200 空对象解析仍报 wire。共享 host.ts 在发出后以 awaitingVote=true 交给 pollFailure，Messages.tsx 在原详情位置显示 failure.status 的译文。10b 中第 5 条消息 Confirmed 与单列红字 Vote unconfirmed 并存，原文、原版本与摘要完整，上方回到 Echo。11 重开原详情，投票区显示 Your vote was counted、米饭 0 和面条 1，不再显示确认按钮。
- **Tauri WebView2，18 × 2 张可沿用。** 共用上述 wire 与状态键路径，桌面 Messages.tsx 同样保留原始原因并按显示键取文案。10b 在 Sent 下方、原引用卡上方单列红字，群区域回到 Echo，选项消失。11 重新出现 Poll，两个选项均禁用，汇总 0、1，无第二次确认。与两份窗口观察一致。
- **Android API 37，20 × 2 张可沿用。** 200 空对象仍报 schema。WorkspaceViewModel 将 awaitingVote 传至 PollPanel，MessagePoll 显示同一错误行。10b 的消息详情弹窗保留原文、版本、换行后的摘要和 Close，不展示票数。11 重开为 Message poll，COUNTED、canVote=false、汇总 0、1，触控累计仍为二。清单同一 message，awaitingVote 从 true 变为 false。两组各含两张原引用补图。

三端正常选择、已计票、原文、回退、恢复及插件装载路径均未改。12 撤权及 17 换版拒载仍优先显示不可交互且保留原文，Web 和 Android 原清单分别为 http-403 和 poll HTTP 403，桌面两组观察均为 “Interactive view unavailable. Original text retained.”。13 恢复、14–16 两主题与字号间距极值不经过新增故障输入。中英日三种 poll.unconfirmed 文案与原版完全相同。保留原审批对大字号滚动、较早失败迭代与未拍场景的限制。后续改变已拍输入的状态、显示或交互时须重新采集并审批。

## 只读验证

子运行 R-GUI-E2-D83DB345-01a29629。内联核查脚本采用 python -Xutf8 -B -c，保留于对应命令事件。所有下表命令退出码均为 0。直接查看原图使用 view_image。

| 命令或核查 | 事件 | 耗时秒 |
|---|---|---|
| 核对冻结正文、历史 PDF、批准链、治理和验收输入 | 4–5 | 0.129 |
| git status --short --branch、git diff HEAD、git log -7 --oneline | 6–11 | 0.107、0.068、0.037 |
| git rev-parse --show-toplevel、git rev-parse HEAD | 12–15 | 0.030、0.028 |
| python -Xutf8 -B tools/verify_frozen_architecture.py | 16–17 | 0.166 |
| pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance | 18–19 | 28.223 |
| git diff、git show 核对五处变化、三份审批、原收据及显示逻辑 | 20–27 | 0.264、0.435、0.413、0.810 |
| git cat-file --batch 与 git show 校对 112 张 PNG、清单与六套步骤 | 28–29 | 1.301 |
| 复核宿主、Compose 及受控验证入口 | 30–31 | 0.406 |
| python -Xutf8 -B tests/clients/group/verify.py | 32–33 | 7.483 |
| git status --short --branch、git rev-parse HEAD | 34–37 | 0.182、0.048 |
| 核对三语资源、状态传递、Android 验证输入及结果摘要 | 38–39 | 0.230 |
| 逐项比对决定引用的 21 个 SHA-256 与原审批和核验记录 | 40–41 | 0.208 |

本地复跑群宿主测试通过，覆盖 Web 和桌面受控空 502、提交前后区分、原请求及重开。Android 引用 ffc6a2b3 的 product/verification.md 中受控模拟器回归，本次未重跑模拟器。核对外部 android-build-e2/inputs.txt 和 verifier/result.json 的 SHA-256 分别为 5a093a6ea52eadd8c46cc79bce801b0b3a1d9fdddca927eabbfb2a269a0a2274 和 d706036a310f2b6de35702f129ace5aa02610503155098955a9b65ee79cc7f50，与记录一致。本人未写工作树或远端，协调人收录决定。
