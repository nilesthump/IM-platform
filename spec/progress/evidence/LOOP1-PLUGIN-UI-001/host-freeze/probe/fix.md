# 独立错误专项后的复验

分支 `task/LOOP1-PLUGIN-UI-001`。专项报告 `error-2c5685c89c27759642778b3f9cc5783af3804313.json` 的 SHA-256 为 `990456e276e4e42e602d6596a16871c5423a04eef9a15448fa83afcfb9c34c6a`，原候选被拒绝。两项修复均待新提交重新双审。这里记录本地结果，未接入真实产品或签发授权。

## 检查器

`client_policy` 仅在文件读取和解码处将 I/O、无效 UTF-8 归为输入不可用，仅在 JSON 解析处处理格式错误。缺少或更改批准、摘要不符、策略形状不符继续拒绝。加载器与校验回调的内部错误直接传播。执行 `python -Xutf8 -B -m unittest discover -s tests/architecture -p test_client_technology.py -v`，31 项通过。分别在模块加载与校验回调注入 AttributeError 和 ValueError，逐一核对抛出的异常对象身份，另测批准文件变更和缺失。

## 探针版本与判定

[初次实验](README.md)、check1.json 和 check2.json 保持原样。它们绑定候选 `2c5685c89c27759642778b3f9cc5783af3804313` 保存的旧脚本，SHA-256 为 `525c01d7eb6964833de21ac91a53ba06dbb4e7198349fd7878d687971ec5238d`。可用以下命令查看。

```text
git show 2c5685c89c27759642778b3f9cc5783af3804313:spec/progress/evidence/LOOP1-PLUGIN-UI-001/host-freeze/probe/probe.py
```

旧版在写出前记录预期状态，线程错误可只打印。旧回执不能独立证明拒绝已送出。新版先完成响应体写入及刷新，再登记实际响应。主线程接收请求，等待所有工作线程结束，将原始线程异常带回主进程，含标准 HTTP 处理器本来只记录的超时。只有核对完全部结果才写出回执。禁用 Python 断言立即失败。

宿主与框架将脚本错误和未处理的 Promise 拒绝作为失败上报，诊断仅保留错误类别。访问隔离能力只接受预期的 SecurityError。正常资源被拒与网络故障都可能触发元素 onerror，因此还要求每项匹配服务器实际完成的响应。

中间版本仅监听页面事件，向跨来源经典脚本注入未处理拒绝时错误地退出 0。该 Edge 环境没有向页面派发这个拒绝，但进程诊断有 `Uncaught (in promise)`。最终版并行排空诊断管道，仅在内存中核对控制台。必须同时观察到两次已知导航 CSP 拦截，且没有 Uncaught，避免无诊断时通过。结果仅适用于本次 Edge 和合成脚本，不能证明其他浏览器或任意来宾的异步错误均可观察。

## 实测

2026-12-18 UTC。沿用初次实验的隔离方法，Edge 159.0.4402.55、Python 3.12.14、cryptography 50.0.2。每轮新建临时浏览器配置和一份覆盖两个回环名称的临时证书，仅对该进程指定本次 SPKI。无个人资料、真实凭据或持久信任修改。将本目录 `probe.py` 原字节复制至空临时目录，令 P 指向该目录，在分配的工作树根执行。

```powershell
python -Xutf8 -B "$P/probe.py" fixed1
python -Xutf8 -B "$P/probe.py" fixed2
```

两次分别退出 0，耗时 6047、6078 毫秒。每次两个独立加载，共 10 个 200 和 11 个 403，逐项核对响应顺序及浏览器结果，均观察到两次 CSP 拒绝且未发现未捕获异常。原始输出与入库文件仅换行不同，CRLF 转 LF。脚本使用 LF，运行与入库 SHA-256 均为 `4190c9bdf7de93237bf7ceacbe6558fd203b2a6b7fab8ce2da4c63e9459e2f80`。

| 文件 | 原始 SHA-256 | 入库 SHA-256 |
| --- | --- | --- |
| [fixed1.json](fixed1.json) | 5b74522d54e01dc0bf0e38cb677cf3533026b520e22d9a1c2076ae7d47a3055f | a09b8709ecacfddfdbed09f67711b4f4e106335d6b92d75d9dd4000b76428d76 |
| [fixed2.json](fixed2.json) | 7b2db8e241def65f0660d821aa330f8b96982f41c9e4a3e527b08a627a3a8e9b | ffceabec95ab3f018ed18c5a5b5adb566141e2df48bee8e80e56391f97a765ba |

每个反例单独从最终脚本复制并在临时目录注入。除优化模式外均实际运行 Edge。以 `python -Xutf8 -B "$P/<脚本>.py" <新输出名>` 复验。以下各次均退出 1，无回执生成。对应 Recorder 运行 `R-UI-FREEZE-DELIVERY-FIX-2c5685c8`。

| 脚本 | 注入位置与操作 | 实际观察 | 毫秒 |
| --- | --- | --- | --- |
| write | 写响应体前对 403 抛出 RuntimeError | 原异常随工作线程堆栈传回主进程 | 4906 |
| timeout | 同位置对 403 抛出 TimeoutError | 标准 HTTP 超时处理后原异常仍传播 | 5375 |
| late | /outcome 调用 done.set() 后等 4.5 秒再抛出 RuntimeError | 已有正常浏览器结果，仍因迟到错误失败 | 6328 |
| script | 在 classic 设置文字之后追加 `throw new Error("unexpected script error");` | 框架上报 error | 4860 |
| rejection | 同位置追加 `Promise.reject(new Error("unexpected rejection"));` | 两次已知 CSP 事件，两个 Uncaught | 6000 |
| probe | 命令增加 `-O` | 启动即拒绝 | 453 |
