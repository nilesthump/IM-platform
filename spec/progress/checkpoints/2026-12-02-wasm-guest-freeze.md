# Wasm 来宾 ABI 和实例授权冻结

PR120 在 ad869de809afc9f04c2bc58fd1f0762742aaa414 通过两项独立审查，两次托管运行各 14 项通过。实际 main baf923bfbadf075b0cd1359837c38e2180cf4651 通过独立核验并同步到 H:/IM-platform。首次 main 运行遇到迁移容器构建失败，同一提交的完整重跑及逐项结论见[验收收据](../evidence/LOOP1-PLUGIN-WASM-001/pr120-main-audit.json)。

已接受的恢复输入为 Wasmtime 50.0.1、来宾 ABI v1、实例 grants v1、Plugin API v1、Registry 2.0 和数据库迁移 0001–0004。S1–S3 PASS，S4 OPEN。两端产品接入、兼容性和并行 IM 仍待实测。
