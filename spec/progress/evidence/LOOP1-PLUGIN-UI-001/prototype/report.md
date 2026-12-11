# 三端授权呈现与撤回实测

本次只验证固定测试材料在真实宿主运行时的行为，为[新版契约提案](contract-proposal.md)提供选型依据。三端使用各自的测试程序和本地授权输入。未接入产品 Registry、真实成员资格或群配置事务。

| 平台与输入 | 授权对照 | 撤回与隔离观察 |
| --- | --- | --- |
| Edge 158，两个回环来源，Registry 2.0 原 CSP | 同一渲染器先在未绑定的窗口请求通道，宿主关闭该通道。绑定的窗口收到一次可见投影。两次独立运行结果一致 | 浏览器拒绝来宾读取宿主标题。撤权后的下一次读取没有产生新投影，iframe 被移除，宿主恢复 Default |
| Tauri 2.12.1 内嵌 iframe，WebView2 158 | 未授权、内容摘要不符均保留原文。授权文档回读 284 × 23.33 CSS px | 卸载后恢复原文。平台回读显示宿主对象和 Web 消息关闭，但 iframe 内仍存在 Tauri 内部对象与宿主初始化标记。未调用敏感接口，不能据此判断可调用原生命令 |
| 独立 Windows WebView2 控件，固定同一 SHA-256 制品，两次分别输入空间 B、A | 宿主仅给 A 合成授权。B 返回 DENIED、回读 Original message、退出时没有创建专属浏览器配置。A 实际渲染 Approved activity，布局 464 × 24 CSS px | 控件没有宿主对象或原生消息接收能力，来宾未观察到两个 Tauri 对象或宿主初始化标记。撤权关闭控件成功，回读原生窗口标题为 Original message |
| Android 模拟器 API 34，系统 WebView 113.0.5672.136 | 受控 HTTPS 来源提供文档及独立脚本。使用 Registry 2.0 原 CSP 的同一 APK 两次安装运行，各认可一个端口操作并显示 Preview ready，用时 10.297 秒与 9.594 秒。另用同一 APK 输入 A、B 两空间。B 未创建 WebView 或端口，0 次操作；A 实际加载两个资源并认可一次操作 | WebView 关闭文件、内容、网络加载及 DOM 存储。宿主撤权、关闭端口、销毁视图，原生 UI 树与截图均确认恢复 Default conversation view |

## 原始结果及复验

- **Web。** [复验说明](web/web-readme.md)、[第一次](web/web-grant-1.json)、[第二次](web/web-grant-2.json)。窗口身份、激活生命周期和 DOM 可见性由实际浏览器检查。
- **Windows。** [两种宿主的源码、锁文件与原始结果](desktop/desktop-sources-receipts.zip)，SHA-256 `2cf69785ca586b1a46b1b56c7c9d8fef091d85e5950bf79716d4711efb7cfcba`。归档内 README 提供两套 build / run 命令。空间对照复用归档中的 native 工程，在临时副本中用 [main.rs](desktop/space/main.rs) 替换该工程的 src/main.rs，再运行 `cargo build --offline --locked`。分别将 PROBE_SPACE 设置为 B、A，每次指定新的 PROBE_PROFILE（尚不存在的目录）与 PROBE_RECEIPT，运行 native-controller-probe.exe。[B 拒绝收据](desktop/space/result-B.json)和 [A 呈现、撤回收据](desktop/space/result-A.json)中的制品摘要相同。
- **Android。** [正式 CSP 的两次原始结果与源码](android/registry-csp.zip)，SHA-256 `9ef4d9d868cb7b881e18c0353eeda947b7e369b3f2f26c7a44f20d6f0792d753`。归档中有固定资源、首次失败日志、两次运行的截图及 measurement.json。按 README 在无个人数据的专用 API 34 AVD 上运行 build.py 和 replay.py，使用新输出目录。另见[空间 A/B 原始对照](android/space-pair.zip)，SHA-256 `02f264d563bf8a469051ba587f4d414281b0125e3bdedc2226d0db01ad8a7882`。同一 APK、固定脚本下，两空间合计运行 17.157 秒，归档含三张截图和两棵 UI 树。早期采用固定 nonce 的[初次正向实验](android/initial-positive-probe.zip)单独保留，不用于证明 Registry CSP。

## 失败、限制与待决策事项

Android 早期加载文档时，缺少准确的历史 URL 导致来源核验失败。换用正式 CSP 后还记录了一次 Activity 重建期间的重复认可，测试程序拒收；调整活动销毁时的退役处理后，两次复验通过。Tauri 首次在平台回调内取测量结果超时，独立取数后成功。Tauri iframe 的宿主初始化标记在最终运行中仍存在，不能把这条路线判为已隔离。

Windows 测量窗口隐藏，得到的是实际布局与原生状态，没有产品截图或可见界面验收。Android 是独立 APK，未验证线上 IM 权限环境。Web 使用合成内容和回环来源。上述结果均不能证明生产包验签、全部预检、授权变化的端到端传输、跨账号逃逸防护、负载上限、历史配置迁移或 S4 Gate。独立 WebView2 路线及新版插槽、权限、格式版本仍待 Human / Architect 裁决。

## 本地基线检查

`pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Development` 检查到 48 张卡和唯一 active UI 卡。`python -Xutf8 -B tools/verify_frozen_architecture.py` 校验正文和历史 PDF 通过。`python -Xutf8 -B ci/check_architecture.py --scope all --json` 返回 PASS，无违规。`python -Xutf8 -B contracts/plugin-api/verify.py` 通过 79 个结果和 16 个变异对照；`node contracts/plugin-api/verify-registry.mjs` 通过 5 个签名包、28 个非法包、25 个按权限读取、20 个登记转换及 2 个 HTTPS 操作。以上命令退出码均为 0。归档与 Windows 补测的研究记录为 R-UI-1212-ARCHIVE，正式验收另查精确提交的双审、CI 和集成收据。
