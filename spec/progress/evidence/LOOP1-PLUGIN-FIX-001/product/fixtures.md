# 四个签名样包与 Go 真实宿主通路

2026-12-21，/root/fixture_plan 持有唯一仓库写权。工作树 `H:/.codex/worktrees/u/IM-platform`，分支 `task/LOOP1-PLUGIN-FIX-001`，起点 `b89bc0c2eb857ae0705ba04fdb9abef5d722ccd0`，样包提交 `824b8b950502b1097255d5939158ba22faf6172f`。本地开发结果，未推送、未同步。主线最后已验收并同步的提交仍为 `9bf6e7b2302c030b6bb7c77d72ac22abba92525e`。未碰原主仓库本地改动。研究记录 `R-FIX-01a29629-sample-impl`，父记录 `R-FIX-01a29629`。

## 输入和边界

[样包说明](../../../../../plugins/fixtures/README.md)与 [TLS 入口](../../../../../tests/e2e/fixture_tls.py) 供三端与双后端复用。沿用 Node 测试签名、WABT 1.0.39、Registry 同版配对与受限 worker，无新增依赖、路由、生产代码或契约。CI 分类对新脚本与样包选中现有 Go、Java、deploy 和源码架构检查。没有按 profile 跳过样包。

| 样包 | 版本与用途 | packageHash |
| --- | --- | --- |
| 声明式 | 1.0.0 PUBLIC | `7ee90013d9504478d83868119620136d7703a7b19d44105f5d2ec9b126b4ddbf` |
| 自定义 | 1.0.0 PUBLIC | `76716c3cbd4ddbd232d702b0b93d044b184d17fb0918c12dec27eef8eff0295b` |
| Echo | 1.0.0 PUBLIC | `8915f7d440e3e0b7b9b11e6d1d58c46318800f46cfa654af0edd1f8878430e83` |
| Poll | 1.0.0 TEST | `d4bd7d0704f59ed09639ff4520deb5be694f386dbbf8a84594f276d5783500d4` |
| Poll 换版 | 1.0.1 TEST | `b27634c9b72d35680ec865c63c361cb059473ec76cb4f540463cd00b67626bbd` |

验收命令从仓库根执行。Windows 本轮进程将外部工作区 `wabt/node_modules/.bin` 加入 PATH，保留原 TLS 验证与反例。临时 Compose 项目内只用 SQL 设置测试信任、各端资格、故障注入并观测持久结果。新群创建、登记、生命周期、呈现、消息和投票均用正式入口。官方金样仅作为输入，换用可执行的真实 WAT 与经典脚本后重签。

## 结果

- `python -Xutf8 -B tests/e2e/go_tls_messaging.py --profile go` 在开发版和最终输入分别退出 0。Recorder 命令耗时约 360 秒与 358 秒。首轮后明确检查邮箱回复，增加 TEST 同意撤回、缩小实例权限、审计失败和响应丢失用例，以第二轮为准。两个临时项目均完成自身清理。ADR-0004 的旧 friend-add 拒绝例仍单列延期。
- 最终群 `1a2a19ec-ddb9-42e0-bc98-46b9159a31d0`。群主先后选择声明式、自定义与 Echo，另一位成员观测修订 1、2、3。独立 Poll 消息插槽不依赖群呈现。原用户发送含引号、反斜杠、表情、换行及伪造字段文本的 Echo 命令。Echo 只发一条回复。另一条命令为 `/poll 午餐`，只支持这一种固定示例。两端均收到相同 TEXT 回退，连续 Sync 页保持相同 ID、序号、时间、身份和内容。客户端借 PLUGIN 请求号重发 TEXT 遭拒。Echo 与 Poll 的独立 Web 绑定只交付一次同版脚本，拒绝后端模块和重复读取。
- 受邀但未同意时拒装 Poll。并发相同投票返回同一受理，重复请求变更内容或另键再投为冲突。非成员、错误消息、跨群、额外身份字段、撤销 TEST 同意以及去除 record_vote 权限均受拒。审计触发器在提交时拒绝，HTTP 500 且无票、无私有事件。恢复后按原请求成功。另一成员投票后丢弃 HTTP 响应，按原身份重试，审计先 accepted 后 replayed。两个选项各得一票。私有事件无选项载荷，投票未向聊天发送，计票与成功回执及 KV 一一对应。停用、恢复和换版后 Poll 实例修订为 6。原历史引用和回退保持，不能用新版继续访问旧投票。
- 两个纯 UI 各自的后端制品数、订阅、当前执行声明、持久执行结果、Action 成功收据与 KV 均为 0。Echo 订阅 1，执行 3，成功 Action 1。旧版有归属的 Echo 回复仍进 2.1，非命令不再回复。Poll 订阅 2，执行 4，成功 Action 3，KV 2。2.2 不处理插件 TEXT 输出，PLUGIN 没有 Wasm 来源。当前声明与结果行只能证明观察时的状态，瞬时调度和加载仍须核对实际路径。
- 另用 Node WebAssembly 对编译字节试验 18 组输入，含反序、空白、转义及三类回包。只按受验的事件形状扫描。Host 负责完整回复及请求关联，来宾遇 `action.committed` 结束，`rejected` 不重试，意外类型显式 trap。拒绝不应伪造一次来宾违规。真实效果另查收据。自定义脚本仅允许隔离环境的 SecurityError 或无内容，其他异常直接传播。受限资源和测试触发器在 finally 中释放，清理失败同样使测试失败。
- `python -Xutf8 -B tools/verify_frozen_architecture.py`、`pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` 退出 0。核对起点与提交后干净检出。未提交时 `-Mode Development` 退出 0。
- `python -Xutf8 -B ci/check_architecture.py --scope all --json`、`python -Xutf8 -B -m unittest discover -s tests/architecture`、`python -Xutf8 -B -m unittest discover -s tests/contract/group -v`、`python -Xutf8 -B -m unittest discover -s tests/ci -p test_classify.py` 均退出 0。架构 104 项含 Windows 上跳过 1 项，群 55 项，CI 分类 21 项。跳过项未算通过。
- `node contracts/plugin-api/verify-registry.mjs`、`pwsh -NoProfile -File contracts/http/verify-auth-user-friend.ps1` 及 backend/go 下 `go test ./...` 退出 0。Go 使用本地缓存。另在隔离 PostgreSQL 16 和相同本机网络命名空间的迁移镜像中设置 DB_TEST_ENABLE=1，执行 `python3 -Xutf8 -B -m unittest discover -s tests/database -v` 退出 0，23 项通过。已停止专属数据库。

## 交接

写权交回 /root。下一步先登记三端真实 Chat 的文件范围、入口、环境、截图证据，再按原群消息详情、独立投票授权与可信确认接入客户端，随后实施 Java，并跑双 profile 和三端复验。当前协议测试不能替代实际浏览器、Tauri、Android Studio 模拟器或 Architect 截图批准。最终候选的常规独立审查和错误处理专项均未进行，托管 CI、受保护集成、实际主线验证和同步未完成。S4 OPEN。
