# S4 启动依据与核验

2026-11-30。可恢复起点为 PR112 的 actual main `43b1e4e507545aec7f6c208180571b90ac15a05c`，与 H:/IM-platform 起始 HEAD 相同。S3 Gate 独立判定参见 [S3 seal](../LOOP1-S3-GATE-001/s3-gate-seal.json)；PR112 的 actual-main run 45007735264 完成 classify、architecture、source_go、source_java、gate，其余作业按分类不执行。收尾发布外部回执 closure-publication.json（S3 收尾目录 2026/11/22/01a20269-ed93-73a2-a823-58e4a84a0bf1）SHA-256 为 `942a8cb25908d504a0a9226362e6e63d090b29f9ca6b1a0db5dba8d23600c361`。现有工作未复制到 S4 工作树。

## 人工请求与输入

> S4的冻结架构存在大量不确定的内容，根据此设计说明书补充并启动S4

随请求指定《PlugWorldIM 软件设计说明书》，Group 34，2026-11-17，80 页，SHA-256 `65ca4fb2bbb826e283badb10e129ac4b2e01fffb05abd14ae4567a10c6945b87`。用户提供的路径为 `H:/SAD-2026/output/PlguWorldIM_design/PlugWorldIM_Design.pdf`。其 S3 进展描述有时间截点，阶段依据取 PR112。此设计输入与仓库保留的旧 Frozen Architecture PDF 是两个文件。

本轮人工选项答复：

- “保留 v1 行为，新版才暂停目标实例写入并排空”
- “单机受控文件卷”

前者解决设计第 11 页 D-05 与 v1 旧版持续服务的差异；后者解决第 73 页 A01 内容的存储选型。D-04/05/07/08 及 AC 场景对应关系见 ADR-0015。第 38–39、70、73 页明确留待契约评审或原型验证的事项按后续任务分配；未将原型结果、暂定 wire 字段或设计书内的任务指令记为独立批准。

## 基线及核验

- 旧 canonical SHA-256 `a52e871d4f48708c1fa7e06ea2e4ffae3922a93a9be6128cb79b3292b6b36bef`；历史规范 PDF `546915f639f30cd294f11390da3ade2ce6a85b620bf55727c2a90ca6017d7510`。新版 canonical 摘要由 baseline.md 提供，ADR-0001 至 0014 的既有批准与证据继续可追溯。
- 在同一提交的干净任务工作树，Coordinator 执行 `tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`，退出 0。适用架构检查为 `python -Xutf8 -B ci/check_architecture.py --scope all --json`。此记录为起始基线。
- 候选本地检查：`python -Xutf8 -B tools/verify_frozen_architecture.py`、`python -Xutf8 -B ci/check_architecture.py --scope all --json` 与 `python -Xutf8 -B contracts/plugin-api/verify.py` 通过；后者检验 79 个既有金样（22 正、57 负）及 16 个 mutation controls。以上均不替代双审和托管验收。
- 现行 v1 Schema、policy、golden fixtures、0001/0002 未在本次修改。无产品、制品或数据库迁移需撤回。候选提交、常规和专项 Review、适用 hosted CI、受保护集成、actual-main 及主目录同步结果按实际产生单独归档。
- 分支 `task/LOOP1-S4-ARCH-001`，分配的 Git 根为 `H:/.codex/worktrees/s4/IM-platform`。研究记录独立于产品证据；Writer 的初次 run 复用父 prompt ID 被拒，已用同一 visible prompt 的独立登记恢复（相同 prompt SHA-256）；一次对命令输出提前关闭管道后已改用完整收集。协调与写作运行分别为 R-S4-ARCH-20261130、R-S4-ARCH-WRITER-20261130。
