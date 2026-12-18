# 双后端的历史兼容与隔离交付

LOOP1-PLUGIN-UI-001 本阶段的产品提交为 `87492c50427fd942879e7abba21ea6d6389fe89c`，分支 `task/LOOP1-PLUGIN-UI-001`。已同步基线为 [PR131](pr131-main-audit.json) 的 `a242a1d6b890f9d45751ee554a3c84ba2d733dd4`。本记录只描述本地验证，任务 active，S4 OPEN。

**证据更正**　旧版 Edge 探针存在误判。原 02、04、05 回执不能用于证明重放的状态和全程无错。最终依据见文末 dded5657 的专项复核和新版实测。

## 范围和预期

- 历史读取使用现有会话与成员资格，按消息 kind 选取 TEXT 或 PLUGIN 的原始回退文本。旧端页面保持身份、次序与分页，独立详情只使用消息原版本的渲染引用。损坏的文本或引用使读取失败。历史不依赖当前安装或取包权限。
- TLS 入口以 SNI 和 Host 区分应用与独立渲染站点，外部请求不能自行指定内部标识。生产引导为一份无导入、能直接作为经典脚本运行的严格 TypeScript 文件，由两个 Core 从只读挂载提供。部署测试保留签名 CSP 并单独施加祖先、嵌套框架和工作线程限制。
- 每个 Core 最多保留 4096 个加载记录，每秒最多处理 512 次相关操作。两个限制用于满足契约的内存和请求上界，属于当前实现参数。按单调时钟从框架创建起计 60 秒，重启后失效。逐加载串行化绑定、读取和释放，逐文件重查会话、成员、发布者、配置和已签名字节。仅依赖现有数据库行锁，未引入持久化授权、迁移或插件后台逻辑。
- 已知资格失效拒绝读取，内容损坏和内部错误失败，渲染站点不披露错误正文。引导在来宾启动前关闭一次性端口。来宾不能通过状态报告请求宿主操作。通道销毁与默认回退仍由后续真实客户端负责。

## 实测

从 `H:/.codex/worktrees/u/IM-platform` 运行，使用已锁定 Web 构建和临时 Compose 项目。两次 parity 都在命令前将本机测试用 WABT 目录加入 PATH。先运行 08543a08 的本地检查，随后在 87492c50 上重跑受影响的检查。命令、退出码和耗时来自 `R-UI-DELIVERY-1219`。表中以 `$D` 表示该运行的外部 delivery 目录。

| 事件 | 命令 | 退出码 | 毫秒 |
| --- | --- | --- | --- |
| 142 | `python -Xutf8 -B tests/e2e/parity.py` | 1 | 392234 |
| 150 | `python -Xutf8 -B tools/verify_sync_transport.py` | 0 | 188 |
| 152 | `python -Xutf8 -B contracts/websocket/verify.py` | 0 | 125 |
| 154 | `python -Xutf8 -B tools/verify_frozen_architecture.py` | 0 | 219 |
| 156 | `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 0 | 1609 |
| 158 | `python -Xutf8 -B -m unittest discover -s tests/architecture` | 0 | 27328 |
| 160 | `node contracts/plugin-api/verify-registry.mjs` | 0 | 313 |
| 162 | `python -Xutf8 -B contracts/http/verify-group.py` | 0 | 781 |
| 164 | `python -Xutf8 -B -m unittest discover -s tests/contract/group` | 0 | 44546 |
| 168 | `python -Xutf8 -B tests/clients/web/verify.py` | 0 | 16406 |
| 175 | `python -Xutf8 -B $D/targeted.py java` | 1 | 31500 |
| 188 | `python -Xutf8 -B $D/targeted.py java` | 0 | 103860 |
| 189 | `python -Xutf8 -B tests/e2e/parity.py` | 0 | 579094 |
| 192 | `go -C backend/go test ./...` | 0 | 6093 |
| 194 | `git diff --check a242a1d6b890f9d45751ee554a3c84ba2d733dd4..HEAD` | 0 | 110 |
| 196 | `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` | 0 | 33578 |
| 199 | `python -Xutf8 -B $D/edge.py go go-edge-02` | 0 | 32485 |
| 203 | `python -Xutf8 -B $D/edge.py java java-edge-02` | 0 | 47156 |

### 失败与复查

初始历史实现用 51af0659 提交。任务卡缺 `allowed_paths` 标记，架构检查与回归各有一处失败。37d36eba 补回标记并保持路径范围。历史实现运行 `R-UI-HISTORY-1219` 同时发生一次 Recorder 写锁冲突，事件记录缺少一次命令结束。原记录保持 FAIL，已保留 instrumentation_warning 并串行复查，记录结构验证通过。Go 实现 36949ccf 和 Java 实现 08543a08 均已提交。Java 首轮沙箱中 testCompile 无法解析先前编译的产品类，复跑原 Maven verify 命令，编译、5 项测试及打包通过。

首次 parity 在 Java 的未引导绑定拒绝用例失败，Java 定向检查也复现。两端均返回预期的 403 和错误码，但 Go 复用 Registry 文案，Java 复用会话文案。87492c50 统一会话拒绝，并让群外和无资格用户分别尝试未被使用的加载。拒绝校验保留整份响应比对。最终完整复跑覆盖两端的混合私聊和群聊页面、原版引用、撤权、损坏文本、空查询、表单正文、证明确认、重复及并发读取、损坏文件、实际过期、释放和重启。复查 Web、Sync、ACK、纯 UI 与 Wasm 以及跨后端恢复。两端 Web 构建 SHA-256 均为 `1b20c6dd263dc2bf46755284aeb1ef07c52f31690a50c3e60abb72a07cd8298d`，Java 恢复 Go 的 PostgreSQL 和 A01 备份后验证 16 个版本与两类独立故障。ADR-0004 延后的好友授权反例没有计入通过。

架构全量无违规，104 项回归中 103 项通过、1 项平台条件跳过。群与渲染相关契约 42 项通过。控制面验收核对 active 与唯一队列。控制面验证不代替托管验收。

### 真实浏览器的范围

原版 Edge 验证程序（dded5657 的 edge.py）复用实际 TLS 启动、测试 CA、隔离账号与清理，单独选择本阶段的签名包验证。仅该测试进程将 `IM_RENDER_PARENT` 配置为临时 HTTPS 本机测试页。测试页通过受限中转驱动宿主授权，渲染框架直接连接受信任的实际渲染站点。浏览器使用一次性配置和两个临时 TLS 公钥的精确绑定，未安装系统证书。页面不持有账号令牌。重现时用同一 Python 运行环境、Docker Desktop、Node、Edge 和现有测试用 cryptography，在指定工作树运行表中两条 edge 命令，将脚本路径指向本目录，将脚本按原字节复制到临时输出目录并使用新回执名。库内 JSON 只统一换行。探针拒绝优化断言，部分子请求故障汇总向上传播，覆盖缺口见文末，测试项目由原有清理流程核对归属后移除。

[Go](go-edge-02.json) 与 [Java](java-edge-02.json) 都使用 Edge 159。每端独立登记一个新签名的经典脚本 1.1.1，与原样保留的 1.1.0 模块样包分别加载。经典脚本验证不可访问父文档、Cookie 和本地存储，检查实际 CSS 颜色和位图尺寸，并在同一框架重取脚本收到失败。两端均观察到加载成功、脚本重取失败事件和释放。旧模块样包均触发一次预期的语法错误、失败通知及释放。用独立 HTTPS 用例确认每种资源的字节、响应码、缓存与授权边界。探针未实现 Chat、用户选择、完整的端侧预检或 GUI，不能证明三端宿主验收。

实现、验证和收据由 /root 整合。当前主目录既有文件归原所有者。提交后按任务卡所列路径独立记录常规审查、错误专项、候选和实际主线 CI 以及主目录同步。

## 4193da9e 的独立审查及修复

/root/reads_regular 对 29 个文件作常规审查，复现 R1 和 R2，结论 FAIL。未推送此候选。原始外部报告 `regular-4193da9e8786be0900a4a2be1bc6ac97fdb4538b.json` 位于任务卡所列目录，SHA-256 为 `d53466bcf4f377eb4d886658999f3fc2d49408180e3bbf7f905151486259a852`。首次 TLS 启动健康检查失败，两次以完整证书校验重跑复现。审查运行 `R-UI-READS-REGULAR-4193da9e` 结构验证通过。

R1 为 Java 处理历史读取畸形查询时，创建 URI 抛错，导致 500 和日志回显。R2 为应用站点对加载和释放路径的重复斜杠分别重定向或反射路径。/root/reads_fix 在 `bc2151306decb898dffe5735c560dbcdde3e035d` 修复，补充两后端通过真实 TLS 路径的拒绝、关联、无缓存、日志和无状态变化检查。

首次修复在扩展检查中仍出现路径前缀和重复坏字段的差异，修复人进一步统一了两端行为。R-UI-FIX-4193-1219 事件 97、99 分别通过额外路径探针与四套专项。复测使用同一工作树、测试项目归属和 Recorder。事件 284 运行时源文件仍有变动，仅以事件 295 的完整复测作为修复后的 parity 记录。启动前和修复提交后均核对本阶段 29 个文件的原字节，清单摘要为 `1843ff7ceb2b5a224f2671558a26df32cde60b067fe92f3862b602ecb8d2a463`。完整 parity 重新执行，另见 [Go 浏览器](go-edge-04.json) 与 [Java 浏览器](java-edge-04.json)。对修复后的最终提交重新进行常规和错误专项两项独立审查。以上本地和先前审查结论均不能授权推送。

| 事件 | 命令 | 退出码 | 毫秒 |
| --- | --- | --- | --- |
| 295 | `python -Xutf8 -B tests/e2e/parity.py` | 0 | 631328 |
| 296 | `python -Xutf8 -B $D/edge.py go go-edge-04` | 0 | 41266 |
| 300 | `python -Xutf8 -B $D/edge.py java java-edge-04` | 0 | 78766 |
| 301 | `python -Xutf8 -B tools/verify_frozen_architecture.py` | 0 | 344 |
| 303 | `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 0 | 3594 |
| 305 | `python -Xutf8 -B -m unittest discover -s tests/architecture` | 0 | 55093 |
| 307 | `python -Xutf8 -B -m unittest discover -s tests/contract/group` | 0 | 46531 |
| 310 | `go -C backend/go test ./...` | 0 | 5297 |

## 2c1382af 的独立审查及修复

/root/reads_regular2 对 31 个文件作常规审查，复现 R3 和 R4，结论 FAIL。未推送此候选。原始外部报告 `regular-2c1382affd88af1ab8169c64439b47b00727f393.json` 位于任务卡所列目录，SHA-256 为 `c3c5595355f091732c700880fad273f938695242e8c329761950e4beea5a0d1e`。审查人确认 R1、R2 修复有效，又通过独立故障注入与两轮真实 HTTPS 断链发现两处不可缓存策略遗漏。审查运行 `R-UI-DELIVERY-R2-2C1382AFFD` 结构验证通过。

R3 为 Go Gateway 无法连接 Core 时的 502 缺失 no-store，R4 为 Caddy 无法连接 Gateway 时的同类遗漏。/root/reads_transport_fix 在 `dd378f822eb78d08ab04dedfaa7d991b214e871e` 修复，补充两端在独立测试项目中依次断开上游的故障测试，覆盖六条路由的空响应、不可缓存、无重定向和日志检查。

修复人运行 `R-UI-READS-TRANSPORT-FIX-1219`。事件 63 复现原故障，事件 83 在最终版用专用探针验证 24 个中断请求和正常及拒绝路径。Go 和 Java 两端都在 Gateway 记录 6 次原始失败，Caddy 分别记录 6 和 13 次，后者含启动时探测。保留代理错误原因并过滤请求内容。修复运行共 106 个事件，结构校验通过。

本次协调者在事件 366 和 404 核对了测试启动前和提交后的 31 个路径，原字节相同，清单 SHA-256 为 `25882bf8c1f93cfd285c6ebb13b7bfacc6d6f2227e693546b0ec674da8a86cb8`。Recorder 记录只读检查 375 的结束事件时发生锁冲突，事件 384 重跑成功。事件 420 明示记录缺口，未补写缺失事件。该检查不参与测试判定。架构测试 103 项通过，保留 1 项原有平台跳过，群契约 42 项通过。

复测使用同一工作树、测试项目归属和 Recorder。完整 parity 使用同一 Web 构建 `1b20c6dd263dc2bf46755284aeb1ef07c52f31690a50c3e60abb72a07cd8298d`，双端各自通过两层中断，Java 从 Go 备份还原并核实 16 个版本。沿用 ADR-0004 的好友添加拒绝延期项，不计通过。另见 [Go 浏览器](go-edge-05.json) 与 [Java 浏览器](java-edge-05.json)。对修复后的最终提交重新进行常规和错误专项两项独立审查。以上本地和先前审查结论均不能授权推送。

| 事件 | 命令 | 退出码 | 毫秒 |
| --- | --- | --- | --- |
| 368 | `python -Xutf8 -B tests/e2e/parity.py` | 0 | 694750 |
| 369 | `python -Xutf8 -B $D/edge.py go go-edge-05` | 0 | 42266 |
| 370 | `python -Xutf8 -B tools/verify_frozen_architecture.py` | 0 | 172 |
| 372 | `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 0 | 4110 |
| 374 | `python -Xutf8 -B -m unittest discover -s tests/architecture` | 0 | 53062 |
| 377 | `python -Xutf8 -B $D/edge.py java java-edge-05` | 0 | 70172 |
| 379 | `python -Xutf8 -B -m unittest discover -s tests/contract/group` | 0 | 60250 |
| 382 | `go -C backend/go test ./...` | 0 | 2218 |
| 408 | `python -Xutf8 -B tools/verify_sync_transport.py` | 0 | 141 |
| 410 | `python -Xutf8 -B contracts/websocket/verify.py` | 0 | 94 |
| 412 | `node contracts/plugin-api/verify-registry.mjs` | 0 | 140 |
| 414 | `python -Xutf8 -B contracts/http/verify-group.py` | 0 | 359 |
| 416 | `python -Xutf8 -B tests/clients/web/verify.py` | 0 | 14593 |

## dded5657 的常规与错误专项审查

候选 `dded5657a677755e14735fa0ef58a257abb8ad03` 未推送。两项独立审查逐一校验了 33 个文件。下列原始收据在任务卡所列外部目录。

| 审查人 | 结果 | 文件 | SHA-256 |
| --- | --- | --- | --- |
| /root/reads_regular3 | PASS | regular-dded5657a677755e14735fa0ef58a257abb8ad03.json | b25084a06b105ee4577ef0f6727e19c9beab13a1d4c85972ff3cb6b2cf997c55 |
| /root/reads_error | FAIL | error-dded5657a677755e14735fa0ef58a257abb8ad03.json | 1b277da8d6d5ddd883d3bf11eb51976bfdeec90765f0876b530a96eedbf00ee7 |

常规复验覆盖双后端 TLS、实际会话替换后撤权、并发绑定、退群后释放和两层中断。错误专项复现三项探针缺陷。E1 在合成服务返回 500 时仍将浏览器脚本失败当成 403。E2 在成功信号至销毁之间，重复握手触发的异常被已经完成的 Promise 忽略。E3 中转服务在结果响应写入时的超时没有传播。两项 Recorder 运行 `R-UI-REGULAR3-DDED5657` 与 `R-UI-DELIVERY-1219-ERR-DDED5657-A` 分别以 PASS 和 FAIL 结束并通过结构校验。

旧版回执 02、04、05 原样保留，只能确认旧版观察到的事件。它们无法确定同次浏览器重放的响应码，也不能排除晚到的异常。合成 500 只在故障测试中注入。旧版探针可由 `git show dded5657:spec/progress/evidence/LOOP1-PLUGIN-UI-001/delivery/edge.py` 恢复。

/root/edge_fix 在 `586246c01c52dd3ec9353f9ab4b35a287bf5d5db` 修复。仅改动验证工具和证据。`git diff --name-only dded5657 586246c01c52dd3ec9353f9ab4b35a287bf5d5db` 的差异全部在本证据目录内。产品、部署和原有 parity 验证代码仍与事件 368 所核验的提交一致。

新版 [Edge 驱动](edge.py) 与 [网络观察器](observe.mjs) 使用本机已有的 Edge 159、Node 24.16.0、Playwright 1.62.1，保留两项临时 TLS 公钥绑定与原签名。浏览器在 HTTPS 上限定 HTTP/1.1。按实际框架、方法、资源类型、URL、顺序和状态核验，无重定向，要求 no-store。重放须是同一脚本首次 200 后的空 403，仅在 Content-Length 为 0 且无 Transfer-Encoding 的完整响应上接受 Edge 的 `net::ERR_ABORTED` 拒载事件。其余网络失败均不能通过。页面记录销毁前的晚到错误。中转服务汇总超时与线程异常并在所有线程退出后裁决。

[Go](go-edge-06.json) 和 [Java](java-edge-06.json) 每端分别观测经典脚本 200 后重放 403，原模块 200 后出现预期的导出语法错误，两次绑定与释放。浏览器报告不落盘加载标识、凭据或请求地址。旧驱动摘要 `253dbe27f5cffe90709a67fdf297adb8efe5b2ea5f57b45566678c481d87c611`。复现新版时从分配的工作树运行命令，`$D` 是本目录。若已有回执，按原字节复制驱动、观察器和[故障测试](test_edge.py)到新的临时目录并用其替换 `$D`。工具拒绝覆盖现有回执。

运行 `R-UI-EDGE-FIX-1219` 使用先前记录的本机环境。事件 54、56 的早期合成实验因浏览器拒载事件和语法错误名称断言失败，事件 58 是一次 Go 临时诊断，均不计验收。最终合成对照自身成功。重放 500、非空 403、网络中断、重复握手、结果写入超时和迟到线程异常各自导致子进程失败且无回执。

| 事件 | 命令 | 退出码 | 毫秒 |
| --- | --- | --- | --- |
| 62 | `python -Xutf8 -B $D/test_edge.py` | 0 | 52218 |
| 64 | `python -Xutf8 -B $D/edge.py go go-edge-06` | 0 | 33093 |
| 66 | `python -Xutf8 -B $D/edge.py java java-edge-06` | 0 | 48266 |
| 73 | `python -Xutf8 -B ci/check_architecture.py --scope all --json` | 0 | 2797 |

最终候选仍需重新取得常规独立审查和不同审查人的专项通过。三端实际 Chat 宿主及 GUI 验收另行进行。
