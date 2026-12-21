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
