# Wasm 来宾 ABI 和实例授权冻结

PR120 在 ad869de809afc9f04c2bc58fd1f0762742aaa414 通过两项独立审查，两次托管运行各 14 项通过。实际 main baf923bfbadf075b0cd1359837c38e2180cf4651 通过独立核验并同步到 H:/IM-platform。首次 main 运行遇到迁移容器构建失败，同一提交的完整重跑及逐项结论见[验收收据](../evidence/LOOP1-PLUGIN-WASM-001/pr120-main-audit.json)。

已接受的恢复输入为 Wasmtime 50.0.1、来宾 ABI v1、实例 grants v1、Plugin API v1、Registry 2.0 和数据库迁移 0001–0004。S1–S3 PASS，S4 OPEN。两端产品接入、兼容性和并行 IM 仍待实测。

PR121 冻结不可按 PostgreSQL 16 值域存储的 Action 参数逐次返回 invalid 并审计。候选 c6c7e68affdbc27cb6bad5f028a05b7bd5955efa 与实际 main 05870afe28269ed5cfa2a40e535a27df515c09d8 已完成独立验收及安全同步。[PR121 主线验收收据](../evidence/LOOP1-PLUGIN-WASM-001/pr121-main-audit.json)

产品任务仍 active，S4 OPEN。共用 worker 已完成六项本地子进程验证。Go、Java 的监督、Core 接入及双 profile 的兼容、撤权、熔断和并行 IM 是下一恢复步骤。[worker 本地结果](../evidence/LOOP1-PLUGIN-WASM-001/worker-verification.md)
