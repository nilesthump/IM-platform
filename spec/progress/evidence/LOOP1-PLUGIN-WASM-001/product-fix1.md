# Go 派发与宿主修复记录

分支 `task/LOOP1-PLUGIN-WASM-001`，修复者 /root/product_fix1。[常规独立审查](product-regular-d59507bc.json) 在 `d59507bc59cdb5433fcc183f443af19c8eb3414c` 发现三项问题。原始字节 SHA-256 为 `914b92d05c648a7edcc15ba7ba8f799103b822c64dabeb78b70a22ebc75df187`。

Go Core 对已领取的调用读取完整、受限大小的 Host 回执。确定的 incompatible 按不可变制品哈希抑制，invalid 按事件、会话、发起成员、插件、版本、类型和制品哈希抑制。与 Java 一样最多保留 256 项，进程重启或记录逐出后可重新检查。未知结果和传输故障仍由原身份恢复。两种确定性失败都不产生资源违规和数据库完成记录。

Go Plugin Host 在取得并发槽位前验证 claim 的精确字段与模块，再按 Wasm ABI 检查事件身份以及三种具体载荷。真实入口保留事件原始字节。宿主测试使用五个冻结事件、有效代理对和 4,096 个补充字符。正例到达指定不存在的 worker 路径并返回启动失败 503；24 项变体和尾随文档均在此之前返回 502。

## 本地验证

- `go -C backend/go test -count=1 -v ./plugin-host ./core -run 'TestWasmHost|TestWasmBridge|TestWasmStorageRange'` 退出 0。使用本机既有 Go 模块缓存，关闭代理。
- `/binaries/fix1-core.test -test.run '^TestWasm(DispatchKnownOutcomes|TransactionAndRevocation)$' -test.v` 在只读挂载、禁网的 PostgreSQL 16.14 UTF8 临时容器内退出 0。测试经实际安装授权、提交消息及 Registry 签名校验领取只有 echo 导出的 Wasm 制品。Host 测试替身依次返回 HTTP 503、未知结果、invalid、incompatible，七次真实扫描观测到的累计派发数依次为 1、2、3、3、4、4、4。原有事务/撤权回归同时通过。命令记录 `C-582850f9-9efc-491d-a3ba-1fac56010f77`。
- Frozen Architecture、全范围架构检查、Plugin v1、Registry 2.0、安装授权与 Python、Node 两项来宾 ABI 校验均退出 0。

恢复工具要求在干净提交上运行 `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`。current.md 的 Verification 段现在包含可解析的命令、结果和实际证据路径。修复运行的命令与退出码由 Recorder `R-20261203T093322Z-57c44ff9-f390-42df-9693-ace593d10dee` 保留。首次启动参数误用了完整提示回执，随后使用同一登记的 prompt ID 成功启动。Docker 首次调用因 sandbox 无法访问引擎退出 1，经受控批准运行同一禁网临时容器通过。

本轮验证覆盖上述 Go 改动。双端真实部署的原有 parity 记录绑定 `89c75bc2`。已同步 main 为 `05870afe28269ed5cfa2a40e535a27df515c09d8`。新的已提交修复候选仍须依次通过两项独立审查、hosted CI 和受保护集成，随后核验 actual main 并安全同步。S4 Gate OPEN。
