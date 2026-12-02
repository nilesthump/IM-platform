# Wasmtime 执行架构冻结恢复点

PR119 将 ADR-0017 候选 `23046a1f30926de95674e81b221c12abf0997b0c` 合入实际 main `401e4745c77d1bda28a137dff1d91218d1cebafd`。任务分支为 `task/LOOP1-PLUGIN-WASM-001`。正式候选的独立常规审查和错误处理专项均通过。push 46811935614、PR 46811942814 及实际 main 46812391521 的适用作业成功。同步至 H:/IM-platform 时保全 782 条原有本地路径和原分支索引。逐项作业、精确提交与回执哈希见[验收收据](../evidence/LOOP1-PLUGIN-WASM-001/adr-0017-acceptance.json)。

恢复时使用 canonical 哈希 `8fb94c898d661f1b409d29c3b999a5b56393838c10532646ce87a81de02d2242`、Plugin API v1、Registry 2.0 及数据库迁移 0001–0003。S1–S3 PASS，S4 OPEN。Wasmtime 50.0.1 工作进程与获批配额已冻结。业务来宾 ABI 与发起成员当前权限按 ADR-0018 独立冻结，产品接入及两个 profile 的 IM 尾延迟仍待验证。
