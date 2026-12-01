---
task_id: LOOP1-PLUGIN-WASM-001
title: 业务插件 WASM 宿主、权限、资源限制与熔断
status: backlog
owner: /root
stage: S4
gate: S4
---

# Goal

从已登记、已授权的业务制品加载确定版本，在独立 Plugin Host 中执行 WASM。Go 与 Java profile 对同一制品、输入、权限和资源故障产生等价结果。当前准备工作限于宿主原型比较和技术决策。

# Inputs

通过 `spec/architecture/README.md` 和 baseline.md 解析并校验 canonical §2.1–2.3、§3、§6.1、§8、§9、§10（SRC-01 至 SRC-07）、§11、§18.3、§20；适用 ADR-0015 与 ADR-0016。执行 `spec/governance/` 下的 minimality、execution-boundaries、independent-review、technology-selection、error-handling。

业务依据为 `spec/domain/sync-plugin.md`、`spec/invariants/sync-plugin.md` 与 `spec/acceptance/s0-sync-plugin.md`。契约取自 `contracts/plugin-api/v1.schema.json`、`contracts/plugin-api/policy-v1.json`、`contracts/plugin-api/registry-v2.schema.json`、`contracts/plugin-api/registry-policy-v2.json`、`contracts/http/registry.openapi.json`、`contracts/fixtures/sync-plugin/golden.json`、`contracts/fixtures/registry/golden.json` 和数据库迁移 0001、0003。设计资料的来源、授权原话及待验证事项见[领取记录](../../progress/evidence/LOOP1-PLUGIN-WASM-001/intake.md)。

# Technology Authorization

`BLOCKED_BY_ARCHITECTURE` 适用于产品实现。ADR-0015 将引擎、约束适配和具体配额留给本任务。用户已同意先验证 Wasmtime，允许评估内嵌引擎与 Host 管理受控进程。原型已给出两种方式的测量和宿主独立计量对照。用户已批准以共用受控 Rust worker 为方向起草并用 Echo/Poll 校准。具体条款、数值及产品用技术仍待架构批准、冻结与独立验收。

# Dependencies

LOOP1-PLUGIN-REG-001 done。PR117 验收 Registry 产品，PR118 验收并同步收尾，实际 main 为 `8bd8f86b6b958138ca83cc98bdc94aa441f158bf`。当前工作树从该提交分配。WASM 排在 §20 中首个依赖已满足的位置。

# Allowed Paths

- spec/tasks/backlog/LOOP1-PLUGIN-WASM-001.md
- spec/progress/current.md
- spec/progress/evidence/LOOP1-PLUGIN-WASM-001/**

以上为当前领取与原型证据的 allowed_paths。产品启动时须按已接受的选型和实际责任收窄并列出产品路径。

# Error Handling Review

业务插件已识别的超时、trap、资源越限按现行熔断规则处理；未知宿主错误和不变量失败必须传播，原型区分测量失败、插件故障与宿主故障。产品冻结、实现和任何修复候选均按 `spec/governance/error-handling.md` 在推送前依次完成 fresh 常规审查及另一 fresh 错误专项，并记录各自精确 SHA、范围、生产文件及结果。

# Acceptance

1. 原型用相同固定输入比较两种部署，记录正常执行、内存和执行量限制、中断、连续异常及并行 IM 的观测与局限，并保留命令、版本和原始结果。裁决前不采用原型数值作为产品指标。
2. 产品在 Go、Java 两个真实 profile 下从 Registry 的获准业务制品取用同一版本。验证权限受限的 Host bridge、只读分页查询、Action 逐次鉴权与幂等审计，及拒绝对数据库、宿主文件、任意网络和其他实例内存的直接访问。纯 UI 制品不得产生后端加载、执行、订阅或后台任务。
3. 以实际执行验证获批资源额度，逐次核验连续三次超时、panic 或越限后的 AUTO_DISABLED、Owner 通知及独立 IM 正常收发；按契约验证成功调用后的连续计数。检查实际服务职责、依赖方向及两端同输入结果。
4. 产品交付须有最终 SHA 的独立双审、适用 hosted CI、受保护集成、实际 main 验收和主目录安全同步。S4 Gate 另行验收。

# Forbidden

本阶段禁止将实验依赖装入产品、修改冻结架构或公共契约、凭静态向量宣称运行时隔离通过。UI 宿主、完整生命周期、Echo/Poll 发布与阶段 Gate 属于后续任务。

# Minimality

当前复用 Registry、既有 Plugin API、熔断阈值及两个 profile 的 plugin-host 边界；原型仅回答部署与限额问题，不引入额外服务、运行时或通用框架。

# Verification

`tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance` 验证队列和恢复记录。`python -Xutf8 -B tools/verify_frozen_architecture.py`、`python -Xutf8 -B ci/check_architecture.py --scope all --json`、`python -Xutf8 -B -m unittest discover -s tests/architecture` 和 `python -Xutf8 -B contracts/plugin-api/verify.py` 检查基线；原型及双端产品另行执行真实行为验证。

# Evidence

[领取记录与基线](../../progress/evidence/LOOP1-PLUGIN-WASM-001/intake.md)；[PR118 收尾验收与已同步主线](../../progress/evidence/LOOP1-PLUGIN-WASM-001/pr118-main-audit.json)。[ADR-0017 送审草案](../../progress/evidence/LOOP1-PLUGIN-WASM-001/calibration/ADR-0017-wasmtime-worker-draft.md)及[校准方法、结果和重放包](../../progress/evidence/LOOP1-PLUGIN-WASM-001/calibration/report.md)包含 794 条执行、6,912 条调度结果、存储事务对照与 344 条并行 IM 消息。

# Handoff

工作树 `H:/.codex/worktrees/w-3259/IM-platform`，分支 `task/LOOP1-PLUGIN-WASM-001`。/root/writer 负责本次任务记录，/root 协调原型与架构裁决。上次稳定检查点 `spec/progress/checkpoints/2026-11-30-registry-freeze.md`。S1–S3 PASS，S4 OPEN。WASM 产品实现、双审与 CI 尚待启动。

# Next Action

由独立常规审查者和不同的错误专项审查者先后审核草案最终提交。两项结果、精确 SHA 和 hosted 验证随任务分支送审 PR 登记。请架构负责人裁决草案中五项限额与部署条件，决定正式冻结、验收并同步后激活产品任务。
