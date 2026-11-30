---
task_id: LOOP1-PLUGIN-REG-001
title: Registry 分类登记与不可变制品
status: backlog
owner: unassigned
stage: S4
gate: S4
---

# Goal

向获准空间提供可验证、不可变的确定版本；同一登记重试得到同一结果。首个切片为可独立验收的 Registry 契约，随后才实施 Core 登记与制品卷读取。

# Inputs and dependencies

S3 PASS、LOOP1-S4-ARCH-001 独立接受并同步；canonical §§2.1–2.3、3、8–11、20，ADR-0015，spec/{domain,invariants}/sync-plugin.md、spec/acceptance/s0-sync-plugin.md；现行 contracts/plugin-api/{v1.schema.json,policy-v1.json}、contracts/fixtures/sync-plugin/golden.json、contracts/database/migrations/0001_initial.up.sql。激活前核验 canonical SHA、技术决定与 AGENTS.md 指定治理文件。

# Allowed Paths

- spec/tasks/backlog/LOOP1-PLUGIN-REG-001.md
- spec/tasks/ready/LOOP1-PLUGIN-REG-001.md
- spec/tasks/active/LOOP1-PLUGIN-REG-001.md
- spec/tasks/review/LOOP1-PLUGIN-REG-001.md
- spec/tasks/done/LOOP1-PLUGIN-REG-001.md
- spec/progress/current.md
- spec/progress/evidence/LOOP1-PLUGIN-REG-001/**

当前仅限契约准备与任务记录。收到具体契约范围、兼容及安全决定后，在相应实现之前明确列出获准的新 Schema、policy、fixture、增量 migration 及其验证文件；产品阶段再按 Core/部署职责逐文件列出写入范围并走独立验收。公开契约仍唯一位于 contracts/。

# Technology Authorization

A01 单机受控文件卷、Core 与现有 PostgreSQL。签名算法、信任根及发行/撤销策略须经架构与契约评审冻结。现有验证器接收的布尔值不能证明真实文件通过验证。

# Acceptance and verification

旧 v1 仍严格要求 backend/renderer 配对，既有版本哈希保持。登记合法三类包并检验签名、入口、清单和内容；拒绝非法后端、隐藏组件、同版本异包和伪造检查结果；同请求重试、入卷成功但登记失败、被引用内容缺失或损坏、仅能访问获准制品均有可重复结果。以新旧数据演练增量迁移、双版本读取和撤回新写；不得靠删除数据恢复。真实双 profile 以及适用精确 HEAD CI 验证产品切片。`python -Xutf8 -B contracts/plugin-api/verify.py` 只检验原契约向量。

# Forbidden and next action

不得发布未冻结的 wire 格式、改写原 v1/0001、加入 WASM 引擎、UI 宿主、生命周期实现或自动清理。架构先决条件通过后，先提请登记契约与迁移评审（新版标识和字段、签名规范与信任、版本资格/兼容窗口）；哪些决定待批记录在 ADR-0015。此 backlog 未取得产品写权限。
