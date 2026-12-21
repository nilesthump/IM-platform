# LOOP1-PLUGIN-FIX-001 · 历史 GUI 原图索引

只读资料核对，未作视觉审批。依据 spec/acceptance/client-gui.md，以下是各任务当时批准范围内的对照，不能标为此次截图、现构建或协议证明。当前候选仍需由 Architect 独立审批三端双后端 Chat、已提交消息详情、受限呈现、投票、切换、撤权和失败回退，包括受影响布局的双主题及字号间距极值。

## 复用范围

核对固定源码 9bf6e7b2302c030b6bb7c77d72ac22abba92525e..f6bedc80eb3b7a15ec5d41a97465cf777881efde。PR133 实际主线 ba2b8d950e0584e48693ae6d6c90094e994d2c66 至 PR138 的 clients/ 字节相同。之后若三端产品再变，请重新核对影响。证据路径下文省略 spec/progress/evidence/，本机原件目录 I、G 另列。

- Web 与 Windows 的 Shell 只把群宿主传给 Chat。新增 CSS 限于 message_renderer 和 poll 选择器。Android 的 Auth 增加 chatVote，ViewModel 管理投票与详情清理，原登录、一级导航、好友、设置、主题、个人插件页与通知托盘控件均未由 FIX 改动。九份语言资源各新增 18 个 poll 词条，既有文案未改。Windows workspace 的续期处理增加待核实票据，需新证据验证此情形。
- 既有私聊和普通文本的发送状态、原身份重试、离线历史与 Sync 提示可对照。旧图不证明当前明细按钮的可信点击、插件加载或投票行为。Web 无持久历史。历史 Web 断线时一次旧视图释放未确认。Android 旧图不证明本轮 API 37 APK 运行。
- 旧版 Web 的 AI、Plugin、登录与 Friends 仅对照内容区域和控件语义。UI-REF 原为英中混排。后来加入多语、调整搜索输入状态，后来的 I18N Web3 只审 Chat。Android 旧 Friends 不覆盖此后调整的无结果判断。I18N 的 Windows 最初 28 帧仅供原审认可的页面主体参考，旧 Online 侧栏已由修复的 13 帧取代。GROUP 截图只对照选人，不作普通好友页。旧缓存 21 帧、失败 36 帧和旧 Windows 空白 B-before-retry 未引用。

## 审批与原件

- LOOP1-PLUGIN-UI-001/host/gui/verification.md 末段与 pr133/acceptance.md。下表 P 各候选根目录的 architect.json 绑定全部原图、状态、构建和逐帧 SHA-256，本次按 Git 原始字节重核 14 + 17 + 18 帧。
- LOOP1-CLIENT-I18N-001/accepted-20261013/ 下 acceptance-manifest.json、independent-report.md、independent-hash-inventory.json 对应 99a2dd70fa6c70a69762663ccc7ce38b20013d63。按清单核对本机 I 目录 Web 69、Windows 28 + 13、Android 19 帧。英文托盘补充图源自同任务 runtime-progress-tray-human.json，本次单独计算哈希。中日文托盘沿用原用户核对，无另拍声明。
- LOOP1-GROUP-001/product/completion-20261106/receipt.json 指向 G/architect-final-8b1-1106/report.json，批准 8b1ffea2259e8759a99507856d81b79bc3a82a74 的限定沿用。按该报告和上游 4733 的 Android 原始清单核对 34 + 19 张截图，排除四张图标。
- LOOP1-CLIENT-UI-REF-001/accepted-20261011/ 下 independent-architect-review.md、independent-architect-visual-index.json 与 independent-architect-hash-audit.json 绑定 0f2309bcfc86e4c5d9e9c41a91b1a60b1da9be4d。原审逐看代表图，清单完整性核验不等于逐图审阅。Web 52 帧见 W/manifest.json 与本任务 qualifications.md。另核对 LOOP1-WEB-001/product-approval-20261009/independent-approval.json 中正式 Chromium E 52 帧清单，候选 75f5e6b4f0b678d6ddda2f6765b418fec78f2472。
- 原生通知卡片沿用 LOOP1-CLIENT-GUI-001/win20261008/architect/report.md 和 UI-REF 再核原件。仅对照原生宿主与外观，不证明后续翻译或本轮发送。Desktop 发送 DS 组原始 manifest 记录行为，逐帧 SHA-256 在此直接从归档 Git 字节计算，未声称旧清单含逐图值。


| 目录 | 根路径 |
|---|---|
| P-Web | LOOP1-PLUGIN-UI-001/host/gui/web/3d86bad98a6a62166842e2c30fbe3f4579bdefaa/ |
| P-Win | LOOP1-PLUGIN-UI-001/host/gui/desktop/0f84cc8f7c261e5569f0ebea43196ff02c718acd/ |
| P-Android | LOOP1-PLUGIN-UI-001/host/gui/mobile/3d86bad98a6a62166842e2c30fbe3f4579bdefaa/captures/ |
| W | LOOP1-CLIENT-UI-REF-001/screens/web-full-1bd1a1b/ |
| E | LOOP1-WEB-001/product-fix-20261009-d/screens/chromium-e/ |
| D | LOOP1-CLIENT-UI-REF-001/screens/desktop-matrix-7591a6ad811443f3b30baabffdbeccfd/ |
| DS | LOOP1-CLIENT-UI-REF-001/screens/desktop-5366e364-1b9b-4d28-aff2-4f67c0234bd8/ |
| AS | LOOP1-CLIENT-UI-REF-001/screens/android-state-1171ad0e-d371-45a4-a755-de6df87d5fef/native-originals/ |
| R | LOOP1-CLIENT-UI-REF-001/screens/ |
| OS | LOOP1-CLIENT-GUI-001/win20261008/raw/ |
| I | C:/Users/21441/.codex/visualizations/2026/10/11/01a12b31-cc14-7501-939e-af2463e0f507/ |
| G | C:/Users/21441/.codex/visualizations/2026/10/23/01a16733-cff1-7573-ad3b-65f45068986a/group-completion-20261025/ |

### 审批与索引 SHA-256

| 审批或清单 | SHA-256 |
|---|---|
| LOOP1-PLUGIN-UI-001/host/gui/web/3d86bad98a6a62166842e2c30fbe3f4579bdefaa/architect.json | 4530e991eec5e1d37b0655ee5b47a253c9fe05ec74594f506b503c50915b6b97 |
| LOOP1-PLUGIN-UI-001/host/gui/desktop/0f84cc8f7c261e5569f0ebea43196ff02c718acd/architect.json | 8105ae9b3a339e03edc64db3d91b0463d03f2b885dc73a604ed4b2d3cbc3d2d9 |
| LOOP1-PLUGIN-UI-001/host/gui/mobile/3d86bad98a6a62166842e2c30fbe3f4579bdefaa/architect.json | 4f128198d5ab512a63143c86398387848666568c2564aac62587143c8377cbd6 |
| LOOP1-CLIENT-I18N-001/accepted-20261013/independent-report.md | 68903f710fd165efd9410250ef00c3c4da57d1f750bdb7f2d7905fbf96113cec |
| LOOP1-CLIENT-I18N-001/accepted-20261013/independent-hash-inventory.json | 05761929bd61f963cebdcce7ca52c11a9217e4d51e61cb348ff829ea97005fc7 |
| LOOP1-GROUP-001/product/completion-20261106/receipt.json | 7ffe8e0f113cdb1239440486c0c832c4d7ecda9e7267ccc6cd0a4f77b06e55c8 |
| LOOP1-CLIENT-UI-REF-001/accepted-20261011/independent-architect-review.md | 9d0dd7cf8cf2d4ce451fdc6f2f1c4d82c3d037a63dd29811e4d95629601e1039 |
| LOOP1-CLIENT-UI-REF-001/accepted-20261011/independent-architect-visual-index.json | 47bac9df840a13e64510b300c073038f1facca2757e459cf1ebed62891a3f0cc |
| LOOP1-CLIENT-UI-REF-001/accepted-20261011/independent-architect-hash-audit.json | c028797d0098e5b3ab8df37b1808aae60fb099cf9f82fcd8999c1c31a69fc2a0 |
| LOOP1-CLIENT-UI-REF-001/screens/web-full-1bd1a1b/manifest.json | 142a7836f679816daf2c187b968bbd289ed6222bc9fe01001ca8527ef172207a |
| LOOP1-WEB-001/product-approval-20261009/independent-approval.json | 2f415d4c81b6cdc9a06458bdc2cb044c0ec264b774b19ceb947771962b100ef8 |
| LOOP1-WEB-001/product-fix-20261009-d/screens/chromium-e/manifest.json | 4bb4d0bef6bdfaf9a19a96adc118af1ec8297cb30f9e43f02233a2a64b59edde |
| G/architect-final-8b1-1106/report.json | 32b91b56b670b7e2d2f596c414112e2881853477291ba9206ac95a6b0b4bab6d |

### 原图定位与哈希

| 已批准任务的历史场景 | 原图 | SHA-256 |
|---|---|---|
| Web 群宿主及断线对照 | P-Web/02-default.png | 5ed798d99e7f17815bf35904639d2ee880bf6b4a19b71c21a89ca0d5ac6ffd2f |
| Web 群宿主及断线对照 | P-Web/08-offline.png | df03a2f4fbb386a8216994954921edd02f47cf95383a3ab1c34c7831065d2da8 |
| Web 群宿主及断线对照 | P-Web/09-reconnected.png | 9e67304fc0b15a7c4e51d6160242418fe72b6cd29bae3aea8be04033bde15f9a |
| Windows 主窗口、续期、离线历史和 Sync | P-Win/01-empty.png | 3f2c3c4773e62cd398b29605e8f7cbe5d246ebd4efc2bed4d3f79c97019c7055 |
| Windows 主窗口、续期、离线历史和 Sync | P-Win/07-refresh.png | e44b8de9b6bc1e2efad4b76efd1d37a04581c33c9ee06d9659034379cc4e91cd |
| Windows 主窗口、续期、离线历史和 Sync | P-Win/11-offline.png | 5caaf38aca8fe58e1bde21b12035ab753c7aa9edbf3712f22303530ad0356b02 |
| Windows 主窗口、续期、离线历史和 Sync | P-Win/12-reconnected.png | 2658c6fb88d12f4ef4f1a13fdf5629baef646e98409cec8d89817b6aee256460 |
| Android 群会话、离线历史和 Sync | P-Android/01-default.png | 25790d7aceaaf7b17ccc4a06efe64b562c3ac5e86db69264fdb9a003ec0a8f1c |
| Android 群会话、离线历史和 Sync | P-Android/08-offline.png | 0598778deafc0f380485f2aa685f7e47ee96695b7724034eaa500656b5fa8504 |
| Android 群会话、离线历史和 Sync | P-Android/09-reconnected.png | c684ddae21028f091f4a5308a8f678fc053c4b0bd619c385bb72a4be83156599 |
| Web 登录与会话 | W/login-idle.png | 43d37fe7230bd22c5e10c58a2c620bdfbb15626254f68fcf1b9b55f5600cf39c |
| Web 登录与会话 | W/login-loading.png | 4a1eb450421834c10611311de21234607fd1e7bfdc99d676970358f5467d22e7 |
| Web 登录与会话 | W/login-error.png | 276ebd76ef369e02406dcce1a03af555787c1f04cad9bcc6caee87f6ca3712a3 |
| Web 登录与会话 | W/session-refreshed.png | e5673708946971ff05fc5080ffbeabe765011c0102cd6ad2f1b3d784cba7fbe6 |
| Web 登录与会话 | W/session-logout.png | 4cd15574ad70b96feb72594a7ab4d41ef40aa93b7e61abc22387a92e093f0bb0 |
| Web 登录与会话 | W/session-expired.png | 09c8113304b10353f7c43d1fce568518e70eb12d2ef5b9a69f856c188178cb07 |
| Web 好友 | W/friends-loading.png | fdb2d6833b16f5689b9aa5968dcfaf744bf5a33ab8d87b1384109c1bf5e3a0b8 |
| Web 好友 | W/friends-empty.png | 246135c816eb34033a62cb5d4ddb3bc43578f2d879354014bc01dca752ed957c |
| Web 好友 | W/friends-cold-narrow-max-error.png | df2b9e6d7e91f42f0e0a8c402380f9e0a83016b3f2b21f3f5c22456cbd27f17f |
| Web 好友 | W/friends-success.png | 8b6f265fb9c7e7702e61a3b665337bc1a5b81a9d55130b51cc1ade9033e262e6 |
| Web 占位与偏好 | W/ai-placeholder.png | 8272bc78e888cbb801a3edd0fe3c9832f2516cdd2b9bb492ad96f7e495f9978c |
| Web 占位与偏好 | W/plugin-warm-max.png | 167cd85d33f4e0c3da734be5c22d85f7f95ab823e2b1440f5ed79f96b00fb392 |
| Web 占位与偏好 | W/settings-cold-min.png | c39a3da3d3545a2fa2dccd4830910815866f207d7ba87f08319ca00de45109e4 |
| Web 占位与偏好 | W/settings-warm-max.png | c1b0459babcb4dd32a561a19a4c9a3d69753db3588c1b29c3308a998867c292c |
| Web AI 此前正式审批 | E/ai-placeholder.png | 8272bc78e888cbb801a3edd0fe3c9832f2516cdd2b9bb492ad96f7e495f9978c |
| Web 发送与重试 | I/acceptance-web-real3/en-A-sending-en.png | b4aeacd2dc9311b98d7c277dd69966e724316801d74a70df3bc09ff6da0d5b00 |
| Web 发送与重试 | I/acceptance-web-real3/en-A-failed-en.png | 0b501deae4b0b04d794b45ac06720a6ca96f7a1928a65d40e5016d2609cc09d2 |
| Web 发送与重试 | I/acceptance-web-real3/en-A-sent-en.png | bda318d7ce9a4bdc0bddf8ab77891bd3a7cdb5f60ef8bfbae23ead5a85799fef |
| Windows 登录、状态与偏好修复 | I/native-status-repair/captures/en-initial-login.jpg | 9204071f4149ca2f7bc351f9fd21b4863441c60a0a5beae9fce75fdcc515b1b6 |
| Windows 登录、状态与偏好修复 | I/native-status-repair/captures/en-offline-chat.jpg | 0231d99523e48f6d0f770ab854558ecef02763b3c4d259c58741b8736f85002e |
| Windows 登录、状态与偏好修复 | I/native-status-repair/captures/zh-CN-reconnected-settings.jpg | dfdb6e4f00542226572251a4ab50e38ea0931c9ed372b5feeb34334f11ddccba |
| Windows 好友及占位主体 | I/acceptance-native-captures/zh-CN-friends-maximum.jpg | c99c7f68b5b06d64117b0a559d7b7b765d00ed473505591bc06b6f494ae75716 |
| Windows 好友及占位主体 | I/acceptance-native-captures/zh-CN-ai-maximum.jpg | 28347be2c21f65ab42b9d82db6aee0778ca1d9f7510719461023f22df78baa06 |
| Windows 好友及占位主体 | I/acceptance-native-captures/zh-CN-plugin-maximum.jpg | dbb895b87605f0c36cc530cd8b44cc509dbe51d33be1d41179b8f85efc974db9 |
| Windows 会话失效 | R/desktop-auth-required-297845cf66bf4f58bdea734666d688e6/session-expired-1.png | 5ae378fa2a727e5fd9f6b953e4ecba890cf7cfbd8afc44a09097dc65c11d6b9b |
| Windows 已安装通知 | OS/native-notification-candidate-1.png | 85ca0a51ad84ba852a6d9150244e685f2b49f6af78fd803dd70a94f9271f4535 |
| Windows 真实托盘 | D/desktop_tray.ps1.json.menu-Hide-window.png | 464eb1d444beee4b5a43caeef918b27d620ae2b2191a445484d7bf6895842982 |
| Windows 英文托盘补充 | I/native-preliminary/desktop-en-tray.jpg | 83f50fbc248276a0a95319aab764c15c84328b3d4d84612b40b70438a42c0985 |
| Windows 发送与重试 | DS/A-sending.png | 142f13df698faadb5c5e76062b2739127278ff1289e8752810498ae2849a1245 |
| Windows 发送与重试 | DS/A-failed.png | 64313395f66e2c1a05bc7553966d204ee27e3b21c4ae1c46e2618620a7e18f19 |
| Windows 发送与重试 | DS/A-sent.png | 1ddaf09bf6265b30b0c8aa3b78fe3510d1a4c65c10342a7f9e5b9616366c1c8f |
| Windows 发送与重试 | DS/B-retry.png | bc925b6550c96e91158490fd4e423f8f9bf9b30c077ed6eb12d48dff53ad4d36 |
| Windows 发送与重试 | DS/B-sent.png | bc925b6550c96e91158490fd4e423f8f9bf9b30c077ed6eb12d48dff53ad4d36 |
| Android 登录与好友 | I/pixel2-android-compose-run/captures/en-login.png | 3fadb68f8e345b76db4bf785f5d02ceffdbaffb1e7d274a5051be161ae848af4 |
| Android 登录与好友 | I/pixel2-android-compose-run/captures/en-friends.png | 17c8105985b89e6e8b54ba21457a78f1456cd8589a97ba2e7d599f9a0d31c2b7 |
| Android 设置与占位 | I/pixel2-android-compose-run/captures/ja-JP-settings.png | 5dd5cf0df79d552e62b6cb749d546458e70559eec119ea26c491ebf35e14bdce |
| Android 设置与占位 | I/pixel2-android-compose-run/captures/ja-JP-ai.png | ed4560c7ee21362e79bb70d8d79fb24325177a3e8ebaeb3ce08f900a08fd72e9 |
| Android 设置与占位 | I/pixel2-android-compose-run/captures/ja-JP-plugin.png | 6905c002394622092eba53e4210003aa545d6c1aa1d8669edc0af9b68293001e |
| Android 续期、退出和失效 | R/android-refresh-ui-ref-06c60c15603f49649a32651d7b30032a/native-originals/profile-refreshed.png | 3c9d6d6d592b435ab8f23d7fbbde683b105cbd886bee4c49a161c03b00f76ade |
| Android 续期、退出和失效 | R/android-auth-required-d2d47bb037f84543bc473dd5c771e9b3/native-originals/actual-logout-completed-idle.png | ba627b7b1152164a8871a2589260e20869a1cc7727ea799570c7508b7c624e0f |
| Android 续期、退出和失效 | R/android-auth-required-d2d47bb037f84543bc473dd5c771e9b3/native-originals/actual-session-expired-cleared-idle.png | 6743e4f3ce85739a580f19b3f6371510a857ec3e791214081689495a2b193ce3 |
| Android 发送与重试 | AS/state-A-sending.png | 7b31ce531e595466f52bd4760767fafce479ccc146aaa48b0f19f26be38ddb20 |
| Android 发送与重试 | AS/state-A-failed.png | bc5372ca02ec181dac87d37da48164d3d1ab2478e2cbb8ae3505e11a99405501 |
| Android 发送与重试 | AS/state-A-retry-sent.png | 370c6e3ff1fedb5adb21cdd27818eed742be7acfb8d71da66527c80da0cf05c2 |
| 群选择器三端 | G/web-g09-v2/en-cold-14-compact-selector.png | c49eabfb56ab6a82fd5971156ddfd7cadaac11c80bdbbee036b273583ba7719d |
| 群选择器三端 | G/windows-final-retry-1105/ui/01-create-selected-before-submit-0.jpg | 8efd3637aaa09335c31738c75b772240136b84278c5f378a963bba4e95fea39c |
| 群选择器三端 | G/android-final-runtime-1105/runtime/android-final-entry-1105/captures/android-friend-selection.png | f479d46076ec76dc8b01d0437440694512e7095f8960c829f2bb0acf9cafebdc |
