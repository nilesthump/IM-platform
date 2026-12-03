# 共用 Wasmtime worker 本地验证

工作树为 `H:/.codex/worktrees/w-2228/IM-platform`，任务分支为 `task/LOOP1-PLUGIN-WASM-001`，已验收起点为 PR121 实际 main `05870afe28269ed5cfa2a40e535a27df515c09d8`。

[独立收据](pr121-main-audit.json) 保留签署者原始字节，SHA-256 为 `6d9a207727ab3aed6ccefab0ac2c190579e1afcac2d5d02be70201ae6fe116a5`。

在 `backend/plugin-host/worker/` 执行以下命令。Linux 镜像为 `rust:1.97-slim-bookworm`，编译目标为静态 x86-64，使用 `RUSTFLAGS=-C target-feature=+crt-static` 和既有离线依赖缓存。

```sh
cargo test --locked --offline --target x86_64-unknown-linux-gnu -- --test-threads=1
```

命令退出 0，六项子进程测试全部通过。配置依赖锁后运行冻结的 callback.wasm，核对 Query、Action 与契约金样相等。四页可用；初始五页、启动段或处理函数增长超过四页时均产生资源拒绝。两个单独执行均可完成的有限工作量串联后触及同一份 fuel。来宾 trap、无效交换区、不兼容制品、损坏的监督器帧及可信桥接等待越过截止时间具有独立验证。最初的五页失败和锁文件整理分别保存在研究运行 R-WASM-WORKER-2228 与 R-WASM-WORKER-2228-FIX 中。

产品服务仍须监督每实例和每宿主槽位、控制编译和阻塞等待、处理结果未知，并验证 Core 的授权、事务和普通 IM。双端适配器应在交给 worker 前验证事件，在接受其 Q 帧后校验请求与结果的模式和授权。
