# REG 架构冻结 · 提交 CI 前错误处理独立专项审查

**PASS**，候选 `8fb40b1ae4a081dad368d8c73cb5843659c75bf2`。审查人为 /root/reg_special，在 /root/reg_review 对此 SHA 的常规审查通过后独立开展。我未参与实现、修复或常规审查。常规报告仅用于确认顺序和 SHA。专项结论覆盖已提交的架构语义，REG 仍为 active，S4 OPEN。真实 2.0 拒绝、恢复、双 profile 与数据库运行尚待契约和产品切片验证。

## 输入与检查范围

审查根目录 H:/.codex/worktrees/reg/IM-platform，分支 task/LOOP1-PLUGIN-REG-001。以已同步的 PR114 主线 10c5cf56f0b09d590ccb7bf22982294a5004aaf8 为 base，逐项阅读 base..候选的完整提交差异。定位并核验唯一 active Task、ADR-0015、ADR-0016、签批原文、canonical §§2–3、6.1、8–11、20、domain/invariants/acceptance 和 v1 契约。采用 governance/error-handling.md、independent-review.md、minimality.md、technology-selection.md 及 execution-boundaries.md。根、HEAD、祖先、分支和起止 clean 状态经 Git 核实。全部 9 项的工作树字节和候选 Git blob 的 SHA-256 一致。基线 canonical ae924126a5d155b4b8057a2b1b3ab82f4a4fbc59fa78c3c2f24c17481cf5456f 与不变的历史 PDF 546915f639f30cd294f11390da3ade2ce6a85b620bf55727c2a90ca6017d7510 另行实算核验。

| 文件 | 输入 SHA-256 | 职责与专项结果 |
| --- | --- | --- |
| spec/architecture/README.md | 7fa5f83551ee11d10019d0f8a125d3520d92c7d4518001d4508ce8824061ef19 | 发现指针准确定位批准与待审候选，S4 OPEN。 |
| spec/architecture/baseline.md | 361b6c853eb929487e5e8046104d04fc45e60bbf5346f71adc2a3778ee4301bd | 正文、批准来源、上版与 PDF 哈希匹配。将批准与独立接受分别列明。 |
| spec/architecture/decisions/ADR-0016-registry-contract-boundaries.md | 93940fad15b0adbd3159da6e6dc2bc28a26dcb470afba23cc13b7e240fb9d10b | 四项决定与原授权一致，失败边界见下表。签名字节、拒绝映射等仍待契约。 |
| spec/architecture/frozen-architecture.md | 9ce1773a03707d370e1cc168e29c59bbe77e48f90050fb5e43ed9c72eab749fe | 唯一正文，仅 §8.1 改动。注册、读取、撤销及授权检查保留真实失败。 |
| spec/progress/current.md | f62e2518a70840c6fffbc43f6decfc6489e77d9b9d858ca4fab5a35f67427d6e | 将 v1 离线基线、冻结候选以及未来验收分开记录；无产品成功声明。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/contract-decisions.md | 5170575b555f854ff8aba87adf566107fd3e90d9e0d8dcfbe641d531faa06939 | 首段说明历史提案；将事务、卷故障与迁移控制列为拟验而非观察结果。原文中待批措辞有历史时间范围。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/human-decisions.md | ad292cb4fce495ecaf6a8b2158c02c7fa74647b07fac033ee0dbfb73e467a4c5 | 人工答复依次涵盖兼容、签名/撤销、资格、pluginId 绑定。未将其他草案内容提升为授权。 |
| spec/progress/evidence/LOOP1-PLUGIN-REG-001/pr114-audit.json | 33a21a3c9c6c26477f007d604a2693c510b4089d6d5e5e2487f0afb7ea00ba05 | scope、phase、candidate、actualMain 明确指向前序启动；未复用作本 SHA 接受证据。 |
| spec/tasks/active/LOOP1-PLUGIN-REG-001.md | fa27591ad91f8229c7301c8101e7e963202133cddbb951cc98b897f421cad616 | 明确局限于四项决定与证据，检查全部路径均获准；未知结果和损坏列为后续验收。 |

## 回退、拒绝与失败的逐项判定

以下为逐项核对实际落入文本的行为。仅 v1 离线结果已实测。全差异未新增生产源码、原生适配器、导入、catch、异步分支、默认成功、异常包装、日志继续、重试框架、兜底层、依赖或弱化测试。

| 位置及故障触发 | 现行依据 | 候选实际规定与审查结果 |
| --- | --- | --- |
| §8.1/ADR-0016，S4 遇 v1 包或 2.0 写上线失败需撤回 | 人工 1，ADR-0015 兼容段 | v1 严格配对继续读写，先双读再新写；只停 2.0 新写，已有身份、字节和引用保留。不会把不合格 2.0 解释为 v1 成功。 |
| §8.1/ADR-0016，清单、实际文件、入口、分离签名或最终包哈希不符 | 人工 2，ADR-0015，SP-D-009/010、SP-I-007 | 按实际载荷和受信公钥核验。空壳、隐藏组件、越界入口、伪造验证通过不得登记；无布尔标记代替真实检查的授权。v1 原有八项预检仍适用。 |
| §8.1/ADR-0016，签发账号、公钥或 pluginId 不匹配 | 人工 4 | Core 在登记时核对三者，拒绝未经授权的插件身份，即使签名能被其他已登记公钥验证。 |
| §8.1/ADR-0016，发布者轮换公钥 | 人工 4 | 新钥继续受同一插件发布权限约束；轮换不允许跨插件签发或越过撤销。 |
| §8.1/ADR-0016，既有签发密钥被撤销 | 人工 2、SP-D-010 | 对其新登记、获取和新加载予以拒绝。历史消息只保留既有读取资格下可用的文本回退，不重新执行受拒制品。 |
| §8.1/ADR-0016，预览主体不符、测试未受邀/未逐人同意、公开版本未经独立审核 | 人工 3，ADR-0015 | 每种用途独立判定，每次重新检查资格；目录可见或本人预览不能代替他人准入。 |
| §8.1/ADR-0016，非目标空间成员、实际授权缺失、撤权/测试资格失效 | 人工 3、SP-I-005 | 获取拒绝，无权者不能观察制品是否存在；受控输出属于授权边界，没有将内部错误当作业务拒绝的兜底。 |
| §8.1/ADR-0016，已授权请求遇身份版本冲突或引用缺失/实际字节损坏 | 人工 3，ADR-0015、SP-I-007 | 冲突与损坏可区分，明确拒绝并报告坏制品，其他正常制品和基础 IM 继续服务。wire 码待公开契约定义。不会返回伪空、伪包或默认成功。 |
| §8.1/提案迁移演练 3，相同请求多次、提交结果未知、同版本不同包 | ADR-0015 不可变身份与幂等要求 | 重试核对原身份与字节；同输入才能收敛，同版本换包明确冲突。不授权盲目重写或提前声称成功。 |
| §8.1/提案迁移演练 3，卷已写入而元数据提交失败 | ADR-0015 受控卷与 Core 登记 | 无已登记引用，孤立内容不能被获取；恢复同时核对卷与数据库，备份需恢复到同一已引用内容。 |
| 提案迁移演练 2、4，纯 UI 不可无损回旧模式、NULL 令旧检查不足 | ADR-0015、§11.4 | 提案要求明确按类型约束，无法无损表示则旧约束回退事务失败，保留旧行、引用及账本；本次没有执行或承诺迁移成功。 |
| 提案第一、三项及 §8.2，旧端不支持呈现或端侧加载失败 | ADR-0015 与已接受 §8.2 | 历史保留文本。端回旧版仍要求授权与兼容，否则默认呈现；没有撤回群配置、授予新权限或掩盖运行错误。 |
| 提案第三项/治理，未知内部故障或不变量破坏 | error-handling.md，§8.1 的已知拒绝边界 | 历史提案要求沿调用链失败；此次文本未添加捕获、归类、伪结果或弱化断言。确切错误码与运行验证等待后续契约。 |

未发现本切片内需修复的遗漏或误报。每个保留机制都有现有安全、兼容或恢复依据；四项决定均限于明示的架构语义。精确签名输入编码、错误映射、真实制品登记与读取、迁移、实际 main 验证与安全同步仍在后续范围。

## 命令与原始记录

以下每行的退出码与毫秒数来自独立 Recorder `R-REG-FREEZE-SPECIAL-01a22c11` 的真实命令。parent 为 `R-REG-01a22c11`，完整 argv 和原始输出摘要见同目录 reg-research/runs/R-REG-FREEZE-SPECIAL-01a22c11/events.jsonl。早期恢复读操作在子 run 初始化之前，差异及独立核验从子 run 记录。Windows 默认 powershell 缺少 Get-FileHash，改用 pwsh 完成恢复检查。首次独立哈希工具将 NUL 用作显式 excludesFile，被 Git 拒绝；以空的常规文件重跑成功。使用显式空 ignore 文件的最终 clean 核查覆盖首个 git status 提示的用户级 ignore 无读取权限。上述两次调用有非零退出并保存在原始记录中。

| 命令 | 退出码 | 毫秒 |
| --- | ---: | ---: |
| git status --porcelain=v1 -b --untracked-files=all | 0 | 94 |
| git diff --no-ext-diff 10c5cf56f0b09d590ccb7bf22982294a5004aaf8..8fb40b1ae4a081dad368d8c73cb5843659c75bf2 | 0 | 391 |
| git log -5 --oneline --decorate | 0 | 110 |
| python -Xutf8 -B contracts/plugin-api/verify.py | 0 | 109 |
| powershell -NoProfile -ExecutionPolicy Bypass -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance | 1 | 2516 |
| pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance | 0 | 25812 |
| python -Xutf8 -B ci/check_architecture.py --scope all --json | 0 | 1093 |
| python -Xutf8 -B -m unittest discover -s tests/architecture | 0 | 33407 |
| python -Xutf8 -B C:/Users/21441/.codex/visualizations/2026/11/30/01a22c11-4f2a-7910-a4f8-53e71be086cc/freeze-specialist-hashes.py | 1 | 391 |
| python -Xutf8 -B C:/Users/21441/.codex/visualizations/2026/11/30/01a22c11-4f2a-7910-a4f8-53e71be086cc/freeze-specialist-hashes.py | 0 | 1484 |

架构检查 violations 为空。恢复检查确认 active、5 个队列、46 个 Task Spec，status_entries=0、diff_lines=0。v1 离线验证 79 例（22 正向、57 负向），16 个变异控制。架构回归发现 99 个测试，1 个 POSIX 符号链接用例依平台跳过，Windows 对应 junction 用例运行。哈希工具检查 HEAD、祖先、分支、根、clean status、九个 Git 与工作树摘要、历史基线/PDF 和 diff --check。finish-run 和 validate-run 均成功，25 个事件，清单 SHA-256 1de3967b2229f2e3f58d8f1959d0213b62b9c5b5b2e5ca215f0fe07a70288668。此研究记录不授予产品或 Stage 验收。

报告文件 freeze-specialist.md；完整报告的 SHA-256 由同目录 freeze-specialist.md.sha256 保存。报告独立生成于库外，未修改仓库、发起 push 或触发 CI。