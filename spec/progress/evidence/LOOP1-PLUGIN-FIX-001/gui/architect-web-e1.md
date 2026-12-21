# LOOP1-PLUGIN-FIX-001 · Web E1 独立 Architect 复审

**PASS**。2026-12-21 UTC，/root/architect_edge。沿用上次独立 Web 视觉审查人的身份，本次重新逐张审看新采集的 36 张真实 Edge 原图，未参与实现、修复、采集、常规独立 Review 或错误处理专项。批准范围限下列构建的群聊、呈现区、原文及投票详情状态。S4 OPEN，任务仍在 review。最终候选双审、精确 HEAD 托管 CI、集成和主仓库同步另行核验。

## 审查对象及复现

按 spec/acceptance/client-gui.md、任务 GUI Matrix、冻结架构 §6.1、§6.5–6.6、§8–9 及 ADR-0019、0020、0022 复核。分支 task/LOOP1-PLUGIN-FIX-001，指定候选 d89d3069ade05e25ffa38fd770825748563c849e，使用 git show 读取该提交的原始对象。最后已验收主线为 9bf6e7b2302c030b6bb7c77d72ac22abba92525e。

已核定分配的工作树根。起审时实际 HEAD 为 ea62dc21f8955efb6ecf60054ceaeb38729d817f，git status 与 diff 无变动。比指定提交多两份桌面采集驱动变更。中途看到桌面采集证据及进度暂存，核图时已提交至 569c91af55e2077ef142f434a987c615e7ae75d0，状态恢复干净。比对指定候选，Web、共享层、服务端、部署、契约、相关测试及本次 Web 图集均未变。以下没有将实际 HEAD 的本地检查写成指定 SHA 的独立验收。

本任务证据根为 spec/progress/evidence/LOOP1-PLUGIN-FIX-001/。见该根下 product/gui-verification.md 的 Web 及 Web 补测 E1 投票回执损坏章节。采集人为 /root/host_readiness，使用含 E1 修复 a11717377e131d82e8052943eb7d92eb22b4233f 的干净提交 78b648d5d4360a316613c8f9f1580f1f7ca1cd25。该提交至指定候选的 clients、backend、deploy、tests、ci、plugins、contracts 差异为空。按记录准备隔离 TLS 及签名夹具后执行 `python -Xutf8 -B tests/clients/web/poll_tls.py "$D/web-e1-01" --damage-receipt`，首轮双后端退出 0，258.140 秒。Windows 11 26200，Edge 159.0.4402.55 无头模式，1440 × 940，设备缩放 1，Python 3.13.14，Node 24.16.0。两份 verified.json 的 Web 构建 SHA-256 均为 833c2b8290cdb0df84d92085d489d012b697df0287cd9c0750af6c7becce3641。本人未重跑采集或编辑原图。

## 现行批准集

图集根为 spec/progress/evidence/LOOP1-PLUGIN-FIX-001/gui/web/78b648d5d4360a316613c8f9f1580f1f7ca1cd25/。以下各目录的 browser.json 中 screenshots 数组是本决定逐张绑定的完整文件名与 SHA-256 清单，各 18 张。verified.json 中 browserReceipt 等于相应清单原始字节的 SHA-256。核验了全部 PNG 尺寸、摘要、工作树原图与候选 Git 对象相符，并将原图及四份 JSON 与外部原采集目录逐字节比对，一致。

| 文件 | go/ SHA-256 | java/ SHA-256 |
|---|---|---|
| browser.json | 361671a8cd3df5165e65fc9dcfa3dbbdc7fbeb7dc7785e367e3ef8720fc29d6d | 8e931c9519989e70945dc782e491e614fe01a649ca214191ad2e8f10069a9e13 |
| verified.json | f5d1581d37821e981edd1c77e500866319bfea854e81bd74950ecc84219a1761 | 59acca98e6979fd72dcb797d56ce50d0ebdf9b1c7991a182850b09716b99e8c9 |
| 10b-unconfirmed.png | c142efdbc120a4d568fe742c343faea02e412277272c1c884e0eb8b0d09370c9 | 32deb7ad01461c19f934a5b65a4e5d2338968bb72e7a38120b43f3826ad8b018 |
| 11-counted.png | 4c22f7066cb3546c5a9d3885b8a6b4efd85fc0c7c3824d613e7b952a2a04f311 | afcdeecd2c905562628c29c110b25d1b6b95822440e8e236e2a7ee15a38c6ce7 |

Go 群 a7bf1f05、Java 群 286724a6 分别与记录匹配。两组各 11 步及包清单均与各自原通过轮一致。tests/clients/web/poll_browser.mjs 核对真实点击和响应。隔离代理只对指定群投票 POST 的上游 200 给出缺少字段的 JSON 对象 {}，保留 no-store。两端各一次 POST，damagedMessage 对应已提交消息，观察值各一次 accepted，计数 [0,1]，旁观者投票为 NONE，浏览器 faults 为空。界面显示、请求次数与服务端观测分别核对，图片本身不证明写入次数。

## 逐页决定

各行分别检查 go/ 和 java/ 同名 PNG，均 PASS。左侧 Chat、Friends、AI、Plugin、Settings、Profile 与中间选中群保持定位，右侧由群标题、同步提示、宿主区域、可滚动消息和输入区组成。顶部在线与退出、群重连和菜单清晰，插件没有接管导航。01–13 含 10b 均为 Cold AI、en、16px、comfortable，冷蓝层次与文字对比稳定。两组差异限于受控账号、群标识和成员排序等数据。原图未见口令、令牌、请求凭据或其他成员个人投票，Rowan、Alice 与公开标识属于一次性夹具。

| 文件名去掉扩展名 | 两后端所见 |
|---|---|
| 01-empty | Inactive、群修订 0 与 Start now 空消息态分开。在线页明确不补历史。 |
| 02-declarative | 修订 1，Field notes 与 Morning walk 主次分明，下方仍为空态。 |
| 03-custom | 修订 2，Trail journal、Creek crossing 及时间可读，留白未挤掉编辑区。 |
| 04-default | 个人切回默认后自定义内容消失，仍为修订 2，提供 Follow group。 |
| 05-revoked | 重新跟随再撤回自定义 PUBLIC 资格，显示 Inactive，未残留自定义内容。 |
| 06-restored | Trail journal 恢复，正在同步与第 1 条 Morning walk. 的 Confirmed 状态独立。 |
| 07-echo | 群修订 3 的示例与聊天记录有清晰分区。第 2 条 /echo Hello 后仅见第 3 条 Echo: Hello 回复。 |
| 08-fallback | 第 4 条 /poll 午餐 与第 5 条原文“午餐 · 米饭 / 面条”分开。上方仍为 Echo，没有自动展开投票。 |
| 09-poll | 打开第 5 条详情，上方变为 Message poll、修订 1，有返回群视图入口。预览与宿主选项分隔，米饭和面条各 0 票，提示单选。下方原文、版本及完整摘要可读。 |
| 10-selected | 勾号、描边与 Selected · 面条 同时出现，仍各 0 票，另有 Confirm vote。 |
| 10b-unconfirmed | 第 5 条仍标 Confirmed，详情内另起一行红字 Vote unconfirmed。原文、插件标识、1.0.0 与 renderer 摘要仍在。上方回到 Echo，移除选项和汇总，未提示已计票或诱导再次提交。清单原因 wire。 |
| 11-counted | 收起并点击重开同一详情，回到消息投票。显示 Your vote was counted，米饭 0、面条 1，确认按钮消失，无未确认提示。驱动另核禁用状态。 |
| 12-withdrawn | TEST 同意撤回，详情明确显示 Interactive view unavailable. Original text retained. 原文与引用均可核对，Echo 恢复，投票及计数消失。清单原因 http-403，和 10b 文义不同。 |
| 13-vote-restored | 恢复同意后重开详情，已计票与 0、1 汇总恢复，无重复确认按钮。 |
| 14-cold-min | Cold AI、zh-CN、14px、compact，投票、返回、计票提示、原引用与输入可辨。辅助文字较小，滚动区上沿露出部分较早消息。 |
| 15-warm-max | Warm Creative、ja-JP、20px、spacious，导航副标题与账号换行。返回、票数、计票结果、详情引用及输入区可见。消息区高 179.5px，滚到底时需上滚才能读第 5 条正文。 |
| 16-warm | Warm Creative、en、16px、comfortable，对照 13，暖色层次下原布局、原文和计票结果均清楚。 |
| 17-upgraded | 与 16 同外观。Poll 升至 1.0.1、实例修订 2，群 Echo 修订 3。旧消息仍标原版本 1.0.0 与原摘要，提示交互不可用并保留原文，未套入新版投票。 |

两端全部清单均无横向溢出，输入区在视口内。计票后仍有选项轮廓，结果文案及确认按钮消失足以区分。最大字号下需滚动的限制未阻断操作。失权提示和回执未确认均通过文案表达，不依赖颜色。E1 实拍只覆盖上述缺字段的成功响应。未实拍网络超时、响应丢失、重试、短暂提交中或全部语言与主题组合。06 是聊天同步中，不能据此推断插件加载中画面。

## 影响范围与历史证据

前次候选 dbd54ccd7cb25d4b9888ddfef9fcb4af288f16b6 至本候选，Web 与共享变更限 clients/shared/plugin-sdk/src/host.ts、clients/shared/plugin-sdk/src/poll.ts、clients/web/src/application/surface.ts 和 clients/web/src/ui/components/Messages.tsx。投票在实际提交时区分 awaitingVote，详情按独立状态键显示提示并保留原始原因。此次 36 张取代 e96265406030888003de08a3f263d436c2278ed2 的 34 张作为本任务 Web 现行批准集。首轮 Java 断线、修正临时 publicOrigin 与复跑证据仍按原记录保留，未用失败轮或旧投票图证明 E1。

已复核本任务证据根下 gui/architect-web-dbd54ccd.md 的 SHA-256 为 57717968ea51096b5cf5c490d4959760aa6c2b71e75ee3f6299003b3219ba890、gui/gui-prior.md 为 4b7eb3470659cf02e43f7d6f05e09f7a7d98073233ae527fab0654ab7647610a。沿用其中前次逐项核对的 Web 11 份清单或决定及 22 条原图路径和各自哈希，限未改动的登录与会话、Friends、AI、个人 Plugin、设置布局、普通消息发送状态、建群选择器以及原断线和重连提示。上述页面、控件、导航与对应文案不在 E1 变更内。保留前次对历史混排、搜索状态和旧断线释放未确认的限制。旧图未重拍，不可用于本轮群呈现、消息详情与投票状态。若后续改动影响这些页面或状态，须重新截图审批。

## 本地只读复核记录

子运行 R-EDGE-E1-D89D3069-01a29629，以下秒数按 Recorder 事件，内联脚本见相应命令事件。使用 view_image 直接打开 36 张原图，未使用编辑或生成工具。

| 命令或脚本用途 | 事件 | 秒 | 退出码 |
|---|---|---|---|
| python -Xutf8 -B -c 核对权威及任务输入 | 4–5 | 0.129 | 0 |
| git status --short --branch、git diff HEAD、git log -7 --oneline | 6–11 | 0.084、0.062、0.038 | 均 0 |
| git rev-parse --show-toplevel、git rev-parse HEAD | 12–15 | 0.028、0.028 | 均 0 |
| python -Xutf8 -B tools/verify_frozen_architecture.py | 16–17 | 0.127 | 0 |
| pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance | 18–19、24–25、28–29 | 28.276、23.618、23.781 | 1、1、0 |
| python -Xutf8 -B -c 核对复现、界面、驱动、观测与差异 | 20–23 | 0.695、0.436 | 均 0 |
| python -Xutf8 -B -c 固定 git show 对象，核 36 图及四份清单与收据、外部原件、步骤与差异 | 26–27 | 2.974 | 0 |
| python -Xutf8 -B -c 复核 HEAD、构建、配置、共享逻辑与旧审批摘要 | 30–31 | 0.564 | 0 |

首次恢复检查中 test_current_active_clients 扫到 460 项，首项 clients/desktop/dist/react-dom.mjs，恰逢并行 Windows 构建。第二次清洁度检查遇到桌面证据暂存而失败。未删除产物或改动索引。桌面工作提交后在干净的 569c91af55e2077ef142f434a987c615e7ae75d0 复跑通过，status_entries=0，diff_lines=0。两次失败均保留，不改变对固定 Git 原图的视觉判断。本人未修改工作树或远端，审批由协调人收录。
