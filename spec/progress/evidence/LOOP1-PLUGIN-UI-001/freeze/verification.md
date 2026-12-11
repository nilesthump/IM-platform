# 群会话呈现架构与契约冻结核验

工作树以 PR124 已验收 main `6ccfc4259d50b675119969c671aff9917605b813` 为基线。冻结前在干净树执行 `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Acceptance`，退出 0，五个队列、48 张卡、工作区变动 0 条。Research Recorder 运行 `R-UI-FREEZE-AUTHOR-1212` 记录实际命令。

## 架构与签署来源

- `python -Xutf8 -B tools/verify_frozen_architecture.py` 返回 0。ADR-0019 位于 §6.1、§8.1 和 §8.2。正文 SHA-256 为 `a1a8dd0000d1d1beb14e07930d7596ca26c96f256949b84c33fb68ca8ac121eb`。校验器核对 manifest 与 Human 批准文件的原始字节摘要；历史 PDF 核验通过。
- `python -Xutf8 -B -m unittest discover -s tests/architecture` 返回 0，99 项中 98 项通过、1 项平台专属测试跳过。`python -Xutf8 -B ci/check_architecture.py --scope all --json` 返回 PASS，violations 为空。
- `pwsh -NoProfile -File tools/verify-loop1-ctrl-002.ps1 -Mode Development` 验证五队列、48 卡及唯一 active UI 任务。干净提交由独立审查与托管 CI 在 Acceptance 模式另验。

## 机器契约与兼容

`python -Xutf8 -B contracts/plugin-api/verify.py` 通过既有 v1 的 79 个结果与 16 个变异对照。`node contracts/plugin-api/verify-registry.mjs` 对保留的 2.0 与新版 2.1 签名输入、有效和无效制品、按用途与实例授权和宿主能力完成离线校验，退出 0。两项均沿用既有 CI 验证入口。

```text
PASS Registry 2.0 offline contract: 5 signed packages, 28 package failures, 25 scoped reads, 20 registration transitions, two HTTPS operations.
PASS Registry 2.1 surface contract: 3 signed packages, 9 package failures, 23 grant/host cases, 10 mixed-format registration/read transitions.
```

## PostgreSQL 迁移与回退

在隔离 PostgreSQL 16.14 上，以 `DB_TEST_ENABLE=1 PGHOST=127.0.0.1 PGUSER=postgres PGDATABASE=postgres python3 -Xutf8 -B -m unittest discover -s tests/database -v` 实跑 17 项，23.989 秒、零跳过、退出 0。收据中的两个 0005 SQL、migrate.py 与测试文件摘要均与本候选字节一致。覆盖旧行、旧账本和不可变身份、无新行时回退、含 2.1 行时拒绝有损回退及事务恢复。[原始收据](pg16-migration.json)

`python -Xutf8 -B -m unittest discover -s tests/contract/group -p test_verification_failures.py` 运行 7 项，退出 0，验证基础设施验收脚本对缺少 0005 等账本错误报告失败。

实际三端签名制品加载、两种 Core 的 2.1 产品登记与授权以及产品级隔离仍由后续实现与验收覆盖。常规审查、错误专项与主线集成按最终 SHA 单独记录。

## 独立审查与读取授权修复

首次冻结候选 `537527ada41af73add40cbb4a788c6520181eeb6` 的常规审查判定架构 PASS、机器契约 FAIL。审查者仅将两个 PUBLIC 读取案例的主体换成获得读取授权的普通群成员，两个格式的验证器都得出 403，预期为 200。原始常规审查收据保存在 [首次审查](C:/Users/21441/.codex/visualizations/2026/12/10/01a260e1-0433-72c3-a9c2-c94f5a730251/release/regular-537527ada41af73add40cbb4a788c6520181eeb6.json)，SHA-256 为 `c675977cd542b61a6f12727ea4bbbdb9a01b9e6da04e509d95428248cd0a8e0f`。修复者在原提交重跑该审查的 `check_reader.py`，两个差异均可复现。

验证器从已登记版本保留原发布者、签名公钥与包摘要。读取时按该版本核对发布者的当前绑定，读取主体仍按其会话成员身份、用途、精确版本 grant 与独立审核判定。2.0 与 2.1 各自覆盖有读取资格的普通成员成功。撤销发布者绑定后，即使另一发布者共用该密钥，或调用方提交关联其他密钥的预期摘要，也须拒绝读取。已提交的 2.1 登记回执重放也须重新验权。

`node contracts/plugin-api/verify-registry.mjs` 退出 0，既有 2.0 检查全部通过，2.1 通过 3 个签名包、9 项拒绝、23 个授权/端条件和 14 个混合格式转换。修复研究记录为 `R-UI-1212-FIX-READER`。修复候选须重新依次接受常规独立审查和错误专项。
