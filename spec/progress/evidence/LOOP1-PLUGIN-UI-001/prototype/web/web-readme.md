# Web 沙箱窗口复验

使用 Node 和本机 Chromium 系浏览器。从仓库根运行下列命令，将浏览器路径和收据路径替换为本机值。

```text
node spec/progress/evidence/LOOP1-PLUGIN-UI-001/prototype/web/web-probe.mjs <浏览器可执行文件> contracts/plugin-api/registry-v2.schema.json <输出收据.json>
```

宿主和来宾使用两个回环来源、独立临时浏览器配置和 Registry 2.0 原 CSP。宿主只接受匹配本次绑定的窗口及通道。最终脚本在真实 Edge 下运行两次，结果保存在 web-grant-1.json 和 web-grant-2.json。浏览器拒绝来宾读取宿主页标题，未绑定的窗口没有收到投影，绑定窗口收到一次投影。撤回后的下一次读取遭拒，窗口移除，宿主恢复默认区域。

web-result.json 是先前单个窗口正向实验的原始收据，未测第二个窗口。当前脚本包含后续增加的对照，复跑时应比较 web-grant-1.json 和 web-grant-2.json。本实验不使用产品账户、真实 Registry 签名包或持久化插件偏好。
