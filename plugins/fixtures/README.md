# 四个真实宿主样包

从仓库根执行 `python -Xutf8 -B tests/e2e/go_tls_messaging.py --profile go`。需要已启动的 Docker Compose、Python 3.10+、Node 和 PATH 上的 WABT `wat2wasm`。Java 使用完全相同的入口和输入，切换参数为 `--profile java`。双后端验证用 `python -Xutf8 -B tests/e2e/parity.py`。这些命令会创建和清理各自的临时项目。协议测试不能证明三端已加载或用户已在宿主确认投票。

| 样包 | 格式 / 入口 | 可观察行为 |
| --- | --- | --- |
| declarative | Registry 2.1，`ui/view.json` | 群会话展示 Field notes 与 Morning walk。仅宿主解释文字和布局。 |
| custom | 2.1，`ui/render.bundle.js` | Trail journal 检查隔离、CSS 与 BMP。使用同一个脚本覆盖拒绝访问和 Android 禁用存储的情况。 |
| echo | 2.1，业务包的会话插槽 | 发送 `/echo Hello` 得到 `Echo: Hello`。只识别 `/echo ` 前缀，保持余下文本和转义。非命令回复不再发送。 |
| poll | 2.2，业务包的消息插槽 | 只识别完整的 `/poll 午餐`。两项依次为米饭、面条。回退为 `午餐 · 米饭 / 面条`。实时汇总仅计入经来宾确认的真实选票。 |

两个业务包把 `mailbox.wat` 的公共模块字段和各自的 WAT 组合后编译成 `backend/plugin.wasm`。宿主先验证事件形状与身份。样包按键扫描两种已批准的 JSON 形状，跳过字符串内的转义。三页内存分别存放受限邮箱、待提交的 Action 和常量。每次调用使用新实例。签名清单只包含同版入口和声明资源。HTML 由隔离宿主提供。Poll 的脚本只显示插件标题，选项、汇总和确认控件必须放在可信宿主中。

## 接入真实 Chat

在独立的一次性项目中，导入 [fixture_tls.py](../../tests/e2e/fixture_tls.py)。使用 [go_tls_messaging.py](../../tests/e2e/go_tls_messaging.py) 的真实 HTTPS 上下文、SQL 观察器与 Core 重启函数。不要传入真实账号或生产部署。

1. `packages()` 产生四个 1.0.0 请求和同后端、不同 renderer 的 Poll 1.0.1 负例。输入用 UTF-8 和 LF。沿用测试用 Ed25519 密钥及 Registry 规范化。函数检查固定摘要，宿主不得改写来宾代码。改动样包时必须使用新的制品版本和摘要。
2. 为本轮账号真实创建新群。先把受控体验账号加入群。用 `install(call, sql, group, users, tokens, change_core)` 取得按名称索引的签名请求。前三个用户分别为群主、发布者和独立审核者。令牌顺序相同。传入绑定端口与 SSL 上下文的 `registry_tls.exchange` 作为 `call`。SQL 只配置测试用信任、资格和同意记录，登记和实例操作走 HTTPS。先验证默认停写，再仅在登记期间开启 2.1 和 2.2 写入。安装后再绑定 WSS。
3. 通过 `select(call, group, owner, member, req, revision)` 顺次切换三个不同的会话呈现。传入上次修订、群主和另一位成员的令牌。返回值是成员快照的呈现字段。Poll 与会话选择独立，用原消息上的入口。Web 会话先保持在线，再发送命令。
4. Echo 和纯 UI 使用 PUBLIC。Poll 钉住 TEST，且另有 PUBLIC 资格作对照。撤权时只改对应账号、群、插件、版本及 TEST 的 `consented`，确认原绑定关闭。需要换版时调用 `manage(call, group, owner, samples["upgrade"], "UPGRADE", revision)`，此处修订是实例修订。旧消息仍保留原引用与回退文本。
5. 每个观察点保存 `counts(sql, group, samples)`、群修订、制品版本与哈希，另由实际宿主记录平台、构建摘要、加载结果、原因与原始截图。`backend` 统计已登记的后端版本数，`claims` 为当前在途数，`executions` 为持久执行结果数。纯 UI 三者及订阅、Action 收据和存储必须全为零。瞬时调度与加载还须核对代码路径和运行证据。
