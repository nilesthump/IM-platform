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
