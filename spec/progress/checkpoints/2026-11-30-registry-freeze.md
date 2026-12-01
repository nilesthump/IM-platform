# Registry 架构冻结恢复点

PR115 的候选 `8fb40b1ae4a081dad368d8c73cb5843659c75bf2` 在 `task/LOOP1-PLUGIN-REG-001` 通过独立常规审查与错误处理专项。受保护 actual main `1641505871f86b366c8da08621d1a6c07c1cb429` 已同步至 H:/IM-platform。push 46408277613、PR 46408368217 与 main 46410097629 的适用作业均成功。独立审计核对了 782 条既有路径与索引。逐项回执与内容摘要见[验收收据](../evidence/LOOP1-PLUGIN-REG-001/pr115/freeze-audit.json)。

S1–S3 PASS，REG active，S4 OPEN。ADR-0016 已接受；此恢复点使用 Plugin API v1 与 0001/0002。下一切片形成获准的 Registry 2.0 登记与读取契约及 0003，独立接受后才进入双端实现。

PR116 契约/数据库恢复点为 `21b9e363b005f48d5a8c61abca8dd144fb1715f8`。已接受候选 `58fd4787b97eed9f1d3f6e41bb61f2c4f5a0c313`，push 46422044548、PR 46422095516、实际 main 46423696884 各 14 个作业通过。主仓已同步至实际 main。Registry 2.0 签名 fixture、两个 HTTPS 绑定和增量迁移 0003 生效，原 v1/0001/0002 保留。PR116 未交付 Core 镜像，产品候选另行验收；S4 继续 OPEN。[独立验收及同步](../evidence/LOOP1-PLUGIN-REG-001/pr116/contract-audit.json)

## PR117 产品恢复点

REG 已完成。产品候选 `0057cd808bc7bf8b05b3ea44bc66ae8212d8f525` 经两项独立审查，受保护实际 main `ca69708695f38c31a6333b355a1394559306e747` 已同步。Registry 2.0、v1 双读、增量迁移 0003 和 A01 制品卷组成同一恢复点。两端默认停止 2.0 新写，恢复时逐项核对引用。S1–S3 PASS，S4 OPEN。[产品验收与同步收据](../evidence/LOOP1-PLUGIN-REG-001/pr117/product-pr117-0057cd808bc7-main-audit.json)
