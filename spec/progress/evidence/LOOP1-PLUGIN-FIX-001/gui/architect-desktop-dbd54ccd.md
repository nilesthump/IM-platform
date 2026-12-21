# LOOP1-PLUGIN-FIX-001 · Windows Tauri 独立视觉审查

**Architect Approval · PASS**。2026-12-21，独立 Desktop Architect `/root/architect_tauri`。我以全新上下文只读审阅 34 张最终原始 PNG，未参与实现、修复、采集、常规独立审查或错误处理专项。此次批准限于下述两个后端所用的 Windows 构建和在线群聊、消息详情切片。依据为 `spec/acceptance/client-gui.md`、任务卡、冻结正文 §6.5、§8.2、§9.4、§20 与 ADR-0019、0020、0022。未重跑客户端或修改仓库。

## 绑定的候选与截图集

- 分支 `task/LOOP1-PLUGIN-FIX-001`，首次检查已分配 Git 根 `H:/.codex/worktrees/u/IM-platform` 的 HEAD 为 `dbd54ccd7cb25d4b9888ddfef9fcb4af288f16b6`。暂存区、工作区和状态列表均无变动。唯一任务为 active。后续观察到干净 `cc1704fe6d77f5e079739259879efafa293d528d`，增量仅有 Android 测试和采集脚本。以下结论固定按原候选的 `git show` 字节核对。
- 构建源 `0921af560126631e0d2a2b1c108fa45365c21b64`，最终采集源 `37491d112e48659b942cd435b4dbeeca0dbd418a`。构建源至候选的 clients、backend、plugins、deploy、contracts、tests 无差异，采集源至候选的 Windows 驱动无差异。候选 `clients/desktop` 树为 `7cd184d8703db853167a816ff22d8ae34d62c9ef`，`clients/shared` 树为 `02067db7ae3040926ec1cfac35d3c8911651bb28`。桌面与共享代码来源为 `c3e502b1e337deb83db1fb2ce138b7512dc5ff1b`。
- Windows 11 26200，x86_64-pc-windows-msvc，应用 0.1.0，Tauri 2.12.1 release、React 18.3.1、WebView2 159.0.4402.72。已从保留的 `im-client-storage.exe` 复算 SHA-256 `e16ebfe4245631569fb74a0be012c0be47f8b3a69f74c53ab6935ba713561abb`，与两份最终及三份失败清单一致。使用独立测试应用标识和 localhost 测试端口，原始与隔离资产摘要见 build 字段。驱动核验目标进程和窗口，通过 UI Automation 操作宿主，PrintWindow 采集完整原生窗口。
- 下表相对于 `spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/desktop/37491d112e48659b942cd435b4dbeeca0dbd418a/`。每份 JSON 的 captures 数组为本决定逐帧引用的完整文件名、SHA-256、配置和窗口观察清单。我核对了 34 张图的文件集合、PNG 尺寸 1942 × 1273、工作树与候选 Git 对象及清单哈希。所有最终截图均为 en，中文为夹具内容。只见受控项目的 Rowan、Alice、测试昵称和标识，未见凭据、令牌、私人数据或其他成员的投票明细。

| 后端 | 逐图清单和运行收据 | 清单 SHA-256 | 受控群与目标消息 |
|---|---|---|---|
| Go | `go/verified.json`，17 张 | `c35e0d670070b44f87be9a06d0f9f24543324d2e5d04f293c9d764f893bdb92a` | `7a46bada-ced8-46e1-8655-bc952362d62e`，`bba28655-3b83-4759-9b2e-a77fcd00d10d` |
| Java | `java/verified.json`，17 张 | `77b53316262ad1c6badd1e29c764a4a1cab01308b7d4837eb683c87fc930d722` | `c2d0e24d-9836-4afd-af22-ab8ac6097d33`，`a87b5361-d2af-4cd2-8c1c-bdaf380331af` |

## 逐页与逐状态决定

我依序对照了两组每个同名原图。以下各行均在两个后端通过，差异与证据限制在对应行注明。

| Chat 中的页面与帧号 | 视觉结果 |
|---|---|
| 主窗口、群列表与空会话 01 | 三栏清楚分出宿主导航、会话列表、内容区。当前群与标题的短标识一致，空会话次序可不同。Inactive 与修订 0、空消息提示、Online 和输入区同时可辨。未出现来宾或假消息。 |
| 群视图 02、03 | 修订 1 的声明式 Field notes 和 Morning walk 有清楚的标题层次。修订 2 的自定义 Trail journal 与 Creek crossing / 09:30 只占群视图区。两者都保留版本、默认切换、导航、空态及编辑器。 |
| 默认切换与检查中 04 | 两图的 Follow group 都有清晰焦点环，来宾已移除。Go 已显示 Default view 和修订 2。Java 画面显示 Verifying…，采集前读到修订 2，实际窗口标签列表为空。驱动对此帧等待的是 Follow group 按钮。Java 图证明切回默认和复验中的界面，不据此声称此刻画出了稳定的修订文字。 |
| 自定义失权与恢复 05、06 | 撤回 PUBLIC 后两端都显示 Inactive、修订 2，来宾内容消失。恢复后重新出现 Trail journal。普通消息 Morning walk.、本人身份、Sent、详情和会话摘要可读。 |
| 群 Echo 07 与投票文本 08 | 修订 3 的 Echo 区和消息流分开。两图组各见一次 /echo Hello 和一次 Echo: Hello 气泡。第 08 帧的 /poll 午餐 后出现完整的“午餐 · 米饭 / 面条”，列表预览一致，详情入口紧邻该消息。顶部 Syncing… 与连接状态能分辨。 |
| 已提交消息详情 09 | 进入 Message poll 后有 Back to group view，消息视图修订 1、v1.0.0 和群修订区分明确。来宾预览下方由宿主呈现单选提示和两项零票。气泡、详情焦点、插件 ID、原版与渲染器摘要可核对。 |
| 选择与确认 10 | 勾号、选项加粗、焦点和 Selected · 面条 同时出现。两个计数仍是零，Confirm vote 单独出现，与聊天 Send 分开。选择不依赖颜色。 |
| 计票成功 11 | Your vote was counted 配合米饭 0 votes、面条 1 vote。确认按钮消失，两项保持可读，UI Automation 记录均已禁用。没有公开其他成员的选择。 |
| 失权失败及恢复 12、13 | 撤回 TEST 后交互区和计数消失，返回群 Echo。原消息下明确显示 Interactive view unavailable. Original text retained.，有文字说明，原文、原版和摘要仍在。恢复并重新打开详情后回到已计票且仍为 0/1，无再次确认按钮。 |
| 最小字号与间距 14 | Cold AI 14/0.8。投票题、两项、计数、回退文字及原版引用在紧凑排版下仍可辨，焦点清楚。 |
| 最大字号与间距 15 | Warm Creative 22/1.2。列表标题换行，票数和选项无重叠，返回按钮、原版和换成两行的长摘要均可读。列表停在底部，详情上部及气泡需上滚，会话预览保留原文。 |
| 双主题同尺寸对照 13、16 | Cold AI 与 Warm Creative 的 16/1 对照保留品牌、导航次序、宿主操作区、会话和输入区，蓝色与暖色主题下选中、焦点和票数语义一致。来宾预览保留白底。部分画面顶部为 Syncing…，其余为 Up to date，投票结果一致。 |
| 换版后的失败回退 17 | 升级收据为 Poll 1.0.1、实例修订 2，页面回到 Echo、群修订 3。旧消息只保留原文、失败提示和原版 1.0.0 引用，旧投票和确认控件均无残留。 |

历史区按驱动滚到最底部，07–11、13、14、16 的上沿会切到历史行的局部文字，15 只露出部分详情。已核对 `poll_controls.ps1` 的滚动动作与 `clients/desktop/src/ui/style.css` 的独立滚动容器，未见宿主投票或输入控件被遮住。未据此声称全部历史可同时阅读。加载观察限 Java 04 的复验和实际展示结果，未单独拍到投票提交中、回包未知、重试或详情短暂加载的每个中间帧。本次英语界面审批不证明另两种语言的新增投票排版。

## 复现、计数和失败保留

精确环境、参数及分步操作见 `spec/progress/evidence/LOOP1-PLUGIN-FIX-001/product/gui-verification.md` 的 Windows Tauri 节。按该节打包后运行 `python -Xutf8 -B spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/desktop/driver/poll_desktop.py <go 或 java> <构建目录> <新输出目录>`。在临时项目使用群主配置和 Rowan 的 Chat 实例依表操作。两份清单的 packages 和 steps 逐项相等，亦与对应的本轮 Web 成功收据一致。每组 10 个不同的来宾目录，同帧至多一个可见来宾，收据均记载已释放。两类纯 UI 在各步骤六项计数全零，观察窗口前后 TCP 计数相同。最终 Echo 为执行 3 次、Action 1 条，Poll 为执行 3 次、Action 2 条、私有记录 1 份。这些计数来自配套收据。视觉证据不证明事务、授权、隔离、服务端去重或 ACK。

核对采集者 `R-FIX-Desktop-01a29629` 事件 21、27、37、49、58、69。打包 64.852 秒退出 0。Go 首次草稿读回不一致 100.232 秒退出 1，第二次 TLS 初探失败 16.166 秒退出 1，第三次 186.736 秒退出 0。Java 首次在选择与确认之间的计数检查超时 151.067 秒退出 1，缺逐实例结果，原因未定。原 SHA、EXE 和相同断言新项目复跑 224.177 秒退出 0。失败记录位于 `spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/desktop/failed/` 的 go-1、go-2、java-1 各自 failure.json，已分别核对 5、0、9 张原图的字节与尺寸，均不纳入批准集。

## 旧图的引用边界

PR133 实际主线至 PR138 的 Desktop、shared 无差异。PR138 至本候选，Shell 仅将群宿主传入会话与消息组件，新增样式限消息插槽和 Poll，三份语言各增加 18 项投票词条，旧文案语义保持。原生通知、托盘、好友和设置等界面没有本轮展示变动。此前审批仅作下列未变部分的对照。已复核历史索引中 20 项 Windows 图片的 SHA-256，包括两张同哈希的 B-retry 与 B-sent，不能据此证明两次独立状态转换。

- `spec/progress/evidence/LOOP1-PLUGIN-UI-001/host/gui/desktop/0f84cc8f7c261e5569f0ebea43196ff02c718acd/architect.json`，SHA-256 `8105ae9b3a339e03edc64db3d91b0463d03f2b885dc73a604ed4b2d3cbc3d2d9`。仅对照主窗口、已有续期提示、离线历史和 Sync。
- `spec/progress/evidence/LOOP1-CLIENT-I18N-001/accepted-20261013/independent-hash-inventory.json`，SHA-256 `05761929bd61f963cebdcce7ca52c11a9217e4d51e61cb348ff829ea97005fc7`。沿用修复后的登录、状态与设置，较早的好友、AI、Plugin 仅对照主体，排除旧 Online 栏。英文托盘补图只作原生外观对照。
- `spec/progress/evidence/LOOP1-CLIENT-UI-REF-001/accepted-20261011/independent-architect-hash-audit.json`，SHA-256 `c028797d0098e5b3ab8df37b1808aae60fb099cf9f82fcd8999c1c31a69fc2a0`。仅对照会话失效、普通文本发送状态与托盘。已安装原生通知对照 `spec/progress/evidence/LOOP1-CLIENT-GUI-001/win20261008/raw/native-notification-candidate-1.png`，SHA-256 `85ca0a51ad84ba852a6d9150244e685f2b49f6af78fd803dd70a94f9271f4535`。
- `spec/progress/evidence/LOOP1-GROUP-001/product/completion-20261106/receipt.json`，SHA-256 `7ffe8e0f113cdb1239440486c0c832c4d7ecda9e7267ccc6cd0a4f77b06e55c8`。仅对照既有建群选人。

旧图不承接本轮群视图、可信点击、详情、加载、撤权、投票、恢复或换版。workspace 续期时待核实投票身份的传递需由行为验证和独立产品审查核实。

## 独立核查记录

研究运行 `R-FIX-ARCH-DESK-dbd54ccd`，父运行 `R-FIX-01a29629`。下表时间为记录器所测的命令执行时间。各脚本的完整参数见对应事件前一条 command_started。原图用只读查看工具逐张直接查看，未编辑，工具本身不提供进程退出码。

| 命令或观察 | 秒 | 退出 |
|---|---:|---:|
| `git status -sb`、`git diff`、`git diff --cached`、`git log -6 --oneline`、`git rev-parse --show-toplevel HEAD` | 0.073、0.056、0.032、0.031、0.028 | 各 0 |
| `python -Xutf8 -B tools/verify_frozen_architecture.py` | 0.114 | 0 |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 24.233 | 0 |
| `python -Xutf8 -B -c` 事件 31、33，逐文件 git show、哈希与尺寸、构建和两组清单核对 | 0.755、1.993 | 各 0 |
| 同一 Python 入口，事件 35、37、39，旧图哈希、差异、驱动、样式及历史批准边界 | 0.799、0.439、0.376 | 各 0 |

首次注册前将研究目录参数置于子命令之前，解析退出 2，外层退出 1。改为先给出子命令，随后成功注册并开始记录。事件 31 的只读筛选表达式有 Python 转义警告，独立哈希断言事件 33 正常。本次基线未观察到生成物引起的失败。无仓库改动、推送或同步。任何影响上述画面或相关产品状态的变化均须重新截图和审批。仍需完成独立产品双审、对应提交的托管验收、受保护集成及实际主线核验与安全同步，S4 保持 OPEN。
