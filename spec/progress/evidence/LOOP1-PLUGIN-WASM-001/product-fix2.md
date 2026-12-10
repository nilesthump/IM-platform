# 两端宿主的可信回复校验

分支 `task/LOOP1-PLUGIN-WASM-001`。/root/product_fix2 接手候选 `c2b17bd5e728fe816d20a9d705b95001ef486c8a` 的两项 P1。独立报告原件 SHA-256 为 `939d030f5b7e6622d104899e03497d325c7daac32bdcd18b13e1f9d14881d661`。[常规审查 FAIL](product-regular-c2b17bd5.json)

两端验证成功回复时，核对该次调用的类型、版本、插件、会话和回显字段。friendship 行的 peer 必须有别于事件发起成员。拒绝可以来自过期、已撤权或身份不匹配的请求。宿主保留真实拒绝原因。只有收到一项值为 1 的内部资源标记，且正文确认为 rejected/limit 时，才向 worker 交付 L。两者矛盾会使调用明确失败并丢弃进程。普通拒绝继续交付 A。

Go Core 直接回显请求中的 requestId。现有 PostgreSQL UUID 列按值比较，重放时仍使用原幂等键。双端 E2E 同一来宾先提交含大写字母的 UUID，再以小写重放，逐次检查回执的原始拼写，并在 Core 查验实际消息、Outbox、唯一回执及两次审计。新测试包的 SHA-256 为 `8551ee6ef76558b75bcb82a323976668a14ad6ab2f316afb5368337eaf378fdb`。最终候选须重新运行这项双端 E2E。

## 本地验证

- `go -C backend/go test -count=1 -v ./plugin-host ./core -run 'TestWasmHost|TestWasmBridge|TestWasmStorageRange'` 通过。覆盖 12 个冻结交换、错误事件绑定、错误 friendship 行，以及 limit/denied 的有标记和无标记组合。正常 limit 经内置 Core HTTP 替身实际交付 worker L 帧。
- Java 离线 `mvn -o -B -f backend/java/pom.xml test` 的 5 项测试通过。通过 Surefire 报告中的 java.class.path 运行 `java -cp <classpath> spec/progress/evidence/LOOP1-PLUGIN-WASM-001/BridgeReplyProbe.java contracts/fixtures/wasm-guest-v1/golden.json`，实际已编译宿主通过 117 项冻结交换与故障检查。探针可直接重放。[探针源文件](BridgeReplyProbe.java)
- 在禁网 PostgreSQL 16.14 UTF8 容器运行 `/binaries/fix2-core.test -test.run '^TestWasmTransactionAndRevocation$' -test.v` 通过。大小写变化的两次请求得到同一消息与序号，各次回执使用各自输入的拼写；原有重放、冲突、撤权和两次存储拒绝的六次审计断言通过。命令记录 `C-02b212e8-4029-438d-a5bd-faf457742f66`。
- 冻结架构哈希、全范围架构检查、Plugin API v1、Registry 2.0、实例授权、Python 与 Node 来宾验证器均通过。研究记录为 `R-WASM-FIX2-1203`。第一次借用父运行提示登记号被 Recorder 拒绝，随后重新登记了同一可见原文。首次沙箱 Maven 测试无法解析临时目录生成的测试依赖，Docker 首次无法访问本机引擎，两者均以原命令经权限复验通过。

原候选 c2b17bd5 的 parity 原始 stdout SHA-256 为 `0f4d1ce2c2dfd23f3356242dfb7d167b406b53501879b774db2f3bbe2403f81f`，退出 0。Go、Java 各有 24 次确认及送达，P95 分别为 469 ms、516 ms。Java 恢复 Go 备份后核对了 12 个版本与两类独立故障。[原始 stdout](product-parity-c2b17bd5.txt)

最后已接受且已同步的 main 是 `05870afe28269ed5cfa2a40e535a27df515c09d8`。修复候选等待全新常规与专项独立审查、精确候选 hosted CI、受保护合入、实际 main 验收和安全同步。
