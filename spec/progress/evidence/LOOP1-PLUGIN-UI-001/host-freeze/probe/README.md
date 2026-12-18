# Web 独立渲染来源的浏览器可行性

2026-12-18 在 Windows 上使用无界面 Microsoft Edge 159.0.4402.55、Python 3.12.14、已有的测试工具 cryptography 50.0.2。启动基线为 task/LOOP1-PLUGIN-UI-001 的 fc0a46d3。只读取既有契约并在仓库外运行合成测试。

## 复验

从 H:/.codex/worktrees/u/IM-platform 运行，将脚本放到可写的独立临时目录，P 指向该目录。输出名必须尚未使用。本轮使用 check1、check2。

```powershell
python -Xutf8 -B "$P/probe.py" check1
python -Xutf8 -B "$P/probe.py" check2
```

每次仅绑定回环地址的随机端口。宿主为 HTTPS 127.0.0.1，渲染源为 HTTPS localhost。每次新建独立 Edge 临时配置和两个名称适用的十分钟自签证书。仅在该 Edge 进程添加本次公钥的 SPKI 例外，不修改系统信任。测试结束关闭进程并清理临时配置、证书与私钥。脚本不读取个人浏览器资料。回执只保留路径类别、顺序、摘要和校验结果，不保存 Cookie 值、凭据、加载标识或私钥。

| 文件 | 退出码 | 毫秒 | SHA-256 |
| --- | --- | --- | --- |
| probe.py |  |  | 525c01d7eb6964833de21ac91a53ba06dbb4e7198349fd7878d687971ec5238d |
| check1.json | 0 | 6266 | 36476b6f8dc7dc3aa05cf332eeaf6dee7902c15072424a10681793c29068b3fd |
| check2.json | 0 | 6188 | 545cd7e134d31e64484949f1d9a147d62f2729ba451fc282b7b4927a7afb1465 |

表中为原始文件哈希。两份 JSON 入库时仅将 CRLF 统一为 LF。可对仓库文件执行 `hashlib.sha256(path.read_bytes().replace(b"\n", b"\r\n")).hexdigest()` 复算原始摘要。

## 观察

两次执行各在同一顶层页面先后创建两个 credentialless、仅 allow-scripts 的 iframe。受信宿主用窗口、独立随机值和一次 MessagePort 绑定。文档为 /frame，使用 Registry 2.1 金样中的原始签名 CSP，叠加宿主祖先限制及禁止工作线程、子框架和对象。未发送 CORS 许可头。/boot/{loadId}.js 仅第一次响应签发独立随机的 Secure、HttpOnly、SameSite=None、Partitioned 会话 Cookie，Path 限 /r/{loadId}/。资源按 /r/{loadId}/{sha256} 读取。

每次执行均逐项核对 21 个渲染源请求。10 个成功响应中有两份文档、两份固定启动代码、两次样式、两次 BMP、两次经典脚本。授予前、错误摘要、脚本重复读取、启动脚本重复请求、撤销后读取尚未使用的摘要均两次返回 403。第二个窗口故意使用先前已撤销的加载路径，无匹配 Cookie，返回 403。所有渲染源请求均未带宿主 Cookie、Authorization 或 Referer。样式实际颜色为 rgb(34, 85, 136)，脚本将文字改为 synthetic active。读取 document.cookie、localStorage 和父窗口文档均抛 SecurityError。宿主 frame-src 只允许独立源 /frame，两次 location.replace 到宿主非授权路径均触发拦截，无目标请求。

## 对照和限制

最初在受限命令环境运行 edge.py edge1，未收到浏览器请求，退出 1。允许启动隔离浏览器后，同一脚本 edge2 返回 0。仅由 /frame 响应设置临时 Cookie 时，不透明沙箱的脚本和样式不携带该 Cookie。isolation.py edge3 返回 0，启动脚本响应设置的 Cookie 可用于经典脚本、CSS 与 BMP。对照中模块及 SRI 在不透明沙箱且未提供 CORS 时受阻。添加 allow-same-origin 后，同顶层同渲染源的后续窗口可读前一窗口写入的临时状态。最终方案保留不透明来源，未开启 allow-same-origin。首次按最终路径测试 delivery.py delivery1 错将 21 个请求预期为 23 个，退出 1。probe.py 改为逐项核对方法对应的资源类别、顺序、Cookie 绑定和状态，共 21 条。

本实验采用合成会话、授权开关和经典脚本。仅直接取用金样 CSP、CSS 和 BMP，未执行金样的 ES 模块。合成服务只模拟串行请求，不覆盖生产并发、宿主认证、发布者签名、双后端受控卷、真正的资格变更或服务端校验。不同浏览器和并行活跃窗口仍需另验，单次导航拦截也不能证明所有网络路径已隔离。产品仍须按当前身份、会话、用途、版本、权限、原始摘要和加载归属独立验证并撤权，不能以路径或 Cookie 单独授权。此记录仅证明该浏览器的交付机制可行。
