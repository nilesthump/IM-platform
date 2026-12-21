# LOOP1-PLUGIN-FIX-001 · Windows Tauri E1 视觉复审

**Architect Approval · PASS**。2026-12-21 UTC，独立桌面视觉审查者 `/root/architect_tauri`。我也负责上一轮 Windows 视觉审批。未参与产品实现、修复、驱动开发、采集、常规独立 Review 或错误处理专项。此次重新直接查看 Go、Java 共 36 张原始 PNG，核对驱动、构建、清单和行为记录，未启动客户端重拍。依据 `spec/acceptance/client-gui.md`、本任务卡、冻结正文 §6.5、§8.2、§9.4、§20、ADR-0019、0020、0022 与 `contracts/http/poll.openapi.json`，批准范围仅为下列构建的在线群聊与消息详情画面。

## 候选与正式证据

- 任务分支 `task/LOOP1-PLUGIN-FIX-001`。审查对象固定为 `569c91af55e2077ef142f434a987c615e7ae75d0`。开始时附加工作树根匹配，HEAD 为该提交，`git status -sb` 仅分支，工作区与暂存区差异均空。审查中 HEAD 前进至 `43d3702480e95b4160353700c197e66bc482eefc`，复查仍干净。两点间只有 Android 的 SurfaceRuntimeInstrumentation.kt 和 mobile_capture.py 变化。以初始 SHA 的 Git 对象及与其字节相同的窗口原图裁决。
- E1 修复 `a11717377e131d82e8052943eb7d92eb22b4233f`，采集源 `ea62dc21f8955efb6ecf60054ceaeb38729d817f`。采集源至审查对象在 clients、backend、plugins、tests、contracts、deploy 及本轮桌面驱动无差异。审查对象的 `clients/desktop` 树为 `809094db44fd70e8188d120f8fb9c4d2c7507d73`，`clients/shared` 树为 `01a5cc85ed33dce36939d4d32838c70bac05875b`。
- Windows 11 26200、x86_64-pc-windows-msvc、应用 0.1.0、Tauri 2.12.1 release、React 18.3.1、WebView2 159.0.4402.72。复算保留的 `im-client-storage.exe` SHA-256 为 `9255ead06dafbee6278040d988158a223355ec147354aaff7ea7e848f20984f8`，与四轮构建字段一致。隔离标识 `im.platform.chatqa1fbd020f03d3`、localhost 端口 65057，端点资源前后摘要见各清单 build。UI Automation 操作真实宿主控件，PrintWindow 采集 1942 × 1273 原生窗口，语言 en。
- 本文路径以仓库根为准。任务证据根为 `spec/progress/evidence/LOOP1-PLUGIN-FIX-001/`，新图目录为其下 `gui/desktop/ea62dc21f8955efb6ecf60054ceaeb38729d817f/`。只接受下表两份清单各自 captures 的全部 18 张图。文件名、SHA-256、UTC、主题、状态和窗口资料逐图见清单。我核对了清单与 Git 原始字节、全部原图尺寸和摘要。表内均为 SHA-256。

| 新图目录下的清单 | 清单 | 10b-unconfirmed.png | 11-counted.png |
|---|---|---|---|
| `go/verified.json` | `46d8adae6109cc8457df98ae191576bba841434824bcc03a800c7948a8eb1de1` | `910dffbd68f5b71635d4e121e7f9658ba77ade58f29d2e9bf4cb68ac0085d784` | `a258e4a95f799ddd42c230ac1a3830fa49e46c254afeb2a998c95860f217b83e` |
| `java/verified.json` | `9e60f99bd76c807d552e748c0f60570999d1e68edfc343450166a7d339b9c9ad` | `9026214d4e0344db6c4b1a5ce74f71cead9c3736a78266cbe377751a6fb8865b` | `913dda3fe0e5d7f95de7644ea8223663d9aa7460bd4d2e7f07f52b674aacd91a` |

## 逐图决定

两套后端各逐张查看。左栏为主导航和账号，中栏为会话列表，右栏依次是当前群、受限展示区、消息历史与输入框。Go 群 86e0b102，Java 群 f23fa262。初始群在列表中的次序不同，均有选中底色、群号和右侧同名标题。消息出现后两组会话预览都跟随最新原文。只见测试身份 Rowan、Alice、临时群及测试消息，无口令、令牌、私有投票记录或桌面其他窗口。01–13 含 10b 均为 Cold AI 16/1。

| 页面与图号 | 双后端观察及评价 |
|---|---|
| 群聊 01–03 | 01 的 Inactive、Revision 0 与空列表提示 A fresh start、输入区层级清楚。02 修订 1 的 Declarative 把 Field notes 与 Morning walk 区分开。03 修订 2 的 Custom 将 Trail journal 与 Creek crossing / 09:30 限在独立白底区域。版本、默认视图入口始终由宿主显示。 |
| 默认、失权与恢复 04–06 | 两张 04 本轮均实见 Default view、Revision 2，Follow group 焦点框完整。05 撤回 PUBLIC 后为 Inactive，保留修订 2 和 Default view 入口，无来宾内容。06 恢复 Trail journal，普通消息 Morning walk.、发送人、Sent 和详情无重叠。 |
| Echo 与文本回退 07–08 | 修订 3 的 Echo 显示命令与结果，历史中命令、回显分行。08 可直接读到 /poll 午餐 和“午餐 · 米饭 / 面条”，详情尚未打开，无提前出现的票数或确认键。右上可见 Syncing…，与群连接状态分开。 |
| 消息投票 09–10 | 09 勾选前 Choose one option，两个选项均为 0，右上 Back to group view 可见。10 面条有勾、强调、焦点框和 Selected 文案，票数仍为 0，另有 Confirm vote。选项与确认分开，原文和引用仍在下方。 |
| **坏回执 10b** | 两组均回到群 Echo。在原气泡的 Sent 和 Message details 下方、引用卡上方，单独一行红字 Vote unconfirmed，清楚表达投票结果待核实。原文、原始 1.0.0、插件 ID 和 renderer 摘要完整。无旧票数、选项、再次确认或重试入口。文字本身足以区分状态。 |
| **重开 11** | 关闭并从第五条原消息重新打开详情后，顶部回到 Poll，显示 Your vote was counted，米饭 0、面条 1。原文与详情仍可对照。两个选项均由 UI Automation 报告为禁用，确认键消失。 |
| 撤权 12、恢复 13 | 撤回 TEST 后回到 Echo，投票及计数消失，消息下明确显示 Interactive view unavailable. Original text retained.，和 10b 的待核实提示可区分。恢复后重开，仍为已计票 0/1，无重复提交入口。 |
| 冷色最小值 14 | Cold AI 14/0.8 下导航、返回、双列选项、原文和完整引用仍清楚。历史顶缘只露出上一条的部分操作行，当前消息未被截断。 |
| 暖色最大值 15 | Warm Creative 22/1.2 下会话名、说明和长摘要正常折行，返回入口、票数和输入框无碰撞。历史停在底部，原气泡及 Plugin 标签需向上滚动，列表原文预览仍可见。未把这一帧认作同屏可见完整原文。 |
| 暖色常规 16、换版 17 | 16 恢复 16/1，详情有暖色焦点圈，气泡与结果同屏。17 按记录 Poll 已到 1.0.1、实例修订 2，界面回到群 Echo 修订 3。历史保留旧版 1.0.0、原摘要、原文及不可交互提示，无旧投票控件。 |

普通字号一些历史首行的姓名顶缘随滚动裁切，最大字号时尤需滚动。核查 `clients/desktop/src/ui/style.css`，消息区独立滚动，引用允许换行，宿主主操作不受遮挡。来宾白底和宿主暖色有区别，展示区边界清晰。未发现阻断上述画面的视觉问题。未单拍投票加载瞬间或网络超时，不以同步提示、旧版图或坏回执代表这些状态。

## 行为核对与证据边界

`clients/shared/plugin-sdk/src/host.ts`、`poll.ts` 和桌面端 `surface.ts`、`Messages.tsx` 的变化将提交期间的特定故障与 403 分开，状态由宿主输出。对照 `tests/clients/group/poll_runtime.py` 和本任务 `gui/desktop/driver/poll_desktop.py`，仅按一次确认。Caddy 对本群投票 POST 的上游 200 回执返回 `{}`，两组 observer.receiptFault 记录各自规则摘要。数据库断言及另一账号 GET 对应一次 accepted、单票、record_vote 收据、私有记录，计数 [0,1]，另一账号自身 NONE。10、10b、11 的展示区依次为 Poll、Echo、Poll，每次只有一个来宾，三次使用不同目录。两组均记录释放成功。两纯 UI 的后端计数均为零，最终 Echo 三次执行一项动作，Poll 三次执行两项动作及一份私有记录。两份清单的 packages 和 11 个 steps 与各自 E1 Web、前次正式 Windows 记录一致。此处核对已有实测资料，未独立重跑服务或证明网络超时路径。

旧版 `dbd54ccd7cb25d4b9888ddfef9fcb4af288f16b6` 的 34 张图仅保留为历史。复核任务根下 `gui/architect-desktop-dbd54ccd.md` SHA-256 `b3b57c9280ae4f74cfbd9859450a9aada997392d1d0e626ada27e9c5f750e7a9` 和 `gui/gui-prior.md` SHA-256 `4b7eb3470659cf02e43f7d6f05e09f7a7d98073233ae527fab0654ab7647610a`。沿用其中已核 20 项 Windows 原图哈希及原有限制。E1 桌面变化限于投票故障状态和详情展示，登录、好友/AI/Plugin 主体、设置、既有建群选人、普通文本发送与重试、会话失效及原生通知/托盘的未变部分可按原批准引用。排除早期 Online 栏。历史 B-retry 和 B-sent 同哈希，不能据此单独证明两次状态转换。旧图不承接本次群视图、加载、详情、投票、失权、恢复或换版。

## 复现与失败记录

任务根下 `product/gui-verification.md` 的 Windows Tauri 和 Windows 补测 E1 投票回执损坏两节给出准备、驱动和释放步骤。审查提交上的文件 SHA-256 为 `6bcaebfa3f8b8ca68250ec4ff6fc937497d622b7732ece9ebf532cd0f325c3d4`。采集者 `/root/desktop_driver`，运行 `R-FIX-Desktop-E1-01a29629`。按原文设置外部目录 $W、旧打包驱动 $Old、本任务驱动 $New。Python 3.13.14。构建及每轮入口如下，$profile 为 go 或 java，$out 为独立新目录。

```powershell
npm.cmd --prefix clients/desktop ci --ignore-scripts --no-audit --no-fund
python -Xutf8 -B "$Old/package_desktop.py" "$W/build-1"
python -Xutf8 -B "$New/poll_desktop.py" $profile "$W/build-1" $out --damage-receipt
```

| 采集者命令结束事件 | 秒 | 退出 | 结果 |
|---|---:|---:|---|
| 13 构建 | 63.746 | 0 | 同一 EXE |
| 23 go-1 | 207.030 | 0 | 正式 18 张 |
| 27 java-1 | 167.197 | 1 | 第 9 张后停止，无逐实例采样 |
| 39 java-2 | 154.146 | 1 | 第 9 张后停止，保留两次采样 |
| 51 java-3 | 219.779 | 0 | 正式 18 张 |

两次失败都在已选择、尚未确认时发生，20 秒内未核实 5 次成功执行。核对新图目录中 `failed/java-1/failure.json`、`failed/java-2/failure.json` 及所列 18 张原图的哈希与尺寸，均排除于正式集。两份失败清单 SHA-256 依次为 `f87f0f9ca2c5f3eeddc924b3eb2aa3160408f990a9a257ec2e334dc680122bd4`、`66bd1c5fca3dcd792d42d7c5f573d850364ed8cfadb1f8a6177f448a495226f6`。第二轮两次采样均见 Echo 有一次动作、领取未清、执行结果为零，Core 有投递未确认记录。第三轮保留相同断言与时限，新项目中 Echo 的 2/3/4 和 Poll 的 2/4 均已成功，无在途领取。其 `java/observations.json` SHA-256 为 `71aa214783f45e28771dfb105419cf4632fc0eff68fd0481c2fce9f804a24f3f`。**两次失败根因尚未核实，仍有 Java 间歇性派发风险。** 此审批仅采信成功完成的两组可见画面。采集记录还披露首次暂存检查因采样摘要 CRLF 退出 1，按 LF 归档并核对值一致，正式清单与图像未改。

## 独立核查命令

父运行 `R-FIX-01a29629`，本轮 `R-FIX-ARCH-DESK-E1-569c91af`。脚本全文见对应命令开始事件。原图使用只读查看工具直接逐张查看，工具不提供命令退出码。未编辑原图。

| 命令与记录 | 秒 | 退出 |
|---|---:|---:|
| `git status -sb`、`git diff`、`git diff --cached`、`git log -6 --oneline`、`git rev-parse --show-toplevel HEAD` | 0.104、0.061、0.036、0.036、0.028 | 各 0 |
| `python -Xutf8 -B tools/verify_frozen_architecture.py` 事件 5、19 | 0.111、0.132 | 各 0 |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` 事件 21 | 24.778 | 0 |
| `python -Xutf8 -B -c` 事件 23，首次汇总将 Java 采样数组当成清单对象，AttributeError | 0.375 | 1 |
| 同一 Python 入口事件 25，分开解析后对照 git show、54 张图、构建、清单和树 | 2.477 | 0 |
| 同一 Python 入口事件 27、29，复核代码差异、驱动、回执、UI 控件、旧批准和分支进展 | 0.624、0.488 | 各 0 |

基线无生成物引发的失败。未修改仓库、推送或同步。已接受的主线参照为 PR 138 的 `9bf6e7b2302c030b6bb7c77d72ac22abba92525e`。后续若改变相关产品、状态或画面，须重新采集审批。仍需最终候选的常规独立审查和错误处理专项、对应提交的托管验收、受保护集成、实际主线核验和安全同步。S4 保持 OPEN。
