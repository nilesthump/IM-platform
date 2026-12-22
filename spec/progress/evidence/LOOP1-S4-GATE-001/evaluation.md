# S4 插件平台验收依据

## 核对范围

§15、§20 和附录 A 要求两套后端、三个真实宿主和四个签名样包。六项前置任务在五个队列中各有唯一的 done 卡。逐项沿 PR140 第一父链追溯，前置 S3 的判定见 [S3 验收](../LOOP1-S3-GATE-001/s3-gate-seal.json)。以下按实际验收提交引用历史证据，本轮不重新运行产品或重拍。

| 项目 | 受保护主线与原始材料 | 支持判定的观察 |
| --- | --- | --- |
| 分类与边界 | [PR113 3c4a2b63](../LOOP1-S4-ARCH-001/acceptance/arch-audit.json) | ADR-0015 区分业务、声明式与自定义 UI。Core 持有授权和副作用，Plugin Host 只执行获准的业务包。后续决定至 ADR-0022，Plugin API v1 旧配对仍保留。 |
| 登记与恢复 | [PR117 ca697086](../LOOP1-PLUGIN-REG-001/pr117/product-pr117-0057cd808bc7-main-audit.json) | 两个 TLS profile 各 20 个登记序列、25 次获取和 28 个负例。核对签名、资格和不可变内容。Go 备份到 Java 恢复 12 个引用，覆盖目录损坏、丢失、摘要不符。 |
| 执行与限额 | [PR122 bc9f2c07](../LOOP1-PLUGIN-WASM-001/pr122/pr122-main-audit.json) | 双后端经受限 Wasmtime 进程验证撤权重授、内存限制、连续三次触发停用、Owner Sync、审计拒绝和旧数据。各有 24 组 WSS ACK 与投递观测。 |
| 呈现与沙箱 | [PR133 ba2b8d95](../LOOP1-PLUGIN-UI-001/host/gui/pr133/acceptance.md) · [隔离与恢复](../LOOP1-PLUGIN-UI-001/host/gui/verification.md) | 三端共 49 张，核实跨源 iframe、独立 WebView2 和受限 Android WebView。修订 2 同版撤权恢复，3 拒载不兼容模块，4 恢复。Android 单独登记 1.2.1 做隔离测试。Web 曾有离线释放未确认。 |
| 生命周期 | [PR136 515f6088](../LOOP1-PLUGIN-LIFE-001/product/acceptance.md) · [复测](../LOOP1-PLUGIN-LIFE-001/product/verification.md) | 两套实现覆盖安装、启停、升级、回退、卸载留存和修订竞争。跨类拒绝、排空期间撤权、审计失败及暂停后复核均有验证。非空状态换版限当前格式与相同模块摘要，在途或提交未知须暂停核实。 |
| 样包与旧端 | [PR139 74c7632f](../LOOP1-PLUGIN-FIX-001/product/acceptance.md) · [运行与失败记录](../LOOP1-PLUGIN-FIX-001/product/verification.md) | PR138 冻结的同版业务包、受限投票与迁移 0008。WSS、历史与 Sync 保留文本，旧端连续读取。最终两人 parity 使用同一 Web 构建，Echo 执行 3 次并产生 1 个动作，Poll 执行 4 次、3 个动作、2 份存储。Go 到 Java 恢复 16 版。三次托管运行 50897898941、50898098951、50902562171 各 14 项成功。 |

## 同一输入在真实端上的结果

[样包摘要与版本](../LOOP1-PLUGIN-FIX-001/product/fixtures.md) · [逐帧清单、运行收据、环境与复现步骤](../LOOP1-PLUGIN-FIX-001/product/gui-verification.md) · [历次审批与修复](../LOOP1-PLUGIN-FIX-001/product/verification.md) · [最后一次视觉影响判定](../LOOP1-PLUGIN-FIX-001/gui/architect-e2-impact.md)

| 真实宿主 | 正式画面 Go / Java | 损坏回执 E1 Go / Java |
| --- | --- | --- |
| Edge | 17 / 17 | 18 / 18 |
| Windows Tauri | 17 / 17 | 18 / 18 |
| Android Studio 模拟器 API 37 | 19 / 19 | 20 / 20 |

本轮只读复算 106 + 112 张及 UI 隔离 49 张原图的 SHA-256。12 份 FIX 运行收据中的 packages 与 steps 按产品验证所述排序、紧凑编码后，摘要同为 `74161efd515b1707fb63be831a5e11b88cff2ef32032acfa697f99e4ab82e4d5`。原始版本和失败记录保留。独立 Architect 审批按各轮实际截图绑定，E2 沿用 E1 展示范围。

六个组合的 11 步均从群修订 0 开始。声明式在 1 加载，自定义在 2 加载，同修订失权撤下再恢复，3 加载 Echo。两类纯 UI 的六项后台计数均零，核对 Core 筛选、两次源扫描及观察窗口中 Host TCP 计数不增，业务包正对照候选由 0 变为 2。每轮 Echo 执行 3 次只回复 1 条。单人 Poll 执行 3 次、2 个动作、1 份私有记录，选择时零尝试，确认后计票 [0,1]。撤权后回退至文本。1.0.0 换至 1.0.1 时实例修订 1 到 2，群仍为 3，旧引用不被重写。损坏回执显示未确认，按原身份核实已计票。

## 收尾与完整性

[PR140](https://github.com/nilesthump/IM-platform/pull/140) 父提交依次为 `74c7632f3f1c84298a92f4887d876c9591b9fbba` 和 `63d94273937d80dcadc688211b905909a0bb937e`，合并树与后者相同。除任务和进度外相对 PR139 无差异。主目录和 origin/main 均在 `cf157ad91443a87775efda743c150562ef638c46`。原分支 recovery/s1-handoff-20261001 保留，收据前后 783 个本地路径相同。三次 Actions 50918447222、50918517412、50919797591 各有 classify、architecture、source_go、source_java、gate 五项成功，另八项未选中。

原始目录 `C:/Users/21441/.codex/visualizations/2026/12/21/01a29629-dc0a-78e0-a43a-40d967360b84/closure/`。按候选完整 SHA 读取前 3 项，最后一项按合并 SHA。复算的文件 SHA-256 如下。

| PR140 收据 | SHA-256 |
| --- | --- |
| regular · /root/regular_63d94273 | `b14c84b4dfcdf977475b13bd0a33845fba1d6109d8a622b8be0a047227512406` |
| error · /root/error_63d94273 | `aa63fe3a57ed48813cf0c7f45ab277d28969107f6b56406d828009dc8700185a` |
| integration · /root/integration_63d94273 | `1b7f00d9ee29ce244f13bb65d9e31443ee941f9b6ff336ed546e90c9519af53a` |
| sync | `c58ccde30d799009ced70d12d37d4b9f907af31679356f7d8aa06964d8241f8b` |

## 基线与限制

核验 v1.1 正文 `ab409ef0dfea181a6dc6600cae0245ae661ba829049eeb400640ba1418165eb9` 与历史 PDF。主目录有原有工作，Acceptance 退出 1。挂载同提交的干净工作树后，任务卡列出的四条基线命令均退出 0，恢复检查 24.48 秒，架构检查 1.52 秒、零违规，架构测试 104 项中 Windows 跳过 1 项，仍有 maxsplit 弃用警告。测试子进程的单个新缓存触发干净保护，移出后才创建任务分支。

Poll 为固定午餐选项、真实计票。断网、超时和空 502 仅做受控验证。Java 曾出现 Echo 已提交、执行结果未确认，保留在途领取以防重复。早期异常回包及 TLS 错误根因未确定，同版复跑通过。ADR-0004 的好友授权拒绝仍延期。 REG、WASM 主线曾遇 429，同提交第二轮通过。LIFE 保留早期超时和失败尝试。FIX 既有 4 项符号链接跳过不计通过。无新增产品偏离或未决 S4 验收项。以上支持提交独立判定，S4 仍为 OPEN。

研究记录 R-S4-GATE-COORD-20261222、R-S4-GATE-MATRIX-20261222、R-S4-GATE-RECEIPTS-20261222。初始读取早于记录，按不完整恢复处理。PowerShell 包装器传参失败后用原 Python 入口重试。首次 Git 远端查询连接重置，GitHub API 核实主线。研究记录与验收分开。
