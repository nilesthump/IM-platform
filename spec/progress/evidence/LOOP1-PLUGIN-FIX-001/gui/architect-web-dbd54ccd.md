# LOOP1-PLUGIN-FIX-001 · Web GUI 独立 Architect 审批

**PASS**。2026-12-21，/root/architect_edge 以全新上下文逐张审看了 Edge 最终 34 张原图及首轮 Java 诊断图。未参与本候选实现、修复、采集或其他角色的验收。批准范围为两种后端在下列 Web 构建中的在线群聊、呈现区与已提交消息详情。未重新运行采集或编辑图像。本决定仅涉及视觉和界面状态，后续独立实现审查、错误专项、托管验收、受保护集成与同步仍须单独完成。S4 OPEN。

## 身份与复现

按 spec/acceptance/client-gui.md、任务卡 GUI Matrix、冻结架构 §6.1、§6.5–6.6、§8–9 和 ADR-0019、0020、0022 核对。当前任务在五队列中唯一，active。起审时分支 task/LOOP1-PLUGIN-FIX-001，已分配工作树的 Git 根与任务卡完全相同。HEAD 为 dbd54ccd7cb25d4b9888ddfef9fcb4af288f16b6，状态和 diff 均为空，以下以该提交的 Git 原始字节为准。最后已验收主线为 9bf6e7b2302c030b6bb7c77d72ac22abba92525e。复核时 HEAD 前移至 cc1704fe6d77f5e079739259879efafa293d528d，仍干净，增量只有 Android instrumentation 与手机采集驱动。未改变本次审批对象。

最终采集提交 e96265406030888003de08a3f263d436c2278ed2。到审批候选之间 clients、backend、tests、contracts、plugins、deploy、ci 无差异。Web 与共享层来源 c3e502b1e337deb83db1fb2ce138b7512dc5ff1b，Go 来源 1fba3655f375b27762d13a6c11f8bd1f611f194a，Java 来源 a6d2feccde42564e0fe6a7a846a09423c6741df6。Windows 11 26200，真实 Edge 159.0.4402.55 无头运行，1440 × 940，缩放 1，Python 3.13.14，Node 24.16.0。双后端共用同一份 Web 构建，SHA-256 为 5c1ba4d54e1456e981e073dde05d807dbfd01e52d4107dfb25ab2251215a706e。

详见 spec/progress/evidence/LOOP1-PLUGIN-FIX-001/product/gui-verification.md 的 Web 章节、同目录 fixtures.md 和 tests/clients/web/poll_tls.py、tests/clients/web/poll_browser.mjs、tests/clients/group/poll_runtime.py。按运行记录设置 WABT 路径，使用干净采集提交，在根目录执行 `python -Xutf8 -B tests/clients/web/poll_tls.py <仓库外未使用的目录>`。脚本在临时目录单次构建，逐个启动独立受控项目，校验源提交和构建摘要。Edge 从登录进入 Chat 群，按下表顺序操作，最后退出。截图来自 page.screenshot，等待字体就绪，消息滚到底部，禁用动画。Go 群 089fd2e7 和 Java 群 f7749473 前缀对应各自收据。画面仅见受控 Rowan、Alice 与实验公开标识、测试内容和插件引用，未见凭据、令牌、私有用户数据或其他成员个人票据。

## 批准的原图与摘要

根目录为 spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/web/e96265406030888003de08a3f263d436c2278ed2/。下表每份 browser.json 的 screenshots 数组即本次逐图文件名、SHA-256、主题、语言、字号、间距、修订和状态清单。全部 17 张各按对应目录原文件批准。verified.json 的 browserReceipt 直接匹配原清单。计算时保留原换行。

| 后端目录 | browser.json SHA-256 | verified.json SHA-256 |
|---|---|---|
| go/ | c6b35b84aee550203be055ed183973bf8b6f1681e4e68c62a975e71adf40fc07 | 3a642946776e31937d09c4b87fde81009fc9d3535ca153a22e72c7e748583101 |
| java/ | 7ecf8dc322425b3a6f1ce250339b326e162b63a5c94e9e37997195cb84cce3a5 | d0264b87c22c72be4c7883042e2240f9ec46b29fd9120c848d6872ab7c97d443 |

两端 packages、steps 逐项相等，含 1.0.0 四个签名包及 Poll 换版 1.0.1。每次 14 条创建和 14 条释放响应，独立渲染站 48 条资源响应，投票 POST 仅一次 200，观察器 faults 为空。纯 UI 两实例在各步的后端制品、订阅、领取、执行、Action 和存储全为零，纯 UI 窗口前后 TCP 观察相同且没有可调度实例。业务正对照出现两实例。最终 Echo 执行 3 次、Action 1 次，Poll 执行 3 次、Action 2 次、私有记录 1 份。计数依据为收据和运行器，截图只能显示操作与结果。

## 逐页视觉决定

下表逐行均已检查 go 与 java 两份同名原图，结论均为 PASS。01–13 为 Cold AI、en、16px、comfortable。两端只有群号、受控用户名和同名成员排列等测试数据差异。左栏品牌和 Chat、Friends、AI、Plugin、Settings、Profile 到达位置固定，中栏标明选中群，右侧按群标题、同步提示、宿主呈现、可滚动消息、编辑区排列。退出、重连和群菜单未被覆盖。两主题使用现有冷蓝或暖色系，分区和按钮语义一致。未见来宾占用一级导航或取代消息状态。

| 原图序号及名称 | 核对结果 |
|---|---|
| 01-empty | Group view 的 Inactive 与修订 0、消息区 Start now 和在线内存提示分开。空态未承诺补历史。 |
| 02-declarative | 修订 1，Declarative 下的 Field notes 与 Morning walk 主次清楚，消息区仍空。 |
| 03-custom | 修订 2，Custom 下可读 Trail journal、Creek crossing 与时间。来宾下方有留白，未挤出编辑区。 |
| 04-default | 个人改为 Default view 后来宾消失，修订仍为 2，右侧出现 Follow group。 |
| 05-revoked | 跟随群后撤回自定义 PUBLIC 资格，Inactive 取代来宾，群修订仍为 2，无残留内容。 |
| 06-restored | 恢复资格后重新出现 Trail journal。同步中提示与第 1 条 Morning walk. 的 Confirmed 同时清楚可辨。 |
| 07-echo | 群视图修订 3 的示例独立于聊天记录。第 2 条 /echo Hello 后只有第 3 条 Echo: Hello 回复，显示发起成员、序号、确认状态及详情入口。 |
| 08-fallback | 第 4 条 /poll 午餐 后，第 5 条显示原始“午餐 · 米饭 / 面条”。群视图仍为 Echo，尚无投票控制。 |
| 09-poll | 展开第 5 条 Message details，消息投票替代群视图，显示实例修订 1 与返回入口。上方 Poll 预览与下方宿主题目、米饭和面条、各 0 票及单选提示有分隔。原消息、1.0.0 与 renderer 摘要可核对。 |
| 10-selected | 点面条后有勾号、描边、Selected 提示和独立 Confirm vote 按钮。两项仍为 0，避免仅凭颜色识别或把选择误读为提交。 |
| 11-counted | 确认后显示 Your vote was counted，米饭 0、面条 1，确认按钮消失。禁用项仍保留票数可读性，驱动另查禁用状态。 |
| 12-withdrawn | 撤回 Poll 的 TEST 同意后移除交互和汇总，恢复 Echo。原文下方明确写明交互不可用且保留原文，版本和摘要仍可见。 |
| 13-vote-restored | 恢复同意并收起、重开详情，已计票提示与 0、1 汇总恢复，无重复确认按钮。 |
| 14-cold-min | Cold AI、zh-CN、14px、compact。投票标题、票数、计入提示、返回、完整原引用及输入栏仍可读。较早消息在滚动区域上沿只露部分。 |
| 15-warm-max | Warm Creative、ja-JP、20px、spacious。群标识、用户名和侧栏副标题正常换行。返回、计票状态、票数、原引用与输入栏均在视口内。消息区高 179.5px，滚到底时第 5 条只见确认与详情，须向上滚动看正文。 |
| 16-warm | Warm Creative、en、16px、comfortable。对照 13 的同一密度，两端均保留布局、投票状态和原消息。 |
| 17-upgraded | 同 16 的外观。Poll 已换至 1.0.1、实例修订 2，群修订仍为 3。旧消息仅保留 1.0.0、原 renderer 与回退文本，出现不可交互提示并恢复 Echo，未展示新版投票。 |

两端全部最终帧未见横向溢出，输入区底部在视口内。计票完成后的选项轮廓与未投票时相近，靠明确的状态文字和确认按钮消失区分。最小字号辅助信息较小，最大字号需滚动看完整消息。这些是本视口的使用限制，未阻断操作。06 展示 Chat 在线同步过程，02、03、06、07、09 展示实际装载结果。没有将短暂的插件检查、提交中、未知结果重试或全部键盘交互标为已截图。12 与 17 覆盖授权拒绝后的实际失败呈现。此结论限所列场景，不扩展到未拍的网络故障、所有语言组合或全客户端。

## 失败与旧图边界

首轮源码 8d4033ba2c68f3086aeabec230823dd3071280bc，`python -Xutf8 -B tests/clients/web/poll_tls.py <web-01> --profile both` 退出 1，187.215 秒。对应同名旧目录的 Go 17 张仅核哈希，未作为最终批准集。Java 的 diagnostic.png 实见 Disconnected、尚未打开群，SHA-256 为 211056ade58a7d7e2ed6f1fbeb82162668d5962b9576772a63bc0aab6cb298e4。核对两轮差异仅 tests/e2e/go_tls_messaging.py 将临时 Java publicOrigin 指向实际 HTTPS 端口。复跑 web-02 退出 0，236.175 秒。采集记录 R-FIX-HOST-WEB-01a29629 事件 52–53 和 80–81。两轮 52 张 PNG 和 6 份清单及收据都与原采集目录逐字节一致。

对照时使用的历史索引 gui-prior.md 的 SHA-256 为 4b7eb3470659cf02e43f7d6f05e09f7a7d98073233ae527fab0654ab7647610a。复核 Web 相关的 11 份清单或决定与 22 条原图路径，逐项匹配。按该索引的原图 SHA-256 和各自审批限定引用，未重拍或重新批准旧图。以下路径省略 spec/progress/evidence/ 前缀。

- LOOP1-CLIENT-UI-REF-001/screens/web-full-1bd1a1b/manifest.json，SHA-256 为 142a7836f679816daf2c187b968bbd289ed6222bc9fe01001ca8527ef172207a。登录空闲、加载、失败、续期、退出和过期，Friends 加载、无结果、错误和成功，AI 占位、Plugin 个人页、设置两极值，限原页面结构与控件。LOOP1-WEB-001/product-fix-20261009-d/screens/chromium-e/ai-placeholder.png 与上述 AI 同图，SHA-256 为 8272bc78e888cbb801a3edd0fe3c9832f2516cdd2b9bb492ad96f7e495f9978c。旧版英中混排和此后搜索状态变化不作本轮验证。
- LOOP1-PLUGIN-UI-001/host/gui/web/3d86bad98a6a62166842e2c30fbe3f4579bdefaa/architect.json，SHA-256 为 4530e991eec5e1d37b0655ee5b47a253c9fe05ec74594f506b503c50915b6b97。仅对照原默认态与断线、重连提示，保留旧断线释放未确认的限制。
- LOOP1-CLIENT-I18N-001/accepted-20261013/independent-hash-inventory.json，SHA-256 为 05761929bd61f963cebdcce7ca52c11a9217e4d51e61cb348ff829ea97005fc7。仅用原 Web3 发送中、失败、已确认作普通消息状态参考。LOOP1-GROUP-001/product/completion-20261106/receipt.json，SHA-256 为 7ffe8e0f113cdb1239440486c0c832c4d7ecda9e7267ccc6cd0a4f77b06e55c8，仅对照建群选择器。

与已验收主线相比，Web Shell 仅向 Chat 消息传入宿主，新增样式局限消息呈现与投票，三种语言各新增 18 条 poll 文案且旧键值保留。未改上述其他页面主体、导航、普通消息状态文案和外观设置。旧图不证明本轮详情可信点击、新插件视图、计票、撤权或版本切换。任何后续改动影响这些展示或状态时，应重新采集并审批。

## 独立核查记录

研究运行 R-EDGE-DBD54CCD-01a29629，父运行 R-FIX-01a29629。初次注册把 research-root 放在子命令前，解析退出 2，改正参数顺序后完成注册再开始前瞻运行。以下为实际命令的执行时间，脚本式只读检查可按 Recorder 事件定位。原图直接使用 view_image 阅读，未作为 shell 计时。

| 命令或检查 | 事件 | 秒 | 退出码 |
|---|---|---|---|
| python -Xutf8 -B -c 解析架构、批准及任务输入 | 4–7 | 0.061、0.079 | 0、0 |
| git status --short --branch、git diff HEAD、git log -10 --oneline | 8–13 | 0.084、0.060、0.031 | 均 0 |
| git rev-parse --show-toplevel、git rev-parse HEAD | 14–17 | 0.027、0.031 | 均 0 |
| python -Xutf8 -B tools/verify_frozen_architecture.py | 18–19 | 0.115 | 0 |
| pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance | 20–21 | 24.066 | 0 |
| python -Xutf8 -B -c 读取复现记录、清单、组件差异和驱动 | 22–25 | 0.136、0.188 | 均 0 |
| python -Xutf8 -B -c 以 git show 固定提交，逐张计算 SHA-256 和尺寸，比较步骤、计数与故障记录 | 26–27 | 2.170 | 0 |
| python -Xutf8 -B -c 重核历史图与原审批摘要、首轮修正 | 28–29 | 1.121 | 0 |
| python -Xutf8 -B -c 比对采集事件、构建、界面与三语资源，再核 HEAD 和两轮外部原件 | 30–33 | 0.568、2.444 | 均 0 |

我未改工作树或远端。协调人负责收录审批及后续按最终候选核对视觉影响。研究记录校验与产品接受分别处理。
