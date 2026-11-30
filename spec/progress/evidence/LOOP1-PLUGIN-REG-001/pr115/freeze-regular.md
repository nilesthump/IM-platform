# 独立常规审查 · REG 架构冻结

结论 **PASS**。精确候选为 8fb40b1ae4a081dad368d8c73cb5843659c75bf2，基线为已同步 PR114 主线 10c5cf56f0b09d590ccb7bf22982294a5004aaf8。审查人为 /root/reg_review，全新独立上下文，未参与实现、修复、合并。检查已提交的 task/LOOP1-PLUGIN-REG-001 分支，根 H:/.codex/worktrees/reg/IM-platform，开始及结束时索引和工作树均干净。验证仅读取该树。审查覆盖 base..candidate 的全部三次提交和九个路径。

## 变更和依据

核对 handoff、current、唯一 active REG Task、已完成 S3 Gate / S4 ARCH、canonical §§2.1–2.3、3、6.1、8–11、20、ADR-0015/0016、技术、执行、最小性、独立审查与错误处理治理及既有 sync/plugin 契约、领域、不变量、验收、迁移。Task 的四个架构路径只允许落实四项人工批准与发现记录。九个变更文件均在任务范围，正文差异仅 §8.1。README 负责解析，manifest 保存前次规范及 PDF 谱系。机器契约、v1 读写和既有迁移未改，未加入新运行时、第三方库、SQL、公开格式、引擎或宿主。源代码、依赖和运行期导入图无变更。Core 负责版本与授权，校验器证明实际字节及授权；公开机器可验证表示仍由后续 contracts/ 切片提供。

逐项比对人工问答、正文与 ADR。2.0 是登记格式，双读先于新写，S4 持续兼容 v1；发布者按插件预绑定账号与公钥，轮换保留插件授权，防止未经授权的跨插件签发；Ed25519 分离签名绑定 RFC 8785 规范化 Manifest 及文件哈希清单，平台另验包哈希；撤销阻断新登记、获取及新加载，保留历史消息文本回退。每次获取按用途、当前空间成员及实际授权复核，未授权不能探知是否存在，已授权可区分版本冲突与损坏。设计提案另行明确为历史讨论，精确编码、测试向量、拒绝码和迁移仍需按契约层验收。未发现超范围选型、缺失授权或未解决的规范冲突。

重算 canonical 9ce1773a03707d370e1cc168e29c59bbe77e48f90050fb5e43ed9c72eab749fe，PR114 原规范 ae924126a5d155b4b8057a2b1b3ab82f4a4fbc59fa78c3c2f24c17481cf5456f，历史 PDF 546915f639f30cd294f11390da3ade2ce6a85b620bf55727c2a90ca6017d7510，四项批准原文 ad292cb4fce495ecaf6a8b2158c02c7fa74647b07fac033ee0dbfb73e467a4c5。PR114 独立摘要 33a21a3c9c6c26477f007d604a2693c510b4089d6d5e5e2487f0afb7ea00ba05 与其六份上一运行原始收据哈希逐一匹配，候选 push 46401591432、PR 46401686353 与 actual main 46402273947 各自的 SHA、5 成功/8 路径未选、同步分支与保留本地状态归属一致。

## 验证

恢复 46 个任务与 5 个队列，唯一 active。冻结完整性与 99 个架构测试通过（Windows 运行 junction 测试，正常跳过一个 POSIX symlink 测试）。全范围源码检查零违规。v1 离线契约 79 项与 16 个变异控制通过。候选 classify 选择 architecture、source_go、source_java，另需 classify 与 gate。Git 在沙箱内提示无权读取用户全局 ignore，使用 --untracked-files=all 的工作树核验无更改。Recorder 对大输出做脱敏，另在 Recorder 中重跑检查并解析原始结果为 PASS、零违规。

候选没有产品逻辑，Go/Java 真实登记、迁移回放、撤回和故障注入留待后续实现及验收。REG 保持 active，S4 OPEN。下一步由不同 fresh Agent 执行错误处理专项，然后按精确候选 CI、受保护合入、实际 main 验证和同步办理。

Recorder R-REG-REGULAR-01a22c11，父运行 R-REG-01a22c11。结构验证通过，32 个事件。原始命令及 redacted blobs 见 reg-research/runs/R-REG-REGULAR-01a22c11。以下为 Recorder 记录的命令时长。

| 命令 | 退出码 | 毫秒 |
| --- | ---: | ---: |
| git status --porcelain=v1 --branch --untracked-files=all | 0 | 94 |
| git diff HEAD | 0 | 78 |
| git diff --stat 10c5cf56f0b09d590ccb7bf22982294a5004aaf8..8fb40b1ae4a081dad368d8c73cb5843659c75bf2 | 0 | 62 |
| git log -5 --format=%H%09%s | 0 | 47 |
| git rev-parse --show-toplevel HEAD | 0 | 47 |
| git diff --check 10c5cf56f0b09d590ccb7bf22982294a5004aaf8..8fb40b1ae4a081dad368d8c73cb5843659c75bf2 | 0 | 63 |
| pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance | 0 | 28500 |
| pwsh -NoProfile -File tools/verify-frozen-architecture.ps1 -BaseCommit 10c5cf56f0b09d590ccb7bf22982294a5004aaf8 | 0 | 28781 |
| python -Xutf8 -B ci/check_architecture.py --scope all --json | 0 | 1485 |
| python -Xutf8 -B contracts/plugin-api/verify.py | 0 | 172 |
| python -Xutf8 -B -m unittest discover -s tests/architecture | 0 | 26578 |
| python -Xutf8 -B ci/classify.py --base 10c5cf56f0b09d590ccb7bf22982294a5004aaf8 --head 8fb40b1ae4a081dad368d8c73cb5843659c75bf2 | 0 | 125 |
| git status --porcelain=v1 --branch --untracked-files=all | 0 | 110 |
| python -Xutf8 -B -c import json, subprocess, sys out = subprocess.check_output([sys.executable,'-Xutf8','-B','ci/check_architecture.py','--scope','all','--json']) d = json.loads(out) print({k:v for k,v in d.items() if isinstance(v,(bool,str,int))}); print('top-level:',list(d)); print('violations:',len(d.get('violations',[]))) | 0 | 2766 |
