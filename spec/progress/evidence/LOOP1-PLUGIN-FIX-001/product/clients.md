# Web 和 Windows Chat 本地验证

在已附加的 `H:/.codex/worktrees/u/IM-platform`，分支 `task/LOOP1-PLUGIN-FIX-001`，/root/client_mapping 从干净的 `df3399d4d4a93dd57b28330f8eaade337776b5a7` 提交到 `c3e502b1e337deb83db1fb2ce138b7512dc5ff1b`。主目录 `H:/IM-platform` 最后已接受同步点仍为 `9bf6e7b2302c030b6bb7c77d72ac22abba92525e`。本切片未推送、未同步。

## 职责和验证边界

- 共享 plugin-sdk 在原验签逻辑核对 2.1 与 2.2 的声明、角色、配对和字节，只把获准 UI 资源交给现有隔离视图。客户端不执行 Wasm。群配置和消息实例各自取证，未选择群视图或本地选择默认不影响某条消息的独立授权。
- 可信宿主只从当前群在线、可见、已提交行的消息详情取得历史引用并核对原文，再读取当前投票。匹配原群、消息、版本、renderer 和完整配对。原引用本身无权开票。加载前、确认前和状态刷新时均再次读取。Web 使用原隔离站点、消息专属 loads 和原 DELETE。Desktop 复用独立 WebView2 与 native_https。每次切换先关闭上一视图。
- 选择和确认在宿主处理，来宾收不到选票或凭据。首次确认后保留请求号和选项，传输失败、503、回执损坏会关闭视图并保留原文。重新打开详情看到 NONE 不能证明未提交，只能显式重试原票。冲突不允许换票。GET 确认本人受理、计票或失败，绝不从计数推断个人状态。待核对记录只在内存中，同端点、用户、Session 和 epoch 刷新令牌可续用，结束会话后清除。没有引入跨进程存储。
- 三端英语、简体中文和日语资源共九份。Android 本次仅改文案。未改公共契约、旧消息读写、ACK、游标、服务端、原生权限或依赖。

## 本地复测

以下最终运行均退出 0。Windows 设置 PYTHONDONTWRITEBYTECODE=1 和 PYTHONUTF8=1。所有 npm、编译与测试产物放在仓库外。架构测试有一个平台跳过，未计入通过。

| 命令 | 结果 |
| --- | --- |
| `python -Xutf8 -B tests/clients/group/verify.py` | 编译 Web、Desktop 与共享逻辑。正反签名、独立授权、过期绑定、只读、选择确认、503 原请求重试、损坏回执、409、失权、未知错误和跨会话隔离通过。 |
| `python -Xutf8 -B tests/clients/web/verify.py` | 锁定依赖构建、客户端架构、历史、离线、切换账号、鉴权、外观、异常传播通过。 |
| `python -Xutf8 -B tests/clients/i18n/verify.py` | 键与占位符一致，含回退负例。 |
| `python -Xutf8 -B tests/clients/gui/native.py desktop` | 共享协议和 Desktop npm 构建、真实 SQLx 及受控 HTTPS/WSS 的分页、回滚、重连、证书拒绝通过。 |
| `node tests/clients/errors/desktop_render.mjs` 与 `python -Xutf8 -B tests/clients/gui/native.py rust check --offline --locked` | Desktop 渲染错误回归与 Rust 检查通过。 |
| `python -Xutf8 -B tools/verify_frozen_architecture.py` 与 `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 冻结校验通过，全部职责检查无违规。 |
| `python -Xutf8 -B -m unittest discover -s tests/architecture` | 共 104 项，Windows 跳过 POSIX 符号链接 1 项。保留既有 maxsplit 弃用警告。 |
| `git diff --check`、`git diff --cached --check`、`pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Development` | 提交前通过。 |
| `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 起点与产品提交的干净树恢复通过，任务 active。 |

受控 Windows 原生验证在系统临时目录按原路径放入 clients/shared、clients/desktop、tools/verify_client_sync.py、tests/clients/gui/native.py、tests/clients/errors 以及 tests/clients/sync 下 shared.mjs、desktop.mjs、tls_fixture.py。跳过 node_modules、dist、target 和 gen，运行上表三条原生命令，CARGO_NET_OFFLINE=true，结束后释放临时目录。首轮 staging 漏带 stream_cleanup.mjs，补齐现有测试输入后重跑。早期 TypeScript Set 推断过窄导致构建失败，明确字符串类型后重新编译并重跑。

另在临时目录使用 Web 锁定构建的 shared/plugin-sdk/src/preflight.js，将 `tests/e2e/fixture_tls.py` 的 `packages()` 逐份按原 requestId、pluginId、version 和 packageHash 传给 WEB 与 DESKTOP 预检。2.1 选择 PUBLIC 和 conversation_surface，2.2 选择 TEST 和 message_renderer。声明式、纯自定义、Echo、Poll 与 Poll 1.0.1 共 10 次通过。摘要与[真实样包记录](fixtures.md)相同，所有交付给来宾的文件均位于 ui/。此项只验证真实字节预检。

## 真实 GUI 交接

在 Go 和 Java 各自的真实群内发送 `/poll 午餐`，对回复 `午餐 · 米饭 / 面条` 打开“消息详情”。检查原文保留，固定区域切为“消息投票”，选项被选中后出现“确认投票”。操作必须使用真实鼠标、触摸或键盘。观察“已受理，等待计票”与“你的投票已计入”，若受理时间过短可对照服务端记录。刷新周期 10 秒。点击“返回群视图”或收起详情恢复群面板。撤权、停用或升级后确认旧引用保留而互动消失。Web 与 Desktop 可核对 `.group-surface` 上的 data-slot、data-reason、data-revision、data-version，宿主选项在 `.poll-panel`，失败在原消息的 `.poll-fallback`。

仍需 Android 产品及模拟器实测、Java 等价实现、双 profile 联调、真实三端截图和独立 Architect 结论。最终候选同提交常规与错误专项均待独立审查，尚无产品托管 CI、受保护集成和主线同步。S4 OPEN。写权交回 /root。
