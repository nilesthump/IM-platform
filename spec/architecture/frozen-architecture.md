# 面向十万级在线连接的可扩展分布式即时通信平台

**架构基线 v1.1 · Frozen Architecture · Loop 1 执行版**

**正式架构方案 · Loop 1 可执行基线 · AI Agent 工作手册**

## 决策状态

本文件把当前对话中已冻结的架构决策固化为唯一执行基线。新 Agent 可据此启动，但不得绕过 contracts/ 中的机器可验证公共契约，也不得把未来目标写成当前能力。

| 文档属性 | 值 |
| --- | --- |
| 版本 | v1.1 |
| 基线日期 | 2026-09-30（原始基线 2026-09-19） |
| 执行周期 | Loop 1: 三个月 / 12 周预算窗口 |
| 推进机制 | 里程碑门禁驱动；Gate 提前通过即可立即进入下一阶段 |
| 当前容量验收 | 单机 8C / 16GB / 3TB；5000 authenticated WSS users |
| 未来容量目标 | Loop 2: 双机十万认证连接、N+1、定向路由与高级分布式状态 |

适用对象：架构负责人、实现 Agent、测试 Agent、Reviewer、CI/CD 维护者。
规范性关键词：MUST / MUST NOT 表示不可违反；SHOULD 表示默认遵循；MAY 表示允许但非必需。

## 目录

现行章节及附录索引；原 PDF 页码仅用于历史来源定位，不限制现行规范的修订。v1.1 冲突消解依据 ADR-0003；历史格式迁移仍由 ADR-0002 记录。

- [0. 执行摘要](#section-0) · 原 PDF 第 5 页
- [1. 项目目标、成功定义与边界](#section-1) · 原 PDF 第 6 页
  - [1.1 目标](#section-1-1) · 原 PDF 第 6 页
  - [1.2 Loop 1 成功定义](#section-1-2) · 原 PDF 第 6 页
  - [1.3 非目标与延后项](#section-1-3) · 原 PDF 第 6 页
- [2. 冻结架构原则与变更治理](#section-2) · 原 PDF 第 7 页
  - [2.1 Frozen Architecture 变更协议](#section-2-1) · 原 PDF 第 7 页
  - [2.2 权威顺序](#section-2-2) · 原 PDF 第 7 页
- [3. 系统总体架构与部署单元](#section-3) · 原 PDF 第 8 页
  - [3.1 三个物理部署单元](#section-3-1) · 原 PDF 第 8 页
  - [3.2 运行 profile](#section-3-2) · 原 PDF 第 8 页
  - [3.3 Loop 1 单机部署](#section-3-3) · 原 PDF 第 8 页
- [4. 领域模型与业务不变量](#section-4) · 原 PDF 第 9 页
  - [4.1 账号与 Session](#section-4-1) · 原 PDF 第 9 页
  - [4.2 好友与唯一私聊](#section-4-2) · 原 PDF 第 9 页
  - [4.3 群聊最小实现](#section-4-3) · 原 PDF 第 9 页
  - [4.4 消息身份与序号](#section-4-4) · 原 PDF 第 9 页
- [5. 消息写入、Outbox 与实时 fan-out](#section-5) · 原 PDF 第 10 页
  - [5.1 发送事务](#section-5-1) · 原 PDF 第 10 页
  - [5.2 NATS 与 Gateway fan-out](#section-5-2) · 原 PDF 第 10 页
  - [5.3 群聊 fan-out](#section-5-3) · 原 PDF 第 10 页
- [6. 客户端状态、本地存储与离线同步](#section-6) · 原 PDF 第 11 页
  - [6.1 三端差异](#section-6-1) · 原 PDF 第 11 页
  - [6.2 Optimistic write 与状态机](#section-6-2) · 原 PDF 第 11 页
  - [6.3 SQLite 事务不变量](#section-6-3) · 原 PDF 第 11 页
  - [6.4 双层 Cursor](#section-6-4) · 原 PDF 第 11 页
  - [6.6 Web 完成后的 S2 客户端补充](#section-6-6)
  - [6.7 建群、成员添加与三端群聊接入](#section-6-7)
- [7. HTTPS/WSS/TLS 与认证协议](#section-7) · 原 PDF 第 12 页
  - [7.1 登录与 Token](#section-7-1) · 原 PDF 第 12 页
  - [7.2 WSS 状态机](#section-7-2) · 原 PDF 第 12 页
  - [7.3 Session 缓存一致性](#section-7-3) · 原 PDF 第 12 页
  - [7.4 传输与日志安全](#section-7-4) · 原 PDF 第 12 页
- [8. 插件平台架构](#section-8) · 原 PDF 第 13 页
  - [8.1 包结构与公共 API](#section-8-1) · 原 PDF 第 13 页
  - [8.2 Custom Render Bundle](#section-8-2) · 原 PDF 第 13 页
  - [8.3 WASM 后端 Sandbox](#section-8-3) · 原 PDF 第 13 页
- [9. 插件版本、热插拔与回滚](#section-9) · 原 PDF 第 14 页
  - [9.1 安装](#section-9-1) · 原 PDF 第 14 页
  - [9.2 升级与双版本共存](#section-9-2) · 原 PDF 第 14 页
  - [9.3 Disable / Uninstall / Purge](#section-9-3) · 原 PDF 第 14 页
  - [9.4 官方兼容 fixtures](#section-9-4) · 原 PDF 第 14 页
- [10. Monorepo 与规范控制面](#section-10) · 原 PDF 第 15 页
  - [10.1 spec/ 各目录的职责](#section-10-1) · 原 PDF 第 15 页
- [11. 公共契约与双后端实现](#section-11) · 原 PDF 第 16 页
  - [11.1 唯一权威](#section-11-1) · 原 PDF 第 16 页
  - [11.2 等价而非同构](#section-11-2) · 原 PDF 第 16 页
  - [11.3 Golden Contract Tests](#section-11-3) · 原 PDF 第 16 页
  - [11.4 数据库迁移](#section-11-4) · 原 PDF 第 16 页
  - [11.5 公开 Sync HTTPS 绑定](#section-11-5)
- [12. AI Development Loop](#section-12) · 原 PDF 第 17 页
  - [12.1 Task Spec 模板](#section-12-1) · 原 PDF 第 17 页
  - [12.2 状态队列](#section-12-2) · 原 PDF 第 17 页
  - [12.3 Git 工作模式](#section-12-3) · 原 PDF 第 17 页
- [13. Agent 启动与交接协议](#section-13) · 原 PDF 第 18 页
  - [13.1 强制读取顺序](#section-13-1) · 原 PDF 第 18 页
  - [13.2 Handoff 必填项](#section-13-2) · 原 PDF 第 18 页
  - [13.3 Checkpoint 规则](#section-13-3) · 原 PDF 第 18 页
- [14. CI/CD 独立校验架构](#section-14) · 原 PDF 第 19 页
  - [14.1 路径感知规则](#section-14-1) · 原 PDF 第 19 页
  - [14.2 流水线层次](#section-14-2) · 原 PDF 第 19 页
  - [14.3 兼容矩阵](#section-14-3) · 原 PDF 第 19 页
  - [14.4 CI 与 Agent 的信任边界](#section-14-4) · 原 PDF 第 19 页
- [15. Loop 1: 12 周预算、里程碑门禁驱动](#section-15) · 原 PDF 第 20 页
- [16. Loop 1 性能与可靠性验收](#section-16) · 原 PDF 第 21 页
  - [16.1 固定环境与连接定义](#section-16-1) · 原 PDF 第 21 页
  - [16.2 必测场景](#section-16-2) · 原 PDF 第 21 页
  - [16.3 观测指标](#section-16-3) · 原 PDF 第 21 页
  - [16.4 Gate 判定](#section-16-4) · 原 PDF 第 21 页
- [17. Release、迁移与回滚规则](#section-17) · 原 PDF 第 22 页
  - [17.1 Release Manifest](#section-17-1) · 原 PDF 第 22 页
  - [17.2 发布规则](#section-17-2) · 原 PDF 第 22 页
  - [17.3 数据库迁移](#section-17-3) · 原 PDF 第 22 页
  - [17.4 回滚](#section-17-4) · 原 PDF 第 22 页
  - [17.5 发布失败判定](#section-17-5) · 原 PDF 第 22 页
- [18. 可观测性、安全与运维基线](#section-18) · 原 PDF 第 23 页
  - [18.1 关联标识](#section-18-1) · 原 PDF 第 23 页
  - [18.2 健康与就绪](#section-18-2) · 原 PDF 第 23 页
  - [18.3 安全清单](#section-18-3) · 原 PDF 第 23 页
  - [18.4 告警优先级](#section-18-4) · 原 PDF 第 23 页
- [19. 第一批 Agent 可执行任务](#section-19) · 原 PDF 第 24 页
- [20. 后续任务队列与依赖](#section-20) · 原 PDF 第 25 页
  - [20.1 依赖纪律](#section-20-1) · 原 PDF 第 25 页
- [21. Agent 首日执行清单](#section-21) · 原 PDF 第 26 页
  - [21.1 第 0-2 小时](#section-21-1) · 原 PDF 第 26 页
  - [21.2 第一个实现回合](#section-21-2) · 原 PDF 第 26 页
  - [21.3 Agent 的停止条件](#section-21-3) · 原 PDF 第 26 页
- [附录 A. Gate Checklist](#appendix-a) · 原 PDF 第 27 页
- [附录 B. 冻结不变量速查](#appendix-b) · 原 PDF 第 28 页

<a id="section-0"></a>
## 0. 执行摘要

本项目构建一个前后端分离、多端、多实现、插件一等公民的分布式即时通信平台。题目中的“十万级”描述平台的扩展方向，不等于 Loop 1 已验收十万连接。Loop 1 先用单机 8C/16GB/3TB 完成 5000 个真实认证 WSS 用户的正确性与容量基线；通过后，双机十万连接正式验收延后至 Loop 2。

```mermaid
flowchart LR
  Web["Web<br/>临时内存态"]
  Desktop["Desktop<br/>SQLite"]
  Mobile["Mobile<br/>SQLite"]
  UI["Plugin UI Host<br/>声明式 UI + Render Bundle"]
  Gateway["TLS Proxy / Gateway<br/>HTTPS + WSS"]
  Core["Core 模块化单体<br/>Auth / IM / Sync"]
  Plugin["Plugin Host<br/>WASM Sandbox"]
  PG["PostgreSQL<br/>事实来源 + Outbox"]
  NATS["NATS<br/>实时事件总线"]
  Web --> Gateway
  Desktop --> Gateway
  Mobile --> Gateway
  UI --> Gateway
  Gateway --> Core
  Core --> Plugin
  Core --> PG
  Core --> NATS
  NATS --> Gateway
```

> 图 0-1 总体逻辑架构：PostgreSQL 是事实来源，NATS 是实时通知总线；Gateway 只承担接入与 fan-out。

> 实时路径为 Core 的 Outbox dispatcher → NATS → Gateway；PostgreSQL 写入由 Core 事务负责。历史 PDF 的 NATS → PostgreSQL 箭头只保留在历史来源中，不代表现行运行依赖。

#### 四条总纲

1. contracts/ 是机器可验证公共契约的唯一来源；总体权威顺序见 §2.2，Go 与 Java/Spring 是独立实现；
2. 消息可靠性来自 PostgreSQL + Outbox + Sync，不来自 NATS；
3. Agent 可改代码但无权自行宣布正确，CI 是独立事实裁判；
4. 未经架构决策流程，任何 Agent 不得修改 frozen architecture。

| 维度 | Loop 1 必须完成 | 明确不进入 Loop 1 |
| --- | --- | --- |
| 业务 | 账号、搜索、最小好友、唯一私聊、最小群聊、纯文本、插件消息 | 音视频、文件、朋友圈、超级群、陌生人拉群 |
| 客户端 | Web 临时态；Desktop/Mobile SQLite、离线历史、optimistic write | Web 本地历史数据库；离线创建需要服务端确认的业务操作 |
| 后端 | Go 与 Java/Spring 两套独立 profile，行为等价 | Go/Java 混合集群生产流量 |
| 容量 | 单机 5000 authenticated WSS users | 双机 100000 正式验收、N+1 满负载 |
| 基础设施 | PostgreSQL、Core NATS、TLS Proxy、Docker Compose | 为“看起来分布式”而预先加入 Redis/Kafka/分库分表 |

<a id="section-1"></a>
## 1. 项目目标、成功定义与边界

<a id="section-1-1"></a>
### 1.1 目标

- 以 HTTPS/WSS/TLS 提供真实认证、多端同步的即时通信纵向闭环。

- 用同一套公共契约证明 Go 与 Java/Spring 两套独立后端可替换，客户端无需改动。

- 把插件平台作为一等公民：WASM 后端 sandbox + 全客户端 UI Extension + 经审查的 Custom Render Bundle。

- 建立 AI 全流程自动化开发的控制面，使新 Agent 只通过 spec + contracts + progress + tasks 即可恢复工作。

- 以门禁和自动化证据驱动进度；12 周是预算，不是等待日历。

<a id="section-1-2"></a>
### 1.2 Loop 1 成功定义

| 验收域 | 不可省略的证据 |
| --- | --- |
| 业务 E2E | 注册/登录 -> 搜索 -> 添加好友 -> 自动出现唯一私聊 -> 文本消息 -> 从好友列表创建群聊 -> 群消息 -> 安装/使用插件 |
| 消息正确性 | ACK 仅在 durable commit 后；同一 request_id 重试不产生重复逻辑消息；离线恢复无永久 gap |
| 客户端 | Desktop/Mobile SQLite 事务 UPSERT；SENDING/SENT/FAILED；Web 不保存历史 |
| 实现等价 | Go profile 与 Java profile 分别通过同一 Golden Contract Tests；客户端不改代码 |
| 工程体系 | path-aware CI、兼容矩阵、迁移测试、插件 fixture、Release Manifest、rollback rehearsal |
| 容量 | 单机 8C/16GB/3TB，5000 个已完成 TLS/WSS/auth.bind/session validation 的在线用户 |

<a id="section-1-3"></a>
### 1.3 非目标与延后项

#### Loop 2 范围

双机正式部署与十万 authenticated WSS connections；N+1 failover；Gateway targeted routing；更高级的分布式Session/Presence；超级群；进一步水平扩展。Loop 1 文档与代码可以预留扩展点，但不得以此扩大当前实现范围。

Loop 1 不把 Redis、Kafka、分库分表、自动数据库切主视为必选项。只有基于压测、故障证据和新 ADR 才能引入。两节点环境不具备安全自动 quorum failover 条件；生产级自动切主须等待第三方 witness 或更多节点。

<a id="section-2"></a>
## 2. 冻结架构原则与变更治理

| ID | 冻结决策 | 强制约束 |
| --- | --- | --- |
| F-01 | 公共契约唯一权威 | HTTPS、WSS、错误码、领域语义、Sync、Plugin API 先定义，两个后端不得各自发明 |
| F-02 | 双后端独立实现 | 100% Go profile 或 100% Java/Spring profile；Loop 1 不混跑 |
| F-03 | PostgreSQL 是事实来源 | 消息、会话、Session、插件状态持久化；NATS 丢事件不能造成永久数据缺失 |
| F-04 | Transactional Outbox | message 与 outbox 同一事务；ACK 表示 durable commit |
| F-05 | Gateway 轻业务 | 接入、鉴权绑定、连接注册、限流、协议路由、local fan-out；业务规则在 Core |
| F-06 | 双层同步游标 | 用户低频状态用 user_sync_cursor；消息用 conversation seq + contiguous_seq |
| F-07 | 客户端差异 | Web memory only；Desktop/Mobile SQLite materialized view |
| F-08 | 插件最小权限 | 所有能力经 capability/permission；Render Bundle 审查 + sandbox；不可直接触达宿主敏感资源 |
| F-09 | 门禁驱动 | Gate PASS 立即前进；Gate FAIL 必须留在阶段修复 |
| F-10 | CI 独立裁判 | Agent 的自检不是验收；合并与发布只依据独立流水线证据 |

<a id="section-2-1"></a>
### 2.1 Frozen Architecture 变更协议

- 禁止：未经明确批准直接修改 frozen spec / contracts / DB invariants / plugin security boundary
- 允许：创建 Architecture Change Proposal (ACP) 或 ADR 草案
- 流程：提出动机 -> 影响分析 -> 兼容/迁移/回滚方案 -> 架构负责人批准 -> 修订现行正文及基线 -> 按影响更新契约（仅在授权改变契约时）与执行约束 -> 独立 Review 与适用 CI -> 实施迁移并验证。不得以尚待迁移实现违反新规则为由永久豁免；规则交付和产品最终合规分别验收。

Agent 遇到与 frozen architecture 冲突的任务时必须停止该冲突部分，在任务记录中标记 BLOCKED_BY_ARCHITECTURE，并提出最小决策问题。不得用“实现方便”作为静默改变协议、唯一约束、ACK 语义或安全边界的理由。

<a id="section-2-2"></a>
### 2.2 权威顺序

1. 本 Frozen Architecture（由 spec/architecture/README.md 与 baseline.md 解析）及 spec/architecture/decisions/ 的已批准 ADR / frozen decision。ADR 记录动机、批准来源和迁移；批准的现行规则必须落实到正文。同等权威存在无法消解的实质冲突时停止冲突部分并提出最小决策问题。

2. contracts/ (机器可验证的公共契约)

3. spec/domain/ + spec/invariants/

4. spec/acceptance/ (Gate 与验收证据)

5. spec/tasks/ (任务局部范围)

6. implementation (不得反向定义契约)

### 2.3 Agent 技术选型权限（所有任务适用）

Agent 没有未授权技术选型权。编程语言、UI/application/client/cross-platform framework、runtime、database/local database、ORM、network framework、IPC/RPC、state management framework、plugin runtime、serialization framework、message queue、cache、storage engine、native bridge、authentication framework、major infrastructure dependency，以及形成长期架构耦合的核心第三方库，都必须具有现行 Frozen Architecture、approved ADR、contracts 或明确 Human 架构决定的充分授权。

答案不明确时唯一合法顺序是：停止受影响实现 → 标记 BLOCKED_BY_ARCHITECTURE → 最小决策问题与影响范围 → Architect / Human 明确决定 → 写入 Frozen Architecture / approved ADR → 必要 machine guard → 新独立 Review + applicable 精确候选 hosted CI → 决定正式生效 → 产品实现。可继续不依赖该决定的已批准工作。禁止先实现、测试通过后再修改架构追认。

“熟悉、已安装、方便、流行、代码少、以前失败实现用过、Task Spec 未禁止、allowed_paths 允许、CI PASS”都不能授权；未禁止 ≠ 已批准。chat、handoff、task notes、current.md、implementation README、source comments 不能代替权威层。Task Spec 只能收窄范围、指定已授权细节/测试/路径，不能自行创造技术栈、框架、runtime、数据库、跨平台策略、服务边界或协议。Reviewer 必须逐项回答新的敏感选型来自哪个已接受权威条款/ADR；无法追溯则 Review FAIL。机器检查只补充语义 Review；执行规约见 spec/governance/technology-selection.md。

<a id="section-3"></a>
## 3. 系统总体架构与部署单元

```mermaid
flowchart LR
  Web["Web<br/>临时内存态"]
  Desktop["Desktop<br/>SQLite"]
  Mobile["Mobile<br/>SQLite"]
  UI["Plugin UI Host<br/>声明式 UI + Render Bundle"]
  Gateway["TLS Proxy / Gateway<br/>HTTPS + WSS"]
  Core["Core 模块化单体<br/>Auth / IM / Sync"]
  Plugin["Plugin Host<br/>WASM Sandbox"]
  PG["PostgreSQL<br/>事实来源 + Outbox"]
  NATS["NATS<br/>实时事件总线"]
  Web --> Gateway
  Desktop --> Gateway
  Mobile --> Gateway
  UI --> Gateway
  Gateway --> Core
  Core --> Plugin
  Core --> PG
  Core --> NATS
  NATS --> Gateway
```

> 图 3-1 逻辑组件图。

> 实时路径为 Core 的 Outbox dispatcher → NATS → Gateway；PostgreSQL 写入由 Core 事务负责。历史 PDF 的 NATS → PostgreSQL 箭头只保留在历史来源中，不代表现行运行依赖。

<a id="section-3-1"></a>
### 3.1 三个物理部署单元

| 部署单元 | 职责 | 明确不负责 |
| --- | --- | --- |
| gateway | TLS 之后的 WSS 生命周期、auth.bind、session/cache 校验、connection registry、协议路由、local fan-out、heartbeat/限流 | 好友/群成员规则、消息持久化、插件业务逻辑 |
| core | Auth、Session、User、Friendship、Conversation、Message、Sync、Outbox；模块化单体 | 不可信插件执行；大量 socket 连接状态 |
| plugin-host | WASM runtime、事件分派、经授权的 Query/Action Host bridge、资源限制、熔断、编译缓存 | 不可信 WASM 直接访问数据库/文件/任意网络；绕过 Core 业务授权；成为 IM 主链单点 |

S4 业务制品由所选 Go 或 Java profile 的 Plugin Host 监督同一种常驻 Rust 工作子进程。子进程随 Plugin Host 部署、创建和回收，用 Wasmtime 50.0.1 执行已登记且获准使用的确定版本。Plugin Host 负责调度、分派获准的调用上下文和核验结果，子进程只负责来宾执行及可信资源计量。Core 保有实例状态、私有数据、授权与副作用的权威。两种纯 UI 制品遵循 §8.1 的零后端规则。

<a id="section-3-2"></a>
### 3.2 运行 profile

```text
docker compose --profile go up
# gateway-go + core-go + plugin-host-go adapter + shared PostgreSQL/NATS/TLS
docker compose --profile java up
# gateway-java + core-java + plugin-host adapter + same canonical schema/contracts
```

profile 的目标是行为可替换；服务内部源码结构可以不同，但 §3 职责、§10 服务源码归属和依赖方向共同约束两个后端。Go 与 Java 可使用各自惯用的框架和组织方式，但必须共享：公共契约、数据库迁移语义、错误码、测试向量、插件 API、Release Manifest 格式。

Go/Java 可采用不同内部组织方式，但所有新增框架、ORM、runtime、核心依赖必须先遵守 §2.3；结构自由不是技术选型授权。


#### Java 最小技术决定（ADR-0014）

Human 批准 Java/Spring profile 使用 Spring Boot + Spring MVC/WebSocket、Spring JDBC + PostgreSQL JDBC 驱动、Jackson；不引入 ORM 或额外认证框架。密码学使用 JDK 自带能力，唯一补充是 Spring Security Crypto 的 BCrypt 密码哈希原语，以兼容现有 Go 账号；不启用 Spring Security Web/Config/认证过滤链，不修改现有密码存储格式，不自行实现密码算法。JNATS 在 LOOP1-JAVA-AUTH-001 中仅用于 §7.3 已有的 Session Outbox/撤销通知职责，包括登录替换与退出等必要会话行为；后续 LOOP1-JAVA-IM-001 承担其既有 IM/NATS 职责。Auth 不提前实现消息业务，不扩张既有会话语义。

此决定不改变公共契约、数据库 schema/migration、ACK、Session/epoch、服务边界或源码归属。Core 拥有 Auth/Session 写事务，Gateway 只读权威 Session 校验；§3/§10/§11 继续约束所有技术绑定。必要标准传递依赖只服务上述已批准栈，不授权独立使用其他框架。工具链/兼容版本在实现时验证并锁定，不能用升级扩张技术授权。以下标识仅供机器检查，不能代替逐项语义 Review。

<!-- java-technology-policy -->
```json
{
  "decision": "ADR-0014-java-technology",
  "dependencies": [
    "org.springframework.boot:spring-boot-starter-web",
    "org.springframework.boot:spring-boot-starter-websocket",
    "org.springframework.boot:spring-boot-starter-jdbc",
    "org.springframework:spring-web",
    "org.springframework:spring-webmvc",
    "org.springframework:spring-websocket",
    "org.springframework:spring-jdbc",
    "org.postgresql:postgresql",
    "com.fasterxml.jackson.core:jackson-core",
    "com.fasterxml.jackson.core:jackson-annotations",
    "com.fasterxml.jackson.core:jackson-databind",
    "org.springframework.security:spring-security-crypto",
    "io.nats:jnats"
  ],
  "bcrypt_only": true,
  "jnats_phases": ["LOOP1-JAVA-AUTH-001", "LOOP1-JAVA-IM-001"],
  "orm": false,
  "security_framework": false
}
```

本 Human-approved candidate 须经 fresh 常规 Review、different fresh 错误专项、适用 exact-head hosted CI、protected integration、actual-main 与安全同步后生效；冻结接受前 JAVA-AUTH 保持 backlog。本节不使 Java S0 placeholder 自动成为产品实现。

<a id="section-3-3"></a>
### 3.3 Loop 1 单机部署

| 层 | Loop 1 单机部署规则 |
| --- | --- |
| 入口 | TLS reverse proxy 暴露 HTTPS/WSS；部署 smoke、E2E、容量与发布验收流量经过真实入口。单元和隔离集成测试可直接访问被测组件，但不得替代入口验收 |
| 服务 | 仅启动一个后端 profile；gateway/core/plugin-host 为可独立启动的部署角色。可复用一个构建制品按角色启动；不强制三个 module 或三个 binary，禁止把源码职责混为一个业务包 |
| 数据 | PostgreSQL 单实例；所有 migration 有 forward/rollback 规则 |
| 事件 | Core NATS，默认非事实来源；Outbox dispatcher 可重放 |
| 存储 | 3TB 是机器容量约束，不代表测试必须填满；记录实际占用与增长 |

<a id="section-4"></a>
## 4. 领域模型与业务不变量

```mermaid
flowchart LR
  User["User<br/>user_id<br/>username / display_name"]
  Session["Session<br/>client_type / epoch<br/>ACTIVE / REVOKED"]
  Friendship["Friendship<br/>low_user / high_user<br/>UNIQUE pair"]
  Conversation["Conversation<br/>DIRECT / GROUP<br/>seq allocator"]
  Member["ConversationMember<br/>role / joined_at"]
  Message["Message<br/>request_id / seq<br/>TEXT / PLUGIN"]
  Instance["PluginInstance<br/>active / desired status"]
  Artifact["PluginArtifact<br/>version / hashes<br/>immutable"]
  Outbox["OutboxEvent<br/>aggregate / payload<br/>published_at"]
  KV["PluginKV<br/>schema_version<br/>conversation scope"]
  User -->|"有效槽位 1 : 0..3"| Session
  User --> Friendship
  Friendship -->|"pair → direct"| Conversation
  User -->|"member"| Member
  Member -->|"1 : N"| Message
  Message -->|"N : 1"| Conversation
  Message -->|"1 : 1 logical message.created"| Outbox
  Instance -->|"N : 1"| Artifact
  Instance -->|"1 : N"| KV
```

> 图 4-1 UML 领域关系概览。字段仅显示关键不变量；完整 schema 由 contracts/database 管理。

<a id="section-4-1"></a>
### 4.1 账号与 Session

每个用户拥有 WEB、DESKTOP、MOBILE 三个登录槽位。每种 client_type 同时最多一个有效 Session，但三种端可同时登录。同端新登录必须在事务中撤销旧 Session 并递增 session_epoch。PostgreSQL 是登录状态权威；Gateway 内存是在线连接与路由缓存。

- 每个 (user_id, client_type) 最多一个有效槽位；当前 contracts/database 定义为每槽一行，替换时原子轮换 session_id 与 epoch。本图不定义历史 Session 总量或另行创建历史表。
- Access Token: user_id, session_id, client_type, session_epoch, iat, exp
- Refresh Token: 只存 hash，可独立撤销
- WSS: 先建立 TLS/WebSocket，再发送 auth.bind；禁止 token 放 URL query

<a id="section-4-2"></a>
### 4.2 好友与唯一私聊

Loop 1 不做好友申请审批。添加好友表示即时建立双向关系，并在同一事务中创建或取得唯一 DIRECT Conversation。好友关系使用规范化无向 pair：low=min(A,B)、high=max(A,B)。

- friendships: UNIQUE(user_low_id, user_high_id)
- DIRECT conversation: UNIQUE(direct_user_low_id, direct_user_high_id)
- 事务: friendship + direct conversation + two members + sync events + outbox -> COMMIT

<a id="section-4-3"></a>
### 4.3 群聊最小实现

Human-approved ADR-0013（本规划候选待独立接受）明确：创建者从自己的好友列表选择至少一名不同用户，原子创建 GROUP 并自动加入。任意有效群成员均可从其本人的好友列表选择新成员加入当前群；好友资格只相对本次操作者校验，不要求新成员与创建者或其他成员为好友，也不要求 OWNER。Core 在数据库权威 Session、GROUP kind、操作者有效成员及每个目标好友资格校验后整体提交；目标集合去重、不含操作者，已有有效成员无新增变化但仍校验本人好友资格，任一目标非法整批拒绝。

创建幂等身份为 actor + create request_id；加人为 actor + conversation + add request_id，操作类型分隔。同 key 同规范目标集重放原始已提交结果，同 key 异内容明确冲突。并发同 key 归并；不同请求重叠最终每群每用户一个有效成员，只有实际变化产生逻辑事件。Conversation、新成员、必要持久幂等原结果、所有受影响用户低频 Sync 事件及相应 Outbox 在 Core 同一事务提交，COMMIT 后才成功。响应丢失、超时或 commit 未知必须诚实未确认，原 ID/目标重试，不得推定回滚或换 ID 重建。未知异常/内部错误/不变量破坏传播，事务失败整体回滚且不掩盖根因。

未来产品先在 contracts/ 独立冻结最小群 HTTP/错误/必要 additive migration 与正负 fixtures，再实现；本轮不修改公共契约或产品。现 schema GROUP/create 唯一键/成员主键/Sync/Outbox 优先复用，持久操作收据只为当前加人幂等重放需要。成员加入后沿现成员鉴权可读该群已提交消息，不新增 join-seq 历史过滤。Loop 1 不含退群、移除、群管理审批、群名编辑、邀请链接、二维码、陌生人拉群。

<a id="section-4-4"></a>
### 4.4 消息身份与序号

| 身份 | 约束 | 用途 |
| --- | --- | --- |
| 客户端逻辑身份 | UNIQUE(conversation_id, request_id) | SQLite 本地发送、ACK、重试、Sync 收敛 |
| 服务端幂等身份 | UNIQUE(sender_id, conversation_id, request_id) | 跨重试/节点避免重复逻辑消息 |
| 服务端正式身份 | UNIQUE(server_message_id) | 全局记录身份 |
| 顺序 | UNIQUE(conversation_id, seq) | 会话内单调递增、缺口检测与历史分页 |

<a id="section-5"></a>
## 5. 消息写入、Outbox 与实时 fan-out

```mermaid
sequenceDiagram
  participant Sender as 发送端
  participant Gateway
  participant Core
  participant PG as PostgreSQL
  participant Bus as Outbox/NATS
  participant Receiver as 接收端
  Sender->>Gateway: message.send(request_id)
  Gateway->>Core: 转发绑定身份与发送请求
  Core->>Core: 校验成员权限与业务规则
  Core->>PG: BEGIN / seq / message / outbox
  PG-->>Core: COMMIT 成功
  Core-->>Gateway: ACK = durable commit
  Gateway-->>Sender: 转发 ACK
  Core->>PG: Outbox dispatcher 读取已提交事件
  Core->>Bus: dispatcher 可重试发布
  Bus->>Gateway: message.created
  Gateway->>Receiver: local fan-out
```

> 图 5-1 私聊消息时序图。ACK 的唯一成功语义是 message 与 outbox 已持久化提交。

<a id="section-5-1"></a>
### 5.1 发送事务

1. BEGIN
2. 校验 sender 是 conversation member
3. 幂等查询/冲突处理 (sender_id, conversation_id, request_id)
4. 锁定/更新 conversation sequence row
5. INSERT message(seq, ...)
6. INSERT outbox_event(message.created, ...)
7. COMMIT
8. 返回 ACK(message_id, seq, server_created_at)

第一轮 sequence row 允许成为热门会话热点，因为它最直观且易验证。只有压测证明竞争不可接受时，才通过 ADR 评估 range allocation 等演进方案。

<a id="section-5-2"></a>
### 5.2 NATS 与 Gateway fan-out

- Outbox dispatcher 发布 message.created 到 NATS，并以可重试方式标记 published。

- Gateway 订阅需要的实时事件，并只向本机活跃连接 fan-out。

- 收件人的所有在线端、发送者的其他在线端接收 message.created；发送端原连接由 ACK 收敛。

- NATS 事件可重复，消费者必须幂等；NATS 事件可短暂错过，Sync 必须最终补齐。

- Loop 1 不把 NATS JetStream 作为消息事实来源，也不为每个群成员写一条持久投递记录。消息写一次，在线端由

Gateway 读扩散。

<a id="section-5-3"></a>
### 5.3 群聊 fan-out

GROUP 消息仍只写一条 message 和一条 outbox 事件。Gateway 根据会话在线成员执行 local fan-out。普通群最大成员数不在设计阶段拍脑袋固定，应由 10/50/200/500 成员等阶梯测试结果决定。

#### 消息正确性红线

lost committed messages = 0；duplicate logical messages = 0；wrong conversation delivery = 0；permanent seq gap = 0；ACK-before-commit = 0。

<a id="section-6"></a>
## 6. 客户端状态、本地存储与离线同步

<a id="section-6-1"></a>
### 6.1 三端差异

| 客户端 | 本地持久化 | 离线历史 | 启动行为 |
| --- | --- | --- | --- |
| Web | 无聊天 DB；Memory only | 不补聊天历史；登录后获取当前好友/会话状态 | HTTPS 登录 -> WSS auth.bind -> 仅展示本会话实时数据 |
| Desktop | 按账号独立 SQLite + OS secure token storage | 支持 | 先读 SQLite 立即渲染，再后台同步 |
| Mobile | 按账号独立 SQLite + OS secure token storage | 支持 | 先读 SQLite 立即渲染，再后台同步 |


#### 已批准客户端技术栈与边界（Human-approved v1.1 clarification）

- Web = React + TypeScript；仅临时在线 Memory only；无 SQLite、无聊天历史持久化、无离线历史加载；通过 HTTPS + WSS 通信，页面生命周期结束后不保证消息状态保留。
- Desktop = Tauri + React + TypeScript；UI 独立实现；共享协议、模型、适用 hooks、Design Token 和 UI 语义，不共享完整 React 视觉组件（ADR-0006）；按账号 SQLite、离线历史、optimistic send、SENDING/SENT/FAILED、ACK 回写、retry 复用 request_id、Sync 收敛。
- Desktop 必要 Rust/native 代码仅限 `clients/desktop/src-tauri/**`，仅作为 SQLite native access、OS secure storage、必要文件系统等系统能力的 native adapter；客户端业务层、Repository API、protocol/model/plugin SDK 仍为 TypeScript，不得迁入 Rust。Desktop SQLite native boundary 使用 Tauri + SQLx(SQLite)；TypeScript 持有共享 Repository、模型和事务意图，Rust 仅提供数据库连接、查询和原子 transaction adapter。不得通过多个独立 tauri-plugin-sql execute() 调用模拟跨调用事务。SQLx 以外的 SQLite crate/plugin/library 未批准。
- Mobile = Android + Kotlin + Jetpack Compose；Human 明确移除 Mobile TypeScript 技术栈，具体 framework 不再 TBD。Android Studio emulator 为真实 Android 验证环境；按账号 SQLite、离线历史、optimistic send、ACK/retry/Sync 与其他客户端相同。
- Mobile 在 `clients/mobile/**` 使用 Kotlin 等价模型、Repository 语义、协议/插件适配与 data/domain 行为，服从同一 canonical contracts/fixtures；不要求直接复用 TypeScript SDK。优先 Android SDK 自带 SQLite 事务能力，不授权 Room、第三方 SQLite/ORM/network library 或其他架构敏感依赖。不得为共享代码自行加入 JS runtime、TS/JS bridge、codegen 或把 shared 层改写成跨端 native。完整 Mobile acceptance 未满足时 S2 Gate OPEN；Desktop host/mock 不能冒充 Android emulator acceptance。
- `clients/shared/{protocol-sdk,plugin-sdk,ui}/` 及 Web/Desktop shared models、Repository、data/domain logic 保持 TypeScript 生态。Mobile 以同一公共契约与 fixtures 验证等价行为；不创建新公共契约。保留现有目录权威，无无意义搬迁。S2 不实现 S4 WASM host、marketplace 或完整 lifecycle。
- Dart/Flutter 不属于当前批准 active client 技术栈；历史 PR7/Review/FAIL/Recorder/evidence 保留，但 PR7 不提供授权或新 TypeScript acceptance。

机器检查读取下列已批准技术标识；标准包名仅对应上述显式栈及必要 type/build bindings，不授权额外框架、runtime、数据库驱动或原生依赖。每个架构敏感新依赖仍须独立 Review 追溯授权。Android SDK、Gradle、Kotlin/Compose compiler/plugin、标准 Compose UI 与 Android activity binding 是所选栈的必要工程标识，仅限 Mobile；不授权其他 Kotlin frameworks、ORM、网络或 plugin runtimes。

#### 最小原生 GUI 能力与外观存储（Human-approved ADR-0009；接受待完成）

Desktop 首次真实验收目标为 Windows。必要 Rust 仍限定在 clients/desktop/src-tauri/**：reqwest 提供原生 HTTPS，使用系统证书与主机名验证、只允许 HTTPS、禁止重定向、保持应用序列化的请求 bytes/headers 与返回 status/headers/body bytes，不解释业务协议；keyring 通过 Windows Credential Manager 持久化 app/account/session 隔离的 refresh credential；官方 tauri-plugin-notification 与 tauri-plugin-global-shortcut 提供 OS 通知/输入，tray 使用已有 Tauri tray feature。TypeScript UI/auth application 通过既有 SyncHttp injected-fetch 与规范 auth 调用组合传输；原生层不拥有认证编排、Repository、protocol schema、授权或 ACK/retry/Sync 决策。禁止证书绕过、credential query/logging、明文凭据降级及 backend/CORS/public API 改动。具体版本/features 在产品实现时写入 Cargo.lock 并独立 Review；只批准列出的 crate families，不批准额外前端 plugin package。

Android 使用 SDK HttpsURLConnection 提供等价的系统证书/主机名验证、HTTPS-only、禁重定向及 exact serialized bytes 传输；使用 Android Keystore AES/GCM 非导出密钥保护 refresh credential，SDK SharedPreferences 仅存 ciphertext 与必要 IV/metadata。Kotlin 保有 auth lifecycle/cleanup intent/account isolation 与同一 contracts/fixtures 下的 Repository/protocol/model 行为。Desktop/Android 凭据存储失败不得明文降级；access credential 保持临时，替换/logout/expiry 清理语义仍由应用层决定。

外观持久化仅允许 Desktop app-owned app_data JSON 与 Android SDK SharedPreferences 中的 Cold AI/Warm Creative theme、font-size/density 标量，不存 credential/message/sync cursor/account Repository data。SQLx/SDK SQLite 原子事务、WSS、公共契约、安全边界及依赖方向不变；不授权其他 OS parity、network/ORM/JS bridge 或未来 plugin runtime。ADR-0009 须经新独立 Review、适用 exact-head hosted CI、protected integration/actual-main 验证及主仓库同步才生效；候选不是产品实施权威。

<!-- client-technology-policy -->
```json
{
  "decision": "ADR-0005-client-technology-clarification",
  "languages": [
    "TypeScript",
    "JavaScript",
    "Rust",
    "Kotlin"
  ],
  "frameworks": [
    "React",
    "Tauri",
    "Jetpack Compose"
  ],
  "runtimes": [
    "Tauri",
    "Android"
  ],
  "packages": [
    "typescript",
    "react",
    "react-dom",
    "@types/react",
    "@types/react-dom",
    "@tauri-apps/api",
    "@tauri-apps/cli"
  ],
  "windows_webview2": {
    "manifest": "clients/desktop/src-tauri/Cargo.toml",
    "target": "cfg(windows)",
    "webview2-com": "=0.39.1",
    "windows": "=0.62.2",
    "features": [
      "Win32_Foundation",
      "Win32_System_Com",
      "Win32_UI_Shell",
      "Win32_UI_WindowsAndMessaging"
    ]
  },
  "native_packages": [
    "tauri",
    "tauri-build",
    "sqlx",
    "reqwest",
    "keyring",
    "tauri-plugin-notification",
    "tauri-plugin-global-shortcut"
  ],
  "mobile_framework": "Jetpack Compose",
  "native_boundary": "clients/desktop/src-tauri/",
  "mobile_languages": [
    "Kotlin"
  ],
  "mobile_runtimes": [
    "Android"
  ],
  "mobile_frameworks": [
    "Jetpack Compose"
  ],
  "mobile_plugins": [
    "com.android.application",
    "com.android.library",
    "org.jetbrains.kotlin.android",
    "org.jetbrains.kotlin.plugin.compose"
  ],
  "mobile_dependencies": [
    "com.android.tools.build:gradle",
    "org.jetbrains.kotlin:kotlin-gradle-plugin",
    "org.jetbrains.kotlin:compose-compiler-gradle-plugin",
    "org.jetbrains.kotlin:kotlin-stdlib",
    "org.jetbrains.kotlin:kotlin-stdlib-jdk8",
    "org.jetbrains.kotlin:kotlin-test",
    "androidx.activity:activity-compose",
    "androidx.compose:compose-bom",
    "androidx.compose.runtime:runtime",
    "androidx.compose.ui:ui",
    "androidx.compose.ui:ui-tooling",
    "androidx.compose.ui:ui-tooling-preview",
    "androidx.compose.foundation:foundation",
    "androidx.compose.animation:animation",
    "androidx.compose.material3:material3",
    "androidx.lifecycle:lifecycle-viewmodel-compose",
    "androidx.lifecycle:lifecycle-runtime-compose",
    "androidx.navigation:navigation-compose",
    "org.jetbrains.kotlinx:kotlinx-coroutines-core",
    "org.jetbrains.kotlinx:kotlinx-coroutines-android"
  ],
  "mobile_tooling": [
    "Android SDK",
    "Android Studio",
    "Gradle",
    "android-actions/setup-android",
    "gradle/actions/setup-gradle",
    "reactivecircus/android-emulator-runner"
  ],
  "mobile_import_prefixes": [
    "android.",
    "kotlin.",
    "java.",
    "javax.",
    "org.json.",
    "org.xml.",
    "org.w3c.",
    "androidx.compose.",
    "androidx.activity.",
    "androidx.lifecycle.",
    "androidx.navigation.",
    "kotlinx.coroutines."
  ],
  "web_appearance": {
    "decision": "ADR-0011-web-appearance-storage",
    "adapter": "clients/web/src/ui/appearance.ts",
    "storage": "localStorage",
    "key": "plugworldim.appearance.v1",
    "fields": [
      "theme",
      "fontSize",
      "density"
    ],
    "themes": [
      "cold",
      "warm"
    ],
    "font_sizes": [
      14,
      16,
      18,
      20
    ],
    "densities": [
      "compact",
      "comfortable",
      "spacious"
    ],
    "max_serialized_length": 128,
    "defaults": {
      "theme": "cold",
      "fontSize": 16,
      "density": "comfortable"
    }
  }
}
```

JavaScript 仅为 TypeScript 生态的必要配置/构建互操作；Web/Desktop/shared 客户端业务/API/protocol/model/plugin SDK 必须 TypeScript；Mobile 的等价实现为 Kotlin。Rust 仅上述 native adapter。此标识表不授权 Node/Bun/Deno 等产品 runtime，SQLite native driver 仅批准 Desktop SQLx(SQLite)。Mobile 已批准 Android Kotlin + Jetpack Compose，Android Studio emulator 验证；Android 工程标识不是其他框架或第三方核心依赖的选型授权。

**Windows 直接依赖（ADR-0020）。** 仅在 §6.1 机读策略指定清单的 `[target.'cfg(windows)'.dependencies]` 中，允许从 crates.io 按所列包名、精确版本直接引用 webview2-com 和 windows。只为独立 WebView2 的创建、隔离、资源拦截及释放启用所需的列明特性。不得借改名、替代来源、其他平台、工作区、开发或构建依赖扩大许可。原生层不承接账号、会话、授权与插件的业务逻辑。

**S4 会话呈现的设备能力（ADR-0019）。** 宿主业务和权限意图继续由既有 TypeScript 或 Android Kotlin 层持有。Windows 原生适配限于独立 WebView2 控件的创建、隔离及释放。Android 使用平台受限 WebView。Web 使用独立来源的 sandbox iframe，当前账号与会话的插件选择仅驻内存。具体信任边界见 §8.2。

<a id="section-6-2"></a>
### 6.2 Optimistic write 与状态机

以下 SQLite 持久状态机适用于 Desktop/Mobile；Web 使用内存态收敛，不引入聊天历史数据库。

1. 用户点击发送
2. -> 生成不可变 request_id
3. -> SQLite 事务 UPSERT，state=SENDING
4. -> UI 立即渲染
5. -> WSS message.send
6. -> ACK: SENT + server_message_id + seq + server_time
7. -> timeout/offline: FAILED
8. -> Retry: 复用相同 request_id，FAILED -> SENDING

FAILED 仅表示当前尝试没有收到成功确认，不证明服务端未提交。SENT 是终态，不能倒退到 FAILED。Sync 若看到本地FAILED 但服务端已有相同 (conversation_id, request_id)，必须 UPSERT 为 SENT，而不是新增一行。

<a id="section-6-3"></a>
### 6.3 SQLite 事务不变量

- UNIQUE(conversation_id, request_id)
- UNIQUE(server_message_id) WHERE server_message_id IS NOT NULL
- UNIQUE(conversation_id, server_seq) WHERE server_seq IS NOT NULL
- 所有本地发送 / ACK / WSS realtime / Sync 均走事务 UPSERT
- 业务数据变更与 cursor / contiguous_seq 推进必须在同一事务

```mermaid
flowchart LR
  Start["启动<br/>读取 SQLite 并渲染"] --> Connect["连接<br/>HTTPS + WSS"]
  Connect --> UserSync["用户状态同步<br/>user_sync_cursor"]
  UserSync --> GapSync["消息缺口同步<br/>conversation seq"]
  UserSync --> Tx["同一 SQLite 事务<br/>UPSERT 数据 + 推进 cursor / contiguous_seq"]
  GapSync --> Tx
```

> WSS 实时流与 Sync 补偿流允许交叉，靠唯一约束和事务收敛，不暂停实时推送。
>
> 图 6-1 双层同步与本地收敛。

<a id="section-6-4"></a>
### 6.4 双层 Cursor

user_sync_cursor 只承载 friend、conversation、membership、plugin 等低频用户状态。消息不进入用户级事件流，以避免群消息按成员写放大。每个会话维护 contiguous_seq，只有本地从旧值开始连续无缺口时才能前移。

### 6.5 客户端 UI 架构与 GUI 验收（Human-approved ADR-0006 候选）

以下 Human 决定待新独立 Review、精确候选 hosted CI、集成与实际 main 核验后生效；此前不得据候选启动产品实现。补充设计说明位于 `spec/architecture/decisions/client-ui/architecture.md` 和 `design-direction.md`；GUI 验收规约为 `spec/acceptance/client-gui.md`；这些从属于本正文和 ADR-0006，不是第二 canonical 或公共 wire/schema 权威。

- 产品构界 IM+ / PlugWorldIM；Adaptive Glass Workspace；视觉重点 50% Future AI Communication / 30% Productivity Tool / 20% Developer Extensibility。简洁、玻璃层次、AI-native、模块化、可配置；该比例不是功能能力承诺。Minimal Glassmorphism 使用 translucent surface、subtle border、blur、layered depth 表达层次；禁止信息堆砌、复杂 Dashboard、过度 Cyber/HUD、重度发光/霓虹/粒子/复杂 3D 和为炫技添加视觉元素。
- 两主题 Cold AI（冷蓝、紫色渐变、深色玻璃）和 Warm Creative（暖色渐变、柔和玻璃、亲和）。共享 Logo、品牌、Layout、Component semantic；主题切换只改变 Color token。用户独立本地设置 Typography/Spacing；插件不得修改主导航、品牌核心或基础 UI 语义。主题切换不得重置字体/间距；设计值/像素布局和具体偏好存储机制由后续受控 GUI Task 给出，不授权 Web 聊天持久化。可读性/焦点/状态不能仅靠颜色或透明效果表达。
- Application Shell 拥有 Chat / Friends / AI / Plugin 一级导航；未来仅客户端受控任务可增加 Settings/Profile；插件不得新增一级导航或直接控制 Shell。Chat 负责 Conversation List/View/Message；好友搜索、关系、添加属 Friends。AI 仅入口/插图/施工中，不含 AI chat、Agent、RAG、Tool Calling、API 或假 AI 数据。Plugin 为 Installed Plugins/Status/Entry 个人能力面板；缺失能力诚实显示未开放，不制造假数据；不是商店或 Marketplace。
- Web React/TypeScript 工程分层为 Shell/routing、定制业务组件、hooks/data/state 和 Repository/protocol adapter；默认 useState/useReducer/Context/custom hooks。不选择第三方 router/data/state 库；Zustand/Redux/MobX 或敏感库需单独 ADR 批准。基础 icon/accessibility/utility 类别并非具体包的 blanket approval；不得绑定完整业务 UI framework。
- Desktop Tauri/React/TypeScript 独立 UI，定位舒适、高频、生产力，允许后续受控任务提供更丰富布局/交互/本地能力展示。共享 protocol-sdk/plugin-sdk/models、Repository 行为、适用平台中立 hooks、Design Token/UI semantic；不共享完整 Button/MessageBubble/ChatWindow。Mobile 分享规范和 canonical contracts/fixtures，通过 Kotlin 等价实现，不要求复用 TS hook/SDK/组件。现行 SQLx/TypeScript 原子适配边界不变。
- Mobile Compose UI 向 ViewModel 发出意图；ViewModel 调用 Repository 并通过 StateFlow 暴露状态；Compose 生命周期感知地观察 StateFlow。Repository 委托 SDK SQLite 与授权 WSS/protocol adapter。Jetpack Navigation Compose 管理宿主导航；仅明确 state/navigation 所需依赖按本节 machine policy；Android Studio emulator 验收，不授权额外 Room/ORM/network/runtime/bridge/codegen。
- UI 只显示观察状态并发出意图；Repository 拥有本地 materialized data/事务收敛，protocol 层遵循 contracts/；UI 不直连 SQLite、不自行推进 cursor/contiguous_seq、不伪造 ACK/SENT、不决定服务端权限。Desktop/Mobile 本地先显示再背景 Sync；SENDING/SENT/FAILED、retry 复用 request_id、SENT 不回退、失败与服务端事件收敛、数据与 cursor 原子性沿用 §6.2-6.4。Web memory only、无离线历史；账号切换不显示旧账号数据。
- S2 不下载/执行插件 UI 代码、不动态加载/注入任意远程组件、不实现 Renderer/runtime/安装系统。未来声明式 poll 描述是方向，不是新契约。Human 明确上述代码执行禁令仅限 S2；S4 保留 §8.2 审查加沙箱 Custom Render Bundle/白名单 Bridge、签名/hash/schema/API/权限/CSP/资源/入口校验及历史版本绑定；本节不删除或放宽它们。插件不能控制宿主导航。
- 后续 GUI 覆盖现有 contracts/ 的 Auth login/refresh/logout/session-expired、User info、Friend search/add、Conversation list/open、Message send/receive/state、Sync state；传输/字段来自现行 OpenAPI/WSS，不发明 HTTP route 或 AI/Plugin API。无 AI 功能、Plugin runtime、Marketplace 实现。
- GUI Task acceptance 必须含真实运行截图 -> Architect Review -> 修复/重新截图 -> Architect Approval，并保留独立实现 Review、精确候选 CI 与集成/main 核验。Web 截图覆盖 Login/Chat/Friends/AI Placeholder/Plugin Page；Desktop 覆盖主窗口/Chat/Friends/Offline History/真实 Notification-Tray/Theme；Mobile 为真实 Android emulator Login/Chat/Friends/Offline History/Sync 状态/Theme。两主题/受支持字体间距变化与相关加载/空/错误/会话失效/离线状态需实际证据；局部任务明确剩余范围，不得宣称全客户端 PASS。
- 截图绑定 Task、候选 SHA/build/runtime、屏幕状态/尺寸、theme/配置、可重复步骤、文件/hash；使用受控无秘密数据。Architect 决策绑定同一候选和截图集，失败留未完成；影响已批准视觉的改动必须重新截图批准。截图不能证明 ACK/事务/幂等，不替代行为/权限/契约/源码依赖测试；Task PASS 不等于 S2 Gate PASS。

GUI 原生/外观实现遵守 §6.1 / ADR-0009 的窄适配边界。Desktop 首次验收为 Windows；真实通知证据必须来自已安装且有自身身份的客户端包，开发 PowerShell toast 不可代替。tray/global shortcut 需真实客户端行为，Mobile 仍需 Android Studio emulator。该选型不豁免截图/Architect Review/Approval、独立实现 Review 与 exact-head CI。

#### Web 外观存储（Human-approved ADR-0011；APPROVED_PENDING_FREEZE）

Human 已批准最小前置方案并继续。Web 仅允许宿主适配器 `clients/web/src/ui/appearance.ts` 使用浏览器原生 localStorage，固定且唯一 key 为 `plugworldim.appearance.v1`；记录恰好三个标量 `theme`、`fontSize`、`density`，不含版本字段（版本由 key 标识）。Cold AI/Warm Creative 的内部值为 `cold`/`warm`，fontSize 为 14/16/18/20，density 为 compact/comfortable/spacious；默认 cold/16/comfortable。读写都验证 exact keys 与枚举，序列化最多 128 个字符；非法、超长、不可用存储回退内存默认值，不清理其他 origin key。主题切换只改变 theme，不重置字体或密度。适配器不接收/写入消息、历史、用户、会话、凭据、端点、业务状态或 Sync cursor；禁止 SQLite、IndexedDB、其他浏览器持久化及任意 key/额外属性。Web Repository/消息仍仅内存，无离线历史；不授权任何新依赖、router/state/data 框架或 runtime/bridge。

机器守卫绑定本节 policy、baseline Web ADR/批准来源、唯一适配器、固定 key、直接 getItem/setItem 及三个字段投影；行为验收还须执行真实适配器的正负例、不可用存储/重启与主题独立性检查，并由独立 Reviewer 检查实际逻辑。前置 CI 只在 Web 完全空骨架、Task backlog/明确外观前置、可信被比较 base 无产品时允许 PREREQUISITE_SKELETON_ONLY；任何产品/部分脚手架或删除既有产品都不能降级为空骨架。产品 CI 必须锁定依赖、实际 build、行为/外观与源码守卫。新独立 Review、精确 HEAD hosted CI、受保护集成/actual-main 验证和主仓库安全同步前，此候选不生效、不实施 Web 产品。

<a id="section-6-6"></a>
### 6.6 Web 完成后的 S2 客户端补充（Human-approved ADR-0012；候选待独立接受）

ADR-0012 的直接 Human 规划授权见 `spec/progress/evidence/LOOP1-CLIENT-SUPPLEMENT-PLAN-001/human-request.txt`，原批准三个补充任务串行至 I18N；ADR-0013 本轮 Human 授权再追加 GROUP。ADR-0007/0012 原任务与接受历史保持。当前链为 LOOP1-WEB-001 → LOOP1-CLIENT-STATE-001 → LOOP1-CLIENT-UI-REF-001 → LOOP1-CLIENT-I18N-001 → LOOP1-GROUP-001 → S2 Gate。每项仅在前项独立接受、protected integration/actual-main 验证和 H:/IM-platform 安全同步完成后激活；STATE 另依赖 SUPPLEMENT-PLAN 正式生效，GROUP 另依赖 GROUP-PLAN 正式生效。当前真实队列按精确 ID 解析；本轮仅群规划接受/集成/同步，不实施 GROUP，GROUP backlog/S2 OPEN。

#### STATE：消息状态、幂等重发与好友同步

以最新三端实现和已有验收为基线，逐项记录现有能力、证据和待补齐内容，将以下要求写入任务目标与强制验收。

1. 消息可靠性的两个核心场景：
   A. 首次发送未在服务端提交，发送方超时显示 FAILED，用户点击重发后完成首次持久化并收敛为 SENT。
   B. 首次发送已在服务端提交，接收方已获得消息，发送方因成功确认丢失或延迟显示 FAILED；用户重发后获得原始提交结果，原消息收敛为 SENT。

2. 同一逻辑消息的每次重发复用原始 request_id、conversation_id、发送者身份和消息内容。服务端已有提交时返回原始 messageId、seq、createdAt；最终对应一条持久化消息、一条逻辑 Outbox 和各客户端的一条消息展示。

3. 覆盖 SENDING、FAILED、重发按钮和 SENT 的真实界面状态。FAILED 表达当前尝试未获得成功确认；迟到 ACK、实时消息和适用 Sync 均通过既有收敛入口更新原消息，SENT 保持终态。核对 Gateway/Core 超时与提交结果未知路径，使其处理符合实际提交结果和现行契约。

4. 同一会话的已确认消息以服务端 seq 为最终排序依据，覆盖：
   - R1 首次未提交，R2 先成功提交，R1 后重发成功：最终顺序为 R2、R1。
   - R1 首次已提交但确认超时，R2 随后提交，R1 再获得确认：最终顺序为 R1、R2。
   验证 UI 在 ACK、实时事件、Sync 交叉到达后保持正确身份、状态和顺序。

5. Desktop/Mobile 覆盖保留本地消息时的重启重发，以及受控测试中从全新账号本地数据库和初始同步游标恢复的流程。验证已提交历史按 seq 恢复，后续新消息使用新的 request_id 和服务端分配的序号，序号连续性与渲染顺序正确。Web 按当前页面内存生命周期和已接受的在线消息同步规则验收。

6. 补齐三端好友变更同步。明确既有好友查询和 User Sync 的触发、消费及界面刷新链路；任一端添加好友后，其余在线端最终更新好友列表、对应私聊和名称展示，并验证断线恢复与账号切换后的正确结果。

7. 使用真实服务端、数据库和客户端的受控故障注入验证上述链路。场景 B 同时取得服务端持久提交、接收方获得消息、发送方 FAILED、重发后原消息 SENT 的证据；分别核对存储记录、请求身份、序号、Outbox 和实际渲染。


#### UI-REF：组件拆分与完整性

以任务一验收后的三端产品树为行为和视觉基线，规划并验收各端现有页面、组件和展示状态的职责拆分。

1. 根据实际源码拆分应用入口、Shell、导航、认证、会话列表、消息展示、输入区域、好友及设置等现有职责，明确入口挂载、组件输入输出、状态归属和导入方向。

2. 保持各端独立视觉实现及现有 Auth、Repository、Send、Sync 职责边界，共享现有协议、类型和适用展示语义。

3. 将组件展示文案、应用状态标识与业务判断建立清晰边界，为后续语言资源提取提供稳定接口。

4. 建立拆分前后的页面、入口、功能和测试覆盖对照表。完整回归现有客户端能力及任务一新增场景，验证状态保持、事件绑定、账号隔离、同步、重发、排序和外观设置的行为等价。

5. 完成各端构建、适用自动化测试、真实运行截图和 Architect 审查，以功能完整、行为等价和视觉基线保持作为验收结果。


#### I18N：三端国际化拆包

依赖任务二完成，提取三端现有用户可见文案，建立英语、简体中文和日语的独立语言资源。

1. 统一语言标识 en、zh-CN、ja-JP，以及跨端文案语义和占位参数。Web/Desktop 使用 TypeScript 侧纯数据语言资源，Android 使用现有 Kotlin/Compose 技术栈下的等价资源映射。

2. 覆盖页面文本、按钮、输入提示、校验与错误提示、连接及同步状态、无障碍标签，以及已有系统通知和托盘文案。将状态逻辑使用的稳定标识与翻译后的显示文本分离。

3. Settings 增加固定入口“Language / 语言 / 言語”，使用固定顺序的滚动选择列表：
   English → 简体中文 → 日本語。
   选项名称保持各自语言，切换后即时更新当前界面，本地保存并恢复语言选择。

4. 将语言选择的本地持久化范围、存储位置、字段和校验规则纳入三端偏好适配器的明确架构授权，保证现有外观配置继续有效，主题、字号、间距和语言独立保持。

5. 建立语言键完整性、占位参数一致性和英文回退验证；覆盖切换后的页面状态、消息状态、布局可读性及本地偏好恢复，完成三种语言的适用截图和 Architect 验收。


#### 语言偏好窄授权与阶段

语言偏好为设备/宿主应用范围，跨账号保持、无云同步，独立于credential、账号SQLite、消息和Sync cursor。默认 en；只允许大小写精确的 en、zh-CN、ja-JP，不trim、不接受系统locale猜测或任意别名。缺失/非法/超长/存储不可用回退内存en，写失败诚实显示且不覆盖其他偏好或清除其他key。固定三端位置：Web仅新增 src/ui/language.ts 以原生 localStorage固定key plugworldim.language.v1读取/写入raw UTF-8 enum（最长5bytes），不改plugworldim.appearance.v1三字段；Desktop TypeScript native.ts持有language意图，desktop_capabilities.rs仅窄language_load/save字符串枚举校验及app_data/language.txt读写raw UTF-8（最多5bytes、无BOM/换行），appearance.json三项tuple原字节继续可读；Android Preferences.kt在既有MODE_PRIVATE appearance SharedPreferences只增String key language（最多5UTF-8bytes），保留theme/fontSize/density键和值。theme仅cold/warm；Web fontSize14/16/18/20、density compact/comfortable/spacious；Desktop/Android既有fontSize14..22、density0.8/1.0/1.2及默认cold/16/1继续有效。四标量语义各自独立，但Web/Desktop外观record仍三项，不合并为四字段记录。当前三字段appearance守卫不得提前放宽；只有I18N依赖独立接受+集成同步且任务active/review/done、client_supplement_phase: i18n_product才可实现语言adapter及对应窄源码guard。STATE/UI-REF和本规划不获得语言持久化产品许可。

Web/Desktop英语、简中、日语资源为TypeScript纯数据；Mobile为Kotlin/Compose等价纯数据映射，不安装i18n/runtime/桥接库。通知/tray固定显示文案同样提取，Desktop应用层根据language选择已批准纯数据并将显示文本传给现有native presentation；native不拥有协议、业务判断或翻译状态。翻译键/占位参数跨端同义，未知键或缺失locale项回退英文（英文键缺失为验收FAIL）；稳定状态标识不参与翻译、不由显示字符串判断业务。

<!-- client-supplement-policy -->
```json
{
  "decision": "ADR-0012-client-supplement-planning",
  "planning_task": "LOOP1-CLIENT-SUPPLEMENT-PLAN-001",
  "stage": "S2",
  "chain": [
    "LOOP1-WEB-001",
    "LOOP1-CLIENT-STATE-001",
    "LOOP1-CLIENT-UI-REF-001",
    "LOOP1-CLIENT-I18N-001",
    "LOOP1-GROUP-001"
  ],
  "gate_prerequisites": [
    "LOOP1-CLIENT-SQLITE-001",
    "LOOP1-CLIENT-UI-ARCH-001",
    "LOOP1-CLIENT-SEND-001",
    "LOOP1-SYNC-001",
    "LOOP1-CLIENT-GUI-001",
    "LOOP1-WEB-001",
    "LOOP1-CLIENT-STATE-001",
    "LOOP1-CLIENT-UI-REF-001",
    "LOOP1-CLIENT-I18N-001",
    "LOOP1-GROUP-001"
  ],
  "language": {
    "activation_task": "LOOP1-CLIENT-I18N-001",
    "activation_phase": "i18n_product",
    "locales": [
      "en",
      "zh-CN",
      "ja-JP"
    ],
    "default": "en",
    "names": [
      "English",
      "简体中文",
      "日本語"
    ],
    "entry": "Language / 语言 / 言語",
    "web": {
      "adapter": "clients/web/src/ui/language.ts",
      "key": "plugworldim.language.v1",
      "storage": "localStorage",
      "field": "language",
      "format": "raw UTF-8 enum",
      "max_bytes": 5
    },
    "desktop": {
      "adapter": "clients/desktop/src/application/ui/native.ts",
      "native_adapter": "clients/desktop/src-tauri/src/desktop_capabilities.rs",
      "storage": "app_data/language.txt",
      "field": "language",
      "format": "raw UTF-8 enum",
      "max_bytes": 5
    },
    "mobile": {
      "adapter": "clients/mobile/app/src/main/kotlin/im/platform/client/ui/Preferences.kt",
      "storage": "SharedPreferences appearance MODE_PRIVATE",
      "key": "language",
      "field": "language",
      "format": "String enum",
      "max_bytes": 5
    }
  },
  "group": {
    "decision": "ADR-0013-group-planning",
    "planning_task": "LOOP1-GROUP-PLAN-001",
    "task": "LOOP1-GROUP-001",
    "predecessor": "LOOP1-CLIENT-I18N-001",
    "activation_phase": "group_product"
  }
}
```

本机器policy只绑定规划/串行依赖/未来语言窄授权，不建立新公共契约。实际产品需每项独立真实运行与存储/协议证据、截图/Architect批准、fresh independent Review、精确候选hosted CI和安全同步。新增任务的完成metadata与真实证据必须同时可核对；写PASS文本不能代替独立接受。S2 Gate原所有条件与STATE/UI-REF/I18N及GROUP完成项共同生效，尚未完成任一项不能Stage PASS。


<a id="section-6-7"></a>
### 6.7 建群、成员添加与三端群聊接入（Human-approved ADR-0013 候选）

LOOP1-GROUP-001 依赖 LOOP1-CLIENT-I18N-001 与 LOOP1-GROUP-PLAN-001 正式独立接受、受保护集成/actual-main 验证和主目录安全同步。当前链为 WEB→STATE→UI-REF→I18N→GROUP→S2 Gate；本规划仅入队 backlog、S2 OPEN。§6.6 与旧 ADR 的三产品 backlog/候选时点保留为当时范围，现队列依精确 Task ID；语言 activation_task 始终 LOOP1-CLIENT-I18N-001、i18n_product，不随链末端 GROUP 改变。

三端从好友入口选本人好友建群，从群入口由任意有效成员选本人好友加人；可观察加载/空/拒绝/真实失败/提交未确认及原 ID 重试。会话列表与群消息补齐成员及 senderId→真实成员展示身份；非好友成员也通过授权会话快照可辨认，不能以名字/翻译/好友 DIRECT 推断身份。Web/Desktop React/TypeScript、Desktop 现 Tauri/SQLx 原子边界、Android Kotlin/Compose/SDK SQLite 及现 Send/Sync 分层不变，新文案与accessibility使用已接受 en/zh-CN/ja-JP 资源，不新增依赖或语言偏好机制。

每次实际成员变化面向全部有效成员含新成员生成现 conversation.changed/membership.changed 低频 invalidation 与 Outbox，同业务事务。User Sync 消费 subjectId/revision 后经授权会话快照取 GROUP/成员/最小展示身份；在线现触发/周期同步和重连持久 cursor 补偿，不能只靠消息发现新群。消息复用现发送/成员鉴权/seq/幂等/durable ACK/单Message单Outbox/local fan-out/会话Sync；Web仅当前页面memory/在线窗口，无新增离线历史，Desktop/Mobile现账号SQLite/游标原子UPSERT。Gateway只代理及连接分发，好友/成员决策与写事务在Core，共享支持无业务下沉。

spec/acceptance/group.md G01..G09 必须包括 A-B好友、A建群+B、B-C好友/A-C非好友而B加C、三人获得同群互发辨认身份；非成员/非好友、重复/并发、rollback、响应丢失原ID重试、多端与离线补偿。真实 Go/PG/NATS/TLS、三端真实入口/原始截图及Architect批准，最终候选 fresh常规Review→different fresh错误专项→exact-head hostedCI→protected integration/actual-main→安全主目录同步均必需。群Task未done/独立接受/同步则S2阻止，不以截图、local或Recorder替代。契约先在contracts独立冻结接受再产品实施；本轮无contracts/backend/clients改动。

<a id="section-7"></a>
## 7. HTTPS/WSS/TLS 与认证协议

<a id="section-7-1"></a>
### 7.1 登录与 Token

- 登录端点、字段名、版本与传输形状由 contracts/http/ 定义（当前为 POST /v1/auth/login）。本章 snake_case 领域名称不是另一套 wire schema。

- Access Token 短期、Refresh Token 长期；具体时长是配置，不写死进协议。

- Web 优先使用 HttpOnly Secure Cookie 持有 Refresh Token；原生端使用 OS secure storage。

- 显式 logout 撤销 Session、Refresh Token 与 WSS；退出登录不等于立即删除本地 SQLite。

<a id="section-7-2"></a>
### 7.2 WSS 状态机

1. TCP/TLS -> WebSocket Upgrade -> UNAUTHENTICATED
2. UNAUTHENTICATED 只允许 auth.bind 与 ping/pong
3. auth.bind 校验签名、exp、session_id、client_type、session_epoch
4. 成功 -> AUTHENTICATED，socket 永久绑定 user/session/client_type
5. 同端新登录 -> session.revoked -> 推送旧连接 -> close

<a id="section-7-3"></a>
### 7.3 Session 缓存一致性

Core 在 Session 创建/撤销事务中写 outbox；Gateway 经 NATS 更新内存映射 (user_id, client_type) ->session_id/epoch/connection_id。每条消息不查询 PostgreSQL。实时撤销事件是体验优化；每次新绑定/重连必须验证数据库权威 Session ID 与 epoch，拒绝旧凭据；不得把实时撤销事件作为唯一有效性来源。Gateway 只拥有验证/连接能力；注册、登录、刷新、退出、Session 写事务及其 Outbox 属于 Core，不能通过共享完整 Auth 服务绕过边界。

<a id="section-7-4"></a>
### 7.4 传输与日志安全

| 规则 | 要求 |
| --- | --- |
| 传输 | 生产入口仅 HTTPS/WSS/TLS；禁用明文回退 |
| Token | 禁止放 URL query；禁止写应用日志/trace；错误响应不得回显 |
| 密码 | 只存强哈希；凭证与普通用户资料分离 |
| 插件 | 永不向 Custom Renderer 暴露认证 token 或 SQLite 直连 |
| 日志 | request_id/message_id 可观测；消息正文默认不进入结构化日志 |

<a id="section-8"></a>
## 8. 插件平台架构

<a id="section-8-1"></a>
### 8.1 包结构与公共 API

```text
plugin.pkg
├── manifest.json
├── backend/plugin.wasm
└── ui/
├── render.bundle.js
├── render.css
└── assets/
```

Plugin API v1 = Events + Queries + Actions + UI Host API

| 面 | 能力 | 约束 |
| --- | --- | --- |
| Events | message.created、member.joined、plugin lifecycle 等 | 仅订阅 manifest 声明且已授权的事件 |
| Queries | 读取被授权的会话、成员、消息、插件私有状态 | 只读、分页、限额；不可直接访问 Core 内部服务/DB |
| Actions | 发送消息、更新插件状态、触发允许的 UI 行为 | 每个 Action 重新鉴权、幂等与审计 |
| UI Host | Page/Modal/Panel/Menu/Form/Toolbar/Message Renderer 等 | 完整 UI 扩展能力不等于宿主 OS 权限 |

#### S4 分类制品与获取（ADR-0015 冻结候选）

上图是 Plugin API v1 的业务包。v1 继续严格按已发布的 Schema 解释。新增分类通过独立版本的契约承载；报文类别和执行类型分别校验。每个版本固定身份、执行类型、全量组件清单、包及各组件哈希。签名覆盖 Manifest 和清单，各入口必须解析到包内已列明资源。拒绝越界入口、未声明可执行文件、同一身份替换内容。平台根据实际字节及策略出具绑定制品哈希、校验器版本和结果的回执。

| 执行类型 | 登记与加载 | 能力边界 |
| --- | --- | --- |
| 声明式 UI | 必须有带哈希的呈现描述与资源。宿主仅解释允许的组件、属性、布局、样式值与动作绑定。 | 禁止脚本、任意 HTML/CSS 或动态表达式。 |
| 自定义 UI | 必须有带哈希的 renderer，执行 §8.2 全部八项预检；逐端确认隔离容器和白名单 Bridge。 | 仅当前授权的数据投影与用户触发的既有动作。 |
| 业务逻辑 | 必须有同一版本的 WASM 和 renderer 及两者哈希；分配独立 Plugin Host 的受限执行实例。 | 遵守 §8.1–8.3 的订阅权限、查询限额、逐次鉴权、幂等与审计。 |

两类纯 UI 均禁止后端入口、文件、哈希、占位 WASM、后端私有状态写入和服务端调度。正常登记、安装、打开后，该插件的服务端 WASM 加载和执行、后端事件订阅及后台任务计数均为零。Core 可处理登记、授权、共享配置与通知。各类都须声明适用端、最低宿主能力、所需插槽与权限，由实际宿主验证。

Core 管理版本元数据、空间资格和 grants。S4 将不可变内容保存在 A01 单机受控文件卷。先持久保存并核对内容，再提交元数据引用；登记失败留下的孤立内容不可被获取为已登记制品。重试核对原请求、身份和字节。恢复时逐项验证引用与卷内容，缺失或哈希不符应显式拒绝相关制品并报告，其他制品和基础 IM 继续服务。备份应能恢复元数据及其引用内容，包括历史 renderer。本轮不实施自动回收。

相同输入的开发预览可用固定合成上下文和事件重放。本人工作区使用、多人测试准入及逐人同意、独立公开审核、具体空间安装分别判定；本地通过与目录可见均不能授予安装权。获取确定版本时重新检查当前资格、空间与 grants；留存输入/版本/哈希、结果与失败点以便复验。登记与获取的版本、签名及资格边界见本节 ADR-0016。

#### S4 Registry 登记、签名和获取（ADR-0016）

分类制品使用独立的登记格式 2.0。S4 全程保留 v1 原有读写和强制配对语义。先部署 v1 与 2.0 双读，再开放 2.0 新写。撤回时只停 2.0 新写，保留已有版本和历史引用的读取与恢复。

2.0 发布者使用 Ed25519 分离签名，签署经 RFC 8785 规范化的 Manifest 与逐文件哈希清单。平台维护发布者公钥名单，核验签名、实际载荷和最终包哈希。平台预先绑定发布者账号、公钥与允许签发的 pluginId。Core 登记时核对三者，拒绝发布者为未经授权的 pluginId 签发制品。轮换公钥时保留同一插件的发布授权。撤销密钥后，禁止用该密钥新登记制品，也禁止获取或新加载该密钥签发的制品；历史消息保留文本回退。该决定不重解释 v1 签名与格式。

本人预览、受邀且逐人同意的测试、独立审核通过的公开版本分别判定用途资格。获取确定版本时，Core 重新校验当前用途资格、目标空间成员与实际授权。对无权者隐藏制品是否存在。已授权请求可以区分版本冲突与制品损坏。具体 wire 表示、签名输入的字段编码与拒绝结果映射由独立验收的登记契约规定。

#### 群会话呈现制品（ADR-0019）

Registry 2.1 为 `conversation_surface` 增加配对权限 `ui.conversation_surface`，沿用 `ui` 能力，最低宿主 API 为 1.1。该权限仅用于群会话内宿主授予的内容区域。用户、空间、实例、确定版本、用途与实际授权均由宿主和 Core 根据受信任上下文核实。授予呈现权不附带查询、写入、发送或宿主导航权限。旧版七个插槽和授权保持原义。

保留 v1 与 2.0 的登记、签名、读取和历史引用。使用新插槽须以新版本重新签名登记；平台按格式分派既有登记与获取操作。先启用兼容读取，再开放新写。撤回时先停 2.1 新写并保留旧包与已签发新版的授权读取。存储通过增量迁移扩展既有制品形状约束，有 2.1 行引用时拒绝有损回退。各格式机读细节及向量由 contracts/ 持有。

**业务消息授权（ADR-0022）。** Registry 2.2 只增加配对 BUSINESS 制品，最低宿主 API 1.2。沿用签名、逐文件清单、准入、实例和生命周期校验，使用独立的格式 3 明示授权。插件发消息、接收定向投票和确认计票分别授权。旧格式、旧授权和两类纯 UI 均不获得这些权限。发起成员、群、插件和确切版本来自 Core 已确认的事件与当前授权。

<a id="section-8-2"></a>
### 8.2 Custom Render Bundle

所有客户端都支持声明式 UI 与 Custom Render Bundle 两档。自定义包在加载前必须完成 package hash、签名、manifest schema、Plugin API 兼容、权限、大小/资源、CSP 与入口检查；运行时在 sandbox iframe 或 isolated WebView 中执行，并且只能通过白名单 Plugin Bridge 调用 Host API。

#### 不可变制品

UNIQUE(plugin_id, version)。同一版本的 package、renderer 与其声明的 backend hash 变化必须拒绝。消息数据与渲染代码分离，历史插件消息携带 plugin_id、plugin_version、renderer 与 fallback TEXT；客户端必须保留仍被历史消息引用的旧 renderer。

S4 的会话呈现仅占宿主授权的会话区域。顶层导航、品牌、身份、消息状态、发送权限与生命周期控件归宿主。每个账号、会话、区域在当前端最多加载一个插件：用户显式选择（含默认界面）优先，未选择才跟随群配置。Core 校验当前管理权、有效成员或测试资格、确定版本和实际授权，使用预期修订号在一个事务中更新共享版本、受限配置与通知事件。端在通知、打开或重连时读取当前修订，忽略旧修订。Web 仍遵守 §6.1；新增持久化偏好须有单独授权。

每台设备独立复验内容哈希、入口、实际宿主版本、插槽和能力，记录加载的版本、修订、结果与原因。失败仅在旧版本仍获准且兼容当前配置时允许恢复，否则回到默认界面。离线或单端失败不能回退群配置。Bridge 使用宿主赋予的账号/空间/实例上下文及允许的来源、调用、参数与频率；拒绝跨空间、凭据、任意网络、Tauri 命令和原生接口访问。撤权、退出或测试结束立即停止新投影、调用与交互；历史按既有读取资格和 fallback TEXT 呈现，不允许业务副作用。测试空间结束先撤权，再按空间清理绑定、配置与缓存；离线设备重连先禁用再清理，未确认副本保持待清理；公共制品及其他空间引用独立保留。

**脚本渲染器的宿主边界（ADR-0019）。** 宿主在既有八项预检通过后，按受信任的账号、空间、实例和版本建立受限通道。Web 使用独立渲染来源的 sandbox iframe，初始消息须绑定宿主创建的窗口及本次加载，不透明来源的字符串 `null` 单独不足以授权。Windows 在独立 WebView2 控件中加载来宾，隔离宿主账号数据目录，不加载 Tauri 初始化脚本、宿主对象、原生命令或通用 IPC。Android 在受限 WebView 中通过受控来源加载已核验资源，只向与目标来源匹配的文档授予受限通道。三端均须保持签名 CSP 和既有能力边界。撤权先使绑定失效，再释放来宾视图和通道并按当前资格恢复默认呈现或历史文本。

**Web 受限资源（ADR-0020）。** 应用和渲染器位于不同的 HTTPS 站点，彼此不共享账号凭据。宿主只在本次窗口、加载挑战和通道确认后，凭当前 Session 与已复验的确定快照向 Core 申请一次读取。渲染站只交付固定引导文档、固定启动脚本和本次批准的原始文件。每个文件须同时持有与该加载绑定、脚本不可见的临时浏览器证明，且由 Core 再验当前会话、成员、用途、实例权限、签名、修订及确切内容摘要。地址或来源字符串不能单独授权。禁止开放目录、跨域凭据、任意请求、持久化、放宽签名 CSP 和修改来宾代码。凭证隔离和沙箱不可用即拒载。撤权、切换和结束时立即停用宿主绑定、关闭视图与通道并撤销读取。具体限制见 `contracts/http/render.openapi.json`。

**业务包呈现（ADR-0022）。** 三端允许获准的 2.1 或 2.2 业务包在群会话区域呈现。2.2 的消息渲染另按原群、消息、插件、版本与 renderer 摘要独立授权。会话区域与消息插槽不能互授权限。沿用八项预检、受限来源、逐文件复验、原签名 CSP 和隔离容器。来宾只接收同版已核验的 UI 文件，禁止交付后端模块、凭据、网络或原生能力。宿主负责可信交互和用户确认，来宾不得代投。失权、换版不符或隔离失败立即停止交互并释放，消息保留回退文本，群界面按原规则恢复。

<a id="section-8-3"></a>
### 8.3 WASM 后端 Sandbox

- 默认不可访问数据库、服务器文件、任意 socket、其他插件内存。

- 资源边界包括 CPU/执行时长、内存、并发、存储配额与网络策略。

- 持久状态在 PostgreSQL plugin_kv；WASM 执行尽量无状态，可缓存编译 module。

- 连续 timeout/panic/limit violation 达阈值后 AUTO_DISABLED，并通知 Conversation Owner；IM 主链继续工作。

**S4 单机业务调用。** 每次调用使用独立 Store 和单个实例，允许缓存已校验的不可变编译模块。工作进程只接收本次调用获准的数据，不继承服务凭据，不导入通用 WASI、文件、数据库或网络能力。Query/Action 使用 §8.1 的受限 Host bridge，执行时沿用 Core 的权限、幂等和审计约束。

- 在首次可能执行来宾代码前设置 4,000,000 Wasmtime fuel 和一个 50 ms 单调时钟截止时间，以 1 ms epoch 检查截止时间。实例化 start 与导出函数共用两项预算。调度前的等待及受控预编译独立计时。宿主须限制编译、桥接等待、终止和回收占用的资源，分别归因其错误。升级引擎须复跑校准和边界用例。
- 仅支持最多一块非共享 memory32。初始和增长后的线性内存均限四页（262,144 B）。table、共享内存、多内存、memory64 在来宾执行前按不兼容拒绝。宿主在拒绝内存申请时记录超限，即使来宾继续返回成功也保留该次故障。进程原生内存、编译缓存、栈及传输缓冲须另行约束。
- 以 `(conversation_id, plugin_id)` 为实例键，每实例最多 1 个在途调用，每个活动 profile 的单个 Plugin Host 最多 2 个。派发前同时取得两项执行资格，取得可信结果或确认终止后释放。繁忙时对可确认的待处理来源施加背压，等待不计来宾违规。宿主须防止未知提交导致副作用重入。
- 同一实例所有版本共用 4,194,304 B 私有持久存储。按 PostgreSQL 16 的逻辑用量逐行累加 `octet_length(convert_to(key,'UTF8')) + octet_length(convert_to(value::text,'UTF8'))`，其中 value 为已解析的 jsonb。JSON null 作为存在的值计入。Core 按实例在同一事务内串行化所有影响用量的写入，取得最新已提交用量，扣除原行后再计入新行。等于额度可写，超额增长须拒绝且保留原状态。删除扣除整行，历史超额实例允许在原有授权下读取、持平或缩减。
- 由宿主确认的来宾 timeout、panic 或资源超限按调用计一次违规，成功清零。连续三次违规后停用该实例并通知 Conversation Owner。宿主失联、协议损坏、内部超时或未知错误须明确失败，不能计成已确认的来宾违规。已发 Action 的结果未知时按原身份向 Core 核对幂等结果。基础 IM 独立工作，产品接入须在目标部署预算上验证并行 IM 的 ACK、投递、落库及尾延迟。

**业务来宾 ABI v1（ADR-0018）。** 独立业务制品通过版本化的事件入口及受限 Query/Action 交换 UTF-8 JSON。单块非共享 memory32 内的一个 64 KiB 区供当前事件及桥接调用复用，服从上述四页总上限。唯一机器可验的描述、参数、结果和示例在 contracts/plugin-api/ 与 contracts/fixtures/wasm-guest-v1/。Core 由既有已提交事件取得发起成员和会话，关联当前获准的插件及确定版本；每次派发和操作重新核实当前成员与授权。Action 按发起成员当前权限执行，按原有身份幂等，分别审计成员和插件身份。已提交但响应丢失的 Action 按原键核对。不兼容制品保留登记，并在请求加载时报告真实原因。

**受限投票执行（ADR-0022）。** 2.2 沿用单实例、同一配额和受限邮箱。投票由当前有效群成员在宿主确认。Core 校验当前 Session、群、原消息、原版、用途与实际授权，在事务内受理并定向写入事件。不得向其他实例、消息流或用户同步流广播投票选择。每位成员对每条消息最多一票。受理与计票分别按原身份幂等并审计。来宾只能确认本次受理的同一选择。Core 重新校验后原子提交私有状态、回执和审计。仅成功计票进入汇总。拒绝越权和冲突，未知结果按原身份核对，审计失败中止该笔提交。不得开放通用私有数据查询或写入通道。

<a id="section-9"></a>
## 9. 插件版本、热插拔与回滚

```mermaid
flowchart LR
  subgraph Artifact["不可变制品"]
    Uploaded["UPLOADED"] --> Validating["VALIDATING"] --> Verified["VERIFIED"]
  end
  Verified -.->|"安装前提，不是同一状态机"| Installing
  subgraph Instance["Conversation 实例"]
    Installing["INSTALLING"] --> Enabled["ENABLED"]
  Enabled --> Disabled["DISABLED"] --> Uninstalled["UNINSTALLED"] --> Retained["RETAINED"] --> Purged["PURGED"]
  Disabled -->|"re-enable"| Enabled
  end
  Exception["异常旁路<br/>VALIDATION / INSTALL / RUNTIME / ROLLBACK_FAILED"]
  Upgrade["升级<br/>旧版保持 ENABLED → 快照/迁移/健康检查 → 原子切换；失败回滚"]
  %% 异常及升级仍遵循正文和 canonical lifecycle contracts。
```

> 图 9-1 插件制品与实例生命周期。Artifact 状态和 Conversation 下 Instance 状态必须分离。

<a id="section-9-1"></a>
### 9.1 安装

1. 检查安装权限 -> Artifact VERIFIED -> API compatibility -> 权限确认
2. BEGIN: plugin_instance=INSTALLING + grants + sync_event + outbox -> COMMIT
3. 异步: preload WASM + client bundle fetch + health check
4. 成功: ENABLED；失败: INSTALL_FAILED，不影响 IM 主服务

上列 WASM 准备属于业务制品。分类契约把安装记录、业务后端运行状态和每端加载结果分别记录。安装者取自认证上下文，Core 核对确定版本及包哈希、目标空间、用途资格、必要同意和实际 grants。合法纯 UI 经适用预检即可启用，不分配运行引用；业务类须后端准备健康。准备失败标记 INSTALL_FAILED；某端加载失败仅更新该端结果。

安装和群配置命令以操作者、作用空间与请求标识绑定规范化输入；重复请求复用原回执，同身份异内容拒绝。提交未知先查询权威回执，按原身份重试。修订冲突返回当前修订，改变输入或预期修订后使用新的请求标识。插件 Action 仍按既有契约逐次鉴权、幂等并审计每次尝试。

**群插件管理（ADR-0021）。** 仅有效群主能在本群提交、查询 Registry 2.0、2.1 的生命周期命令。会话身份和角色来自 Core 当前权威记录，原回执只供原操作者在仍有管理权时核对。不得向无权者透露实例、制品、授权或收据是否存在。按 §8.1 分别复核 PREVIEW、TEST、PUBLIC 资格、必要同意、签名、版本、包摘要和明确确认的权限子集。停用或卸载不要求重新获得制品。普通成员的呈现与历史读取沿用原契约。

每个命令绑定操作者、群、请求号和规范化输入。重放返回原受理结果和当前进度。异内容或修订冲突返回 409，确认不了提交结果时不得推定回滚。可识别的提交未知返回 503，先按原身份查回执，未见记录也只能原样重试。每步状态变化、收据或进度、必要的 Sync 与 Outbox 和审计同事务提交，审计失败中止该笔提交。公开操作、错误、向量及增量迁移以 contracts/ 为准。

新安装的业务实例按 Registry 2.0 使用授权格式 1、2.1 使用格式 2。2.1 业务执行必须有本次显式安装授权，单有呈现权限或旧记录不增加操作权。每个事件、Query 和 Action 均复核当前用途、发起成员、版本及逐项授权。新安装仅接收启用后产生的合格事件，停用和卸载期间不补派。升级暂停期间保持原订阅范围，待确定版本后重新鉴权再处理。历史实例和既有事件重试、执行结果、Action 身份保持原义。

业务预检沿用 Core、Plugin Host 和受限 worker，绑定本次操作、群、插件、版本与已复核的同一制品。以现有限额实例化并检查 ABI 和交换区，禁止桥接调用、伪事件和业务副作用。Core 复核同包 renderer 与签名清单。单端实际加载仍按 §8.2 单独判断。

<a id="section-9-2"></a>
### 9.2 升级与双版本共存

Plugin Instance 维护 active_version、desired_version、previous_version。升级期间旧版保持服务：安装新版 -> plugin_kv 快照 -> storage migration -> backend/renderer 健康检查 -> 原子切换。任何一步失败都恢复快照并继续旧版。Backend WASM 与 Renderer Bundle 属于同一制品版本，不允许拆开升级。

以上是 v1 已发布行为。新分类契约只允许同执行类型原地升级。新版业务实例先暂停目标实例状态写入和有副作用的 Action，新写入被拒且无副作用；排空已接受的操作后快照、迁移、配对健康检查、原子切换并重开。其余实例与基础 IM 继续服务。切换失败恢复配对旧版及一致快照，确认恢复成功后才重开。回滚失败维持暂停、记录原因并转人工恢复；结果未知先核对权威版本与恢复进度。

纯 UI 升级预检新版制品、权限及配置兼容性，保存可恢复配置和版本引用；Core 提交共享配置后各端分别加载。沿用 §8.2 的本端恢复与默认呈现，无 WASM 状态迁移。跨执行类型升级拒绝，新增服务端能力须作为另行授权的安装处理。

**业务升级与恢复（ADR-0021）。** 群主须确认确定的目标包和权限。原地换版只允许相同插件、用途和执行类型。已选呈现的替换须显式确认群预期修订并与实例原子切换，过期或未确认不得覆盖。主动退回上一版也须按新命令重新授权，不得覆盖切换后已提交的写入。

仅暂停目标业务实例的新派发、状态写与有副作用的 Action。自暂停生效起共用 5 秒单调时钟排空期限，不能持群、成员或用户同步锁等待。超时不得切版。排空后保留旧配对、配置、授权和一致数据快照。首版只允许已确认兼容的原样迁移。私有数据为空，或全部为现行存储格式且新旧业务模块字节摘要相同，才允许保留原数据切换。禁止执行来宾迁移脚本或伪造事件探活。确认新配对健康、权限及修订仍有效后才原子切换并重开。

切换结果未知先核对权威版本、收据、在途操作和恢复进度。确认未切换且旧版及快照已核实可用，才可恢复旧版。无法确认或恢复失败保持暂停，重启不解除。仅受信运维可核对原操作、已提交副作用、版本及快照，按原身份审计恢复。禁止公开强制解锁。纯 UI 不执行后端迁移或调用 Plugin Host，端加载失败仍遵守 §8.2。

<a id="section-9-3"></a>
### 9.3 Disable / Uninstall / Purge

| 操作 | 运行行为 | 数据 |
| --- | --- | --- |
| DISABLE | 停止接收新事件与产生 Action，隐藏入口，可重新 enable | 保留 |
| UNINSTALL | Conversation 不再持有活动实例 | 默认 RETAINED |
| PURGE | 显式不可逆清理操作；需要高权限和审计 | 删除前必须确认保留策略；不得删除仍被历史消息引用且必须保留的 renderer |

**群内恢复与保留（ADR-0021）。** 停用阻止新调用，保留数据。重启及重装须由群主显式确认，重新验证制品、资格、授权及适用健康条件。自动停用后只有成功重启才在同一事务复位违规计数。卸载前先显式清空指向本实例的群选择，卸载默认 RETAINED。重装须确认保留数据兼容，不得恢复旧授权或覆盖历史收据。不开放清除接口。

<a id="section-9-4"></a>
### 9.4 官方兼容 fixtures

Loop 1 必须提供 Echo Plugin 和 Poll Plugin。Echo 验证 event -> WASM -> action -> message；Poll 验证 PLUGIN message、Custom Renderer、plugin storage、客户端 UI 交互与 fallback TEXT。这两个插件进入持续兼容矩阵。数据库已可保存 PLUGIN 与 fallback TEXT，现有 WSS 下行及 Sync Message.content 仅支持 TEXT。Poll 真实投递和历史渲染须先在 contracts/ 独立接受相应下行与 Sync 的兼容表示并验证旧端回退。客户端 v1 message.send 仍只发送 TEXT，插件消息经获准的业务 Action 产生。

**历史读取（ADR-0020）。** 对已提交且有权读取的 PLUGIN 行，Sync v1 按原消息身份和序号投影原始 fallback TEXT。仅新增只读 HTTPS 操作，按会话与消息返回不可变的插件、版本、renderer 摘要及回退文本。历史旧值仅作不透明引用，不能用当前版本替代。读取不授予取包、加载或业务操作权限。Web 不补历史，原有旧 renderer 保留责任不变。此范围不开放 PLUGIN 发送、实时下行或 Poll 交互。

**消息与兼容（ADR-0022）。** 上述 ADR-0020 的历史只读边界保持。增加独立的版本化业务 Action，由已授权的业务 Wasm 响应已提交的成员文本事件发出 PLUGIN 投票消息。Core 按原实例绑定不可变插件、版本、renderer、回退文本和发起成员，按 §4.4、§5 同一事务生成消息、序号、单条 Outbox、成功回执和审计。插件消息不再触发业务订阅。WSS 与 Sync v1 均以同一身份、序号及原回退文本交付 TEXT，发送端写入仍限 TEXT，ACK 语义不变。新宿主按消息 ID 另取原引用，历史读取本身不授权加载或投票。Web 不补历史。只有再次获准的当前群成员可见受限选项及汇总，禁止披露个人票据或使用现行新版替代原版。生效以 contracts/ 独立验收为前提。

<a id="section-10"></a>
## 10. Monorepo 与规范控制面

```text
/
├── spec/
│ ├── architecture/
│ │ ├── README.md + baseline.md # resolver 与完整性元数据
│ │ ├── frozen-architecture.md # 唯一现行正文
│ │ └── decisions/ # ADR + frozen decisions
│ ├── domain/ # auth/user/friend/conversation/message/sync/plugin
│ ├── invariants/ # 跨语言不可变量
│ ├── acceptance/ # loop-1.md + stage gates
│ ├── progress/
│ │ ├── current.md
│ │ └── checkpoints/
│ ├── handoff/agent-context.md
│ └── tasks/{backlog,ready,active,review,done}/
├── contracts/
│ ├── http/
│ ├── websocket/
│ ├── errors/
│ ├── database/
│ ├── plugin-api/
│ └── fixtures/ # golden vectors / old clients / plugins
├── backend/
│ ├── go/{gateway,core,plugin-host,tests,shared}/
│ └── java/{gateway,core,plugin-host,tests,shared}/
├── clients/
│ ├── shared/{protocol-sdk,plugin-sdk,ui}/
│ ├── web/
│ ├── desktop/
│ └── mobile/
├── plugins/fixtures/{echo,poll}/
├── tests/{contract,integration,e2e,compatibility,load}/
├── deploy/{compose,proxy,observability}/
├── ci/
└── tools/
```

### 服务源码与依赖规则（Go / Java 共同适用）

- **SRC-01**：`backend/<language>/gateway/**` 只实现 §3.1 Gateway；`core/**` 拥有 Auth/Session 写事务、User/Friend/Conversation/Message/Sync/Outbox；`plugin-host/**` 拥有受控插件执行与代理。业务源码 MUST 位于对应服务范围，不能放在语言根目录或未批准的 `internal/**` 业务目录。
  Go、Java 的监督与调度代码分别归各自的 `plugin-host/`。两端共用的 Rust 源码及其构建依赖只归 Plugin Host 的来宾执行、资源计量与结果报告。产品任务激活时须列出共享 worker 及两个监督适配器的具体源码和构建路径，检查真实依赖，禁止引入其他服务内部实现或另设网络服务。
- **SRC-02**：语言根目录只白名单允许入口装配（Go `main.go`、Java `Main.java`）、模块/依赖/构建文件（Go `go.mod`/`go.sum`，Java `pom.xml` 或 Gradle 配置）、Dockerfile、README.md、config.example.json 及根入口测试（Go `main_test.go`、Java `MainTest.java`）。入口只能读取配置、选择角色、连接依赖、启动/关闭对应服务；不得实现路由业务、Auth 服务或 Session 写逻辑。根测试仅验证装配，服务测试与职责同迁或置于 `tests/**`；不能以测试文件名藏业务实现。新增根源码例外必须先明确批准、列入检查器白名单并限定用途。
- **SRC-03**：`shared/**` 可承载配置读取、日志、连接建立、通用编解码、密码学/令牌原语和由 canonical contracts 约束的传输数据类型。共享包 MUST NOT 承载完整 Auth 服务、注册/登录/刷新/退出流程、Session 写事务、业务仓储、权限/成员决策、Outbox 业务编排，亦不得反向依赖任何服务包。Gateway 的只读权威 Session 校验归 Gateway；Core 保有写事务。共享不是绕过职责的后门。
- **SRC-04**：服务可依赖共享支持与本服务内部包；任何服务 MUST NOT 直接 import/依赖另一服务内部实现。服务间通过现有授权的 HTTP/WSS/事件/受控 Host bridge 边界协作；不因源码整改新增 RPC、公共契约、module 或基础设施。根装配可依赖各服务的最小启动接口，测试可跨服务作黑盒组合验证，均不得成为运行期业务反向依赖。
- **SRC-05**：Go 与 Java 可使用不同的服务内部包/模块/线程组织；共同职责、物理角色和上述源码边界不可被“行为等价”豁免。不强制三 module、三 binary 或多层架构。Reviewer 检查实际职责和 import 图，不只看文件名或目录存在。
- **SRC-06**：S0 历史占位白名单为 Go `backend/go/main.go` 与 Java `backend/java/InfraPlaceholder.java` 的非业务启动/健康/transport echo 骨架；清单不允许其承载业务。按后端分别退出：该后端第一次业务实现开始即移除业务路径的占位豁免；另一后端仍按明确占位清单验证，不能永久跳过结构规则。新规则暴露的旧实现偏离必须在迁移任务消除，不能 grandfather。单次跨服务迁移需 Task Spec 明确列出迁移文件/职责、范围和退出条件。
- **SRC-07**：Task `allowed_paths` 仅限定可修改范围，不是架构豁免。普通业务任务按服务职责收窄；结构/依赖检查和行为测试共同验收。规范冲突必须在实现前升级，禁止事后修改架构追认错误布局。

<a id="section-10-1"></a>
### 10.1 spec/ 各目录的职责

| 路径 | 回答的问题 | 禁止内容 |
| --- | --- | --- |
| architecture/decisions | 为什么这样设计，哪些已经冻结？ | 临时实现笔记 |
| domain | 业务对象与行为是什么？ | 某语言的类结构 |
| invariants | 无论实现如何都必须成立什么？ | 性能猜测 |
| acceptance | 怎样判定阶段/Loop 通过？ | 不可验证的“基本完成” |
| progress/current.md | 现在整体在哪里？最后已验证状态是什么？ | 任务细节堆积 |
| checkpoints | 稳定里程碑的可恢复快照是什么？ | 每次小编辑日志 |
| handoff/agent-context.md | 新 Agent 先知道什么？ | 重复全部文档 |
| tasks | 下一件可执行工作是什么？允许修改哪里？ | 架构自由发挥 |

<a id="section-11"></a>
## 11. 公共契约与双后端实现

<a id="section-11-1"></a>
### 11.1 唯一权威

Canonical Contracts 位于 contracts/，同时驱动 Go、Java/Spring 和客户端 SDK。契约包含 OpenAPI/HTTP、WSS envelope 与消息类型、错误码、协议版本与 capabilities、数据库 schema/migrations、Plugin API、Golden Test Vectors。实现代码不得成为反向权威。

<a id="section-11-2"></a>
### 11.2 等价而非同构

| 必须相同 | 允许不同 |
| --- | --- |
| HTTP/WSS 可观察行为、错误码、事务语义、幂等、顺序、Sync、插件权限、数据库结果；§3/§10 服务职责、源码归属和依赖方向 | 服务内部框架、包结构、依赖注入、ORM/SQL 工具、线程/协程模型、内部接口 |
| Release Manifest、健康检查、metrics 标签、日志关联字段 | 内部模块名称与代码风格 |

内部结构可不同不等于可自行选型；§2.3 适用于所有新增 architecture-sensitive framework、ORM、runtime 与核心依赖。§11.2 的可不同栏目仅表示在各自已批准技术决定内不要求同构。

<a id="section-11-3"></a>
### 11.3 Golden Contract Tests

```text
同一 fixture 输入 -> Go profile -> 规范化结果 A
同一 fixture 输入 -> Java profile -> 规范化结果 B
断言 A == Canonical Expected && B == Canonical Expected
必须覆盖：auth/session、friend/direct uniqueness、group idempotency、message ACK/outbox、retry、sync gap、plugin permissions、errors/version negotiation
```

<a id="section-11-4"></a>
### 11.4 数据库迁移

两套后端共享数据库语义，但单次部署只运行一个 profile。migration 由独立迁移组件执行，不允许应用实例竞争执行。所有兼容窗口内的服务与客户端 fixture 必须通过 migration 测试。破坏性 schema 变更采用 expand -> migrate/backfill-> switch -> contract，多版本共存期间禁止先删旧字段。

<a id="section-11-5"></a>
### 11.5 公开 Sync HTTPS 绑定（Human-approved ADR-0008 候选）

公开拉取通过 HTTPS POST /v1/sync/user 与 /v1/sync/conversation；唯一机器权威 contracts/http/sync.openapi.json，复用现有四种 Sync v1 形状和既有 Bearer/HTTP 错误目录。WSS realtime/ACK 保持原义，不添加 Sync envelope。Gateway 仅代理，Core 负责每请求数据库权威 Session、用户隔离、会话成员授权、稳定已提交分页；无新服务/依赖/数据库对象。

用户初值 cursor 为 0，后续 opaque cursor 绑定认证用户、可跨其 Session 重放；客户端不解析/排序。仅 friend/conversation/membership/plugin metadata；消息仍使用会话 seq。内部 cursor_id 可在响应投影为 external event.cursor/nextCursor，既有 producer payload/schema 不改。任意正整数 limit 仍合法，effectiveLimit=min(limit,100)，先精确取 cap 再有界转换。空页 terminal（user 保持输入 cursor）；非空 user nextCursor=末事件 cursor 且前进；hasMore 要求非空进展且存在额外已提交合格项，不能跳过并发晚提交。会话消息从 afterSeq+1 有序连续；客户端仅跨无 gap 前缀推进 contiguous_seq，数据/cursor 同事务不变。

100 仅限制单页，不限制总同步条数或页数。客户端每页数据与游标/连续序号事务提交成功后，若 hasMore=true，用户流使用 nextCursor、会话流使用已提交无 gap 前缀的 afterSeq 继续拉取，直到 hasMore=false；不得以固定总条数或总页数提前截断。终止页表示该次读取可见的已提交最新状态，不保证终止后的新写入已经同步；后续实时流/再次同步承担新变化。

成功/可解码有效 requestId 的 canonical error 与 body UUID 关联；不可关联格式错误用 server UUID。具体认证、字段、错误码/状态、资源界限和关联行为以 contracts/ 为准，不从实现推导。无效/外账号 cursor 400 VALIDATION_FAILED，不存在/非成员会话403 AUTHORIZATION_DENIED。未列入错误目录的服务器/传输失败不得冒充成功页或推进 cursor。查询参数禁止，入口 HTTPS、日志/错误无凭据，响应 no-store。

批准来源与兼容/迁移见 ADR-0008。此绑定仅经 fresh independent Review、精确候选 hosted CI、protected integration/actual-main 与主仓库同步后生效；接受后仍须展示具体 Go 入口实现方案并取得 Human 同意才可写 Go 产品代码。SYNC 仍须真实服务与客户端独立接受；本前置不等于 Task SYNC/S2 Gate PASS。

**旧端连续读取（ADR-0020）。** 会话页按实际 kind 区分普通文本和插件回退，保留原始非内容字段、次序、分页及提交语义。不合法的存储内容使读取明确失败，不得跳号、截断、伪造文本或推进游标。附加的 `contracts/http/plugin-history.openapi.json` 只读取同一会话内有资格访问的消息。每次校验当前 Session、私聊或群聊的当前成员资格，缺失与无权统一拒绝。WSS、ACK、Sync v1 消息形状和业务插件查询范围保持原义。

<a id="section-12"></a>
## 12. AI Development Loop

```mermaid
flowchart LR
  Context["读取上下文"] --> Repo["恢复真实任务状态"] --> Plan["PLAN"] --> Implement["新 Implementation Agent"] --> Test["本地验证 + 候选提交"] --> Review["新独立 Review Agent"]
  Review -->|"FAIL"| Failure["新 Fix Agent；授权范围内修复"]
  Failure --> Test
  Review -->|"PASS"| CI["适用真实 CI；核对 head SHA 与必跑作业"]
  CI -->|"FAIL"| Failure
  CI -->|"PASS"| Complete["接受任务；更新队列/证据/current/checkpoint"]
  Complete --> Handoff["HANDOFF / 下一依赖满足任务"]
```

> 实现/修复与接受候选的 Review 必须是真实不同的新上下文；同一上下文改角色名不是独立审查。单写者；普通失败进入修复与新的独立 Review 循环。验收依据是权威规范、契约、候选 diff、结构/依赖/最小性检查及真实测试结果。
>
> 图 12-1 Agent 工作流。开发自动化和 CI/CD 是两个独立系统。

<a id="section-12-1"></a>
### 12.1 Task Spec 模板

```text
task_id: LOOP1-MSG-003
goal: implement WSS text message sending
inputs:
 - spec/architecture/README.md # resolve §3/§10/§11 + Minimality Contract
 - spec/domain/messaging.md
 - spec/invariants/messaging.md
 - contracts/websocket/
allowed_paths:
 - backend/go/core/message/**
 - backend/go/core/outbox/**
 - backend/go/tests/**
acceptance:
 - applicable source ownership and dependency checks pass
 - contract tests pass
 - retry is idempotent
 - ACK only after durable commit
forbidden:
 - change public contract
 - change DB contract without migration
 - modify Java implementation
```

<a id="section-12-2"></a>
### 12.2 状态队列

backlog -> ready -> active -> review -> done

- 进入 ready: inputs 完整、依赖完成、验收可执行
- 进入 active: 分配唯一 owner/agent、建立 task branch
- 进入 review: 实现完成 + 本地最小验证 + handoff 完整
- 进入 done: 对精确候选的适用真实 CI PASS + 新独立 review 接受 + progress 更新；Task PASS 不等于整个 Stage Gate PASS。ADR-0001 临时 bootstrap 机制仅在 LOOP1-CI-001 operational 且 done 前有效，现已失效，不得恢复为绕过方式。

<a id="section-12-3"></a>
### 12.3 Git 工作模式

采用 main + task/，不引入复杂 GitFlow。每个任务独立分支、最小提交、CI、Review 后合并。Agent 不得长期堆积跨任务改动，也不得为了让 CI 变绿而修改无关测试或公共契约。

<a id="section-13"></a>
## 13. Agent 启动与交接协议

<a id="section-13-1"></a>
### 13.1 强制读取顺序

| 顺序 | 必须读取 | 退出条件 |
| --- | --- | --- |
| 1 | spec/handoff/agent-context.md | 理解项目边界、frozen decisions 与工作方式 |
| 2 | spec/progress/current.md | 知道当前 Stage、Gate、最后已验证commit、blockers |
| 3 | 按 current.md 的精确 Current Task ID 查找 backlog/ready/active/review/done，必须唯一且 status 匹配 | review 继续独立审查/修复；active 继续实现；ready 验依赖后激活；backlog 保持阻塞；仅当前 done 且无未完当前任务才按依赖选下一任务，禁止 active 为空就跳任务 |
| 4 | resolver/hash、现行冻结正文适用 §3/§10/§11、批准 ADR、Minimality 及任务引用的 domain/invariants/acceptance/contracts | 能复述职责、源码/依赖边界、不可变量、输入输出与验收 |
| 5 | git status、当前 diff、最近提交 | 识别用户/前 Agent 未完成改动，不覆盖 |
| 6 | 最小基线验证 | 确认仓库状态可继续；失败则记录而非盲改 |
| 7 | PLAN -> IMPLEMENT -> TEST -> REVIEW | 仅在授权路径与任务范围内工作 |

<a id="section-13-2"></a>
### 13.2 Handoff 必填项

- Current task / stage / gate
- Completed work
- Files and migrations changed
- Tests: command + result + evidence location
- Known failures / risks / assumptions
- Next exact action
- Last known good commit
- Uncommitted changes and ownership
- Architecture conflicts or ACP/ADR required

<a id="section-13-3"></a>
### 13.3 Checkpoint 规则

稳定 Gate、重要纵向链路、schema/contract 版本切换或可恢复发布点必须生成 checkpoint。checkpoint 记录 commit、contract version、migration level、image digests、fixture versions、通过的 Gate 与已知限制。current.md 始终指向最新 checkpoint，而不是复制其全部内容。

#### 崩溃恢复目标

新的 Agent 不扫描整个仓库重新猜架构。它通过 agent-context -> current -> 精确 Current Task 的真实队列状态 -> referenced specs/contracts -> git status/diff/commits 在一个可控上下文中恢复工作。

<a id="section-14"></a>
## 14. CI/CD 独立校验架构

```mermaid
flowchart LR
  Diff["Diff 分类"]
  Diff --> GoPath["backend/go/**"]
  Diff --> JavaPath["backend/java/**"]
  Diff --> Shared["contracts/** / DB / shared SDK"]
  Diff --> Rules["architecture / Agent / task template / acceptance / checker"]
  Rules --> Structure["规范 + 源码归属 + 依赖 + 触发负例"]
  GoCI --> Structure
  JavaCI --> Structure
  Structure --> Gate
  GoPath --> GoCI["Go CI<br/>unit + integration<br/>contract"]
  JavaPath --> JavaCI["Java CI<br/>unit + integration<br/>contract"]
  Shared --> Matrix["全平台兼容矩阵<br/>Go + Java + clients<br/>plugin + migration"]
  Matrix --> Artifacts["可重复制品<br/>镜像 / 客户端"]
  Matrix --> Smoke["Staging Smoke"]
  Artifacts --> Smoke
  Smoke --> Gate["Release Gate<br/>manifest + rollback"]
```

> Agent 负责提出变更；CI 独立验证事实。Agent 无权自行宣布 Gate 通过。
>
> 图 14-1 Path-aware CI DAG。分类分支相互独立；公共契约/schema/shared SDK 变更按表触发兼容矩阵，规范与检查器变更必须触发适用架构检查。部署/发布节点表示相应阶段要求，不把未来发布能力冒充当前 skeleton。

<a id="section-14-1"></a>
### 14.1 路径感知规则

| 变更路径 | 必跑作业 |
| --- | --- |
| backend/go/** | Go lint/unit/integration/contract；不默认跑 Java |
| backend/java/** | Java lint/unit/integration/contract；不默认跑 Go |
| clients/web/** | Web unit/build/protocol/plugin UI tests |
| clients/desktop/** 或 clients/mobile/** | architecture/client technology guard + 对应客户端 + SQLite migration + protocol tests |
| contracts/**、数据库迁移、shared protocol/plugin SDK | Go + Java + Web + Desktop + Mobile + old client fixtures + plugin fixtures + migration compatibility |
| deploy/**、ci/**、.github/workflows/** | 按当前阶段执行 compose/manifest/security/smoke/rollback validation，并验证分类与 Gate |
| spec/architecture/**、Agent 入口、handoff、活动任务/模板/batch、acceptance、架构检查器与测试 | baseline/resolver/ADR 一致性、活动引用、源码归属、Go/Java 适用阶段依赖检查、触发与正负控制；Markdown-only 不能全部跳过 |

<a id="section-14-2"></a>
### 14.2 流水线层次

static/lint -> unit -> contract -> integration -> compatibility -> build
-> immutable artifacts -> SBOM/signature -> staging deploy -> smoke/E2E
-> release gate -> canary/controlled rollout -> observe -> complete or rollback

<a id="section-14-3"></a>
### 14.3 兼容矩阵

完整兼容阶段的最低矩阵包含 Client Protocol v1、v2、HEAD；在相应协议与客户端版本尚未定义的早期阶段，只能明确报告现有契约向量/占位检查，不能虚构 v2 或声称已通过完整矩阵；后续阶段不得永久豁免。Go/Java profile；Echo/Poll 插件 fixture；SQLite old schema fixtures。服务端只维护一个当前实现版本与有限兼容窗口。latest/recommended/min_supported 必须在 Release Manifest 中显式声明，客户端版本号与 protocol_version 不绑定。

<a id="section-14-4"></a>
### 14.4 CI 与 Agent 的信任边界

Agent 可运行本地测试并提交证据，但 Gate 只能由隔离 Runner 从干净 checkout 重建后判定。核对精确 head SHA、要求运行的作业及实际结果；必跑作业缺失、异常 skip、失败或取消均不满足 Gate。测试环境未启用导致的 skip 不是集成 PASS；旧提交的绿色不覆盖新增要求。历史 ADR-0001 的适用及失效条件见 §12.2。任何需要跳过测试、重录 golden fixture、降低阈值或更改验收项的动作都视为架构/验收变更，必须单独审批。

<a id="section-15"></a>
## 15. Loop 1: 12 周预算、里程碑门禁驱动

```mermaid
flowchart LR
  S0["S0<br/>控制面<br/>W1<br/>Gate PASS"] --> S1["S1<br/>Go 纵切<br/>W2-3<br/>Gate PASS"]
  S1 --> S2["S2<br/>客户端同步<br/>W4-5<br/>Gate PASS"]
  S2 --> S3["S3<br/>Java 等价<br/>W6-7<br/>Gate PASS"]
  S3 --> S4["S4<br/>插件平台<br/>W8-9<br/>Gate PASS"]
  S4 --> S5["S5<br/>工程硬化<br/>W10<br/>Gate PASS"]
  S5 --> S6["S6<br/>5k RC<br/>W11-12<br/>Gate PASS"]
```

> 提前通过即立即进入下一阶段；任何必需项失败则留在当前阶段修复。周数仅是预算窗口。
>
> 图 15-1 依赖图而非固定甘特图。周数表示预算窗口；Gate 决定实际前进时间。原图在 S0 至 S6 七个阶段下方均标有 Gate PASS；此处分别置于对应阶段节点的末行，阶段间箭头仍只表示原图的前进方向。

#### Execution Policy

This loop is milestone-gated, not calendar-gated. A stage MAY begin immediately once all acceptance criteria of the previous stage pass. Agents MUST NOT wait for a scheduled date after Gate PASS, and MUST NOT advance while any required criterion is failed or unresolved.

| 阶段 | 预算窗口 | 范围 | Gate 证据 |
| --- | --- | --- | --- |
| S0 控制面 | W1 | Monorepo、spec/contracts/tasks/progress、CI skeleton、Compose、PostgreSQL/NATS/TLS；冻结 HTTP/WSS/Error/Session/Message/Sync/Plugin API v1 | 新 Agent 仅靠控制面可定位项目、状态、下一任务；契约 lint 与 skeleton CI PASS |
| S1 Go 纵向链路 | W2-3 | 注册/登录、WSS、搜索、好友、唯一私聊、文本发送、ACK、持久化、Outbox、NATS | A 搜索/添加 B 后发 hello，B 实时收到；contract/integration PASS |
| S2 客户端与Sync | W4-5 | Desktop/Mobile SQLite、optimistic/retry/Sync 和完整 Loop1 GUI；Web memory-only 完整 GUI；WEB后STATE→UI-REF→I18N→GROUP | 既有ACK/gap/乱序GUI条件与STATE/UI-REF/I18N/GROUP任务独立接受、集成、主仓库同步共同必需；真实故障/组件完整性/三语言/群聊与Architect证据 |
| S3 Java 等价 | W6-7 | Auth/Session/User/Friend/Conversation/Message/Sync/Outbox/NATS | 两 profile 同一 Golden Tests PASS；客户端零改动切换 |
| S4 插件平台 | W8-9 | Registry、Manifest、Permission、WASM、UI Host、Render Bundle、生命周期、Echo/Poll | 两个 fixture 在三端与双后端兼容；sandbox/权限负例 PASS |
| S5 工程硬化 | W10 | path-aware CI、compatibility matrix、migration/plugin tests、Release Manifest、rollback/security | Compatibility CI 可复现；无硬编码跳过；回滚演练 PASS |
| S6 性能与 RC | W11-12 | 500/1000/2500/5000 阶梯压测、profile、修复、soak、RC、architecture snapshot | 单机 5k authenticated WSS Gate PASS；正确性零红线违例；RC 可回滚 |

S2补充串行前置：LOOP1-WEB-001 → LOOP1-CLIENT-STATE-001 → LOOP1-CLIENT-UI-REF-001 → LOOP1-CLIENT-I18N-001 → LOOP1-GROUP-001 → S2 Gate；每项独立接受、集成、主仓库同步与旧门禁条件共同必需。

<a id="section-16"></a>
## 16. Loop 1 性能与可靠性验收

<a id="section-16-1"></a>
### 16.1 固定环境与连接定义

| 项 | Loop 1 定义 |
| --- | --- |
| 被测机 | 单机 8C / 16GB / 3TB；记录 OS、内核、容器限制、文件描述符、网络参数 |
| 连接数 | 5000 authenticated WSS users，不是空 TCP socket |
| 认证链 | TLS -> WebSocket Upgrade -> auth.bind -> Session validation -> Gateway registry -> heartbeat |
| 入口 | Load Generator 必须经过 TLS reverse proxy / 真实入口 |
| 后端 | Go profile 与 Java profile 分开测试、分开出报告 |
| 阶梯 | 500 -> 1000 -> 2500 -> 5000；每级稳定后才上一级 |

<a id="section-16-2"></a>
### 16.2 必测场景

| 场景 | 操作 | 正确性断言 |
| --- | --- | --- |
| 连接 soak | 维持 5000 认证连接与 heartbeat | 异常断连可解释；FD/内存/CPU 无无界增长 |
| 私聊 | 配置活跃率、频率、ACK/投递采样 | 无 ACK-before-commit、无重复逻辑消息、无错投 |
| 群聊 | 10/50/200/500 成员梯度，在线比例可配置 | 单消息单持久记录，fan-out 数量正确 |
| 重试 | 重复 request_id、ACK 丢失、网络中断 | 最终一条逻辑消息，客户端 SENT |
| 离线 Sync | seq 100 离线，服务器到 500；制造乱序和重复 | 101..500 完整、无永久 gap、contiguous_seq=500 |
| 重连风暴 | 批量断开后指数退避 + jitter 重连 | 入口可恢复，无同步雪崩 |

<a id="section-16-3"></a>
### 16.3 观测指标

至少记录 connections、handshake/auth success、CPU、RSS、GC、FD、network、PostgreSQL transaction/lock/latency/throughput、Outbox lag、NATS throughput、ACK p50/p95/p99、delivery p50/p95/p99、Sync latency/gaps、plugin runtime failures。数值 SLO 除 5000 连接与正确性红线外，以实测基线和 acceptance 文件为准，不在此凭空冻结。

<a id="section-16-4"></a>
### 16.4 Gate 判定

#### S6 PASS

5000 个认证 WSS 用户达到规定 soak 时长；所有正确性红线为 0；资源无无界增长；两 profile 均有可复现实验报告；任何降级、限制或瓶颈被记录；Release Candidate、manifest、migration 与 rollback rehearsal 全部通过。

<a id="section-17"></a>
## 17. Release、迁移与回滚规则

<a id="section-17-1"></a>
### 17.1 Release Manifest

```text
release_id / git_commit / build_time
backend_profile: go | java
container_digests / client_artifact_hashes
contract_version / protocol_versions / plugin_api_version
db_migration_level / sqlite_schema_versions
min_supported_client / recommended_client
feature_flags / rollout plan / rollback target
verification evidence links
```

<a id="section-17-2"></a>
### 17.2 发布规则

- 制品不可变：同一版本号不得覆盖镜像、客户端包或插件包。

- 从同一已验证 commit 构建一次，按环境提升制品；禁止生产环境重新构建。

- 先 migration compatibility，再服务端，再客户端；支持窗口内旧客户端必须继续工作。

- staging smoke/E2E、兼容矩阵、security、rollback rehearsal 未通过不得发布。

- Go 与 Java profile 的发布相互独立，但都声明同一 contract version。

<a id="section-17-3"></a>
### 17.3 数据库迁移

| 阶段 | 允许动作 | 禁止动作 |
| --- | --- | --- |
| Expand | 新增 nullable/有默认值字段、新表、新索引（评估锁） | 删除/重命名旧字段 |
| Migrate | 可重入 backfill、双写/双读兼容、验证计数与约束 | 一次性不可恢复数据改写 |
| Switch | 服务开始使用新结构，旧结构仍保留一个兼容窗口 | 混合版本尚在运行时 contract |
| Contract | 证据证明无旧版本依赖后删除旧结构 | 无备份/无回滚点直接清理 |

<a id="section-17-4"></a>
### 17.4 回滚

应用回滚必须指向 manifest 中已验证的前一不可变制品。数据库若已进入不可逆阶段，不得盲目回滚二进制；应优先forward-fix 或使用预先验证的 down migration。插件升级依靠 previous_version + plugin_kv 快照回滚。客户端 SQLite migration 必须保留升级 fixture，无法安全 down-migrate 时采用向前修复。

<a id="section-17-5"></a>
### 17.5 发布失败判定

出现认证失败率异常、ACK/投递错误、Outbox lag 持续增长、schema 兼容失败、插件 sandbox 越权、资源无界增长或正确性红线任一非零时，立即停止 rollout，并按 manifest 执行回滚/forward-fix。事故后生成 checkpoint 与 ADR/修复任务。

<a id="section-18"></a>
## 18. 可观测性、安全与运维基线

<a id="section-18-1"></a>
### 18.1 关联标识

所有链路使用 request_id、server_message_id、conversation_id、session_id（脱敏）、outbox_event_id、plugin_instance_id 关联。Trace 跨 Gateway/Core/DB/Outbox/NATS/Plugin Host 传播，消息正文默认不采集；token 严禁进入日志或 trace，与 §7.4 一致。

<a id="section-18-2"></a>
### 18.2 健康与就绪

| 探针 | 含义 |
| --- | --- |
| liveness | 进程事件循环仍工作；不得因下游短暂失败反复重启 |
| readiness | 能接受新流量：依赖连接、migration level、contract version 均满足 |
| degraded | 插件平台/NATS 局部失败但 IM durable path 可用；明确暴露，不伪装 healthy |

<a id="section-18-3"></a>
### 18.3 安全清单

- TLS 配置、依赖/SBOM、镜像/插件签名、secret 扫描、最小容器权限纳入 CI。

- WSS 鉴权前只允许 auth.bind/ping/pong；每条业务命令校验绑定 Session 与权限。

- 好友、群成员、消息、插件 Action 都有服务端授权；不可相信客户端 UI 隐藏。

- Custom Renderer 使用 CSP、隔离 origin/WebView、Bridge 白名单、配额；不可访问 Host DOM、token、任意网络、本地文件与进程。

- WASM 使用燃料/超时/内存限制与熔断；插件故障不得拖垮 Core。

<a id="section-18-4"></a>
### 18.4 告警优先级

P0: 数据丢失/错投/越权/ACK-before-commit；P1: 大面积认证/连接/Sync 失败、Outbox 堵塞；P2: 资源异常、插件自动禁用、单端兼容退化；P3: 非阻塞性能与开发体验问题。每个告警必须关联 runbook、owner 与最近已知良好 checkpoint。

<a id="section-19"></a>
## 19. 第一批 Agent 可执行任务

任务必须逐个进入 ready。S0 Gate 未通过前，S1 任务不得 active；依此类推。下面清单是阶段规划，不是现行队列快照；按 Task Spec 的真实依赖选择，不以表格/文件名顺序代替依赖。不授权并行修改同一契约。

| Task ID | 目标 | 阶段 | 交付物 | 验收 |
| --- | --- | --- | --- | --- |
| LOOP1-CTRL-001 | 建立 Monorepo 与规范目录 | S0 | repo skeleton; spec/ contracts/tasks/ progress/；README 仅指向权威入口 | 目录 lint PASS；无重复权威文档 |
| LOOP1-CTRL-002 | 编写 agent-context/current/task 模板 | S0 | handoff、progress、task schema | 新 Agent dry-run 能按顺序恢复 |
| LOOP1-CONTRACT-001 | 冻结 HTTP Auth/User/Friend 契约 | S0 | OpenAPI + errors + golden fixtures | schema lint；正/负例齐全 |
| LOOP1-CONTRACT-002 | 冻结 WSS Envelope/Auth/Message 契约 | S0 | auth.bind/ack、message.send/ack/created、session.revoked | contract generator/tests PASS |
| LOOP1-CONTRACT-003 | 冻结 Sync 与 Plugin API v1 | S0 | user cursor、conversation seq、Events/Queries/Actions/UI Host | fixtures 覆盖重复/乱序/权限拒绝 |
| LOOP1-DB-001 | 建立 canonical schema 与migration runner | S0 | users/sessions/friendships/conversations/members/messages/outbox/plugins | 唯一约束与迁移测试 PASS |
| LOOP1-INFRA-001 | Compose + PostgreSQL +NATS + TLS Proxy | S0 | go/java profile skeleton、真实 TLS入口 | clean checkout 一键启动 +smoke |
| LOOP1-CI-001 | Path-aware CI skeleton | S0 | diff classifier、Go/Java/client/shared jobs | 路径矩阵单元测试 PASS |
| LOOP1-GO-AUTH-001 | Go Auth/Session 纵切 | S1 | login/refresh/logout、slot、epoch、auth.bind | 同端替换旧 Session；多端并存 |
| LOOP1-GO-SOCIAL-001 | Go 搜索/好友/唯一私聊事务 | S1 | normalized pair、direct uniqueness、sync/outbox | 并发互加最终 1 friendship+ 1 direct |
| LOOP1-GO-MSG-001 | Go 文本消息 + seq +outbox | S1 | durable ACK、idempotency、dispatcher、NATS | ACK 丢失重试不重复；接收端实时收到 |
| LOOP1-E2E-001 | 首条纵向 E2E | S1 | A 登录搜索添加 B 并发送 hello | 从 TLS 入口运行；证据归档 |
| LOOP1-CLIENT-SQLITE-001 | SQLite schema 与 repository | S2 | UNIQUE(conversation_id, request_id)、UPSERT、migration fixture | 四条入口均幂等收敛 |
| LOOP1-CLIENT-UI-ARCH-001 | 客户端 UI 架构冻结 | S2 | 三端职责、Adaptive Glass Workspace、截图驱动 Architect Review | 独立 Review/CI 与 main 核验后冻结；不代替 GUI 实现 |
| LOOP1-CLIENT-SEND-001 | Optimistic send 状态机 | S2 | SENDING/SENT/FAILED/retry | SENT 不倒退；retry 复用request_id |
| LOOP1-SYNC-001 | 双层离线同步 | S2 | user cursor + per-conversation contiguous_seq | 乱序/重复/交叉实时流无gap |
| LOOP1-CLIENT-GUI-001 | Desktop/Mobile 完整 Loop1 GUI | S2 | Login/session、Chat、Friends、AI Placeholder、Plugin capability/unavailable、Settings/Profile、双主题/本地字体间距、Offline History、SENDING/SENT/FAILED/retry、Sync/reconnect、Desktop notification/tray/shortcut、Android emulator | CLIENT-UI-ARCH 与 spec/acceptance/client-gui.md；真实截图/Architect Review/修复重拍/Approval，再独立 Review、精确 HEAD CI、protected main 核验 |
| LOOP1-WEB-001 | Web 完整 Loop1 GUI | S2 | React + TypeScript；memory only；Chat/Friends/AI Placeholder/Plugin/Settings/Profile、双主题和本地字体/间距 | 无 SQLite/离线历史；遵守 CLIENT-UI-ARCH、client-gui 截图验收和独立 Review/精确 HEAD CI/main 核验 |

| LOOP1-CLIENT-STATE-001 | 消息状态、幂等重发与好友同步 | S2 | §6.6 A/B、seq排序、重启/cleanDB恢复、跨端好友 | 真实服务/DB/三端证据、独立Review/CI/集成同步 |
| LOOP1-CLIENT-UI-REF-001 | 组件职责拆分与完整性验证 | S2 | §6.6 页面/入口/组件/状态/import和覆盖对照 | STATE后行为等价/视觉保持、截图/Architect/独立接受同步 |
| LOOP1-CLIENT-I18N-001 | 三端国际化拆包 | S2 | §6.6 en/zh-CN/ja-JP、固定语言入口/偏好 | UI-REF后键/参数/回退/三语言截图/Architect/独立接受同步 |
| LOOP1-GROUP-001 | 建群、成员添加与三端群聊接入 | S2 | §4.3/§6.7、群公共契约/事务/三端/i18n | I18N及GROUP-PLAN接受后，G01..G09/真实入口/截图/Architect/双审/CI/同步 |

### S2 最小任务依赖与执行顺序（Human-approved ADR-0007）

LOOP1-CLIENT-SQLITE-001（已接受） → LOOP1-CLIENT-UI-ARCH-001（UI 冻结已接受，当前规划补充另行验收） → LOOP1-CLIENT-SEND-001 → LOOP1-SYNC-001 → LOOP1-CLIENT-GUI-001 → LOOP1-WEB-001 → LOOP1-CLIENT-STATE-001 → LOOP1-CLIENT-UI-REF-001 → LOOP1-CLIENT-I18N-001 → LOOP1-GROUP-001 → S2 Gate。

ADR-0007当时只新增一个产品 UI ID LOOP1-CLIENT-GUI-001；ADR-0012追加三个S2产品ID，原接受历史不撤销。Desktop/Mobile GUI 独立边界包含上述完整界面及既有发送/同步编排的可观察状态，不重新实现 SQLite、发送或 Sync 领域逻辑。GUI 明确依赖 SQLITE、UI-ARCH、SEND、SYNC 四个已接受任务；Web 完整 GUI 使用原 LOOP1-WEB-001 且在 GUI 后执行。各任务在真实队列中唯一存在，依赖未接受不得激活；此前ADR-0007/0012 Human endpoint及三产品backlog是各自当时范围；本轮ADR-0013 endpoint为群规划独立接受/集成同步后停止，GROUP保持backlog，S2 OPEN。

GUI/Web 均须引用 spec/acceptance/client-gui.md 和 CLIENT-UI-ARCH，完成真实运行截图 → Architect Review → 修复 → 重新截图 → Architect Approval → fresh independent Review → exact-head applicable hosted CI → protected integration/actual-main verification。S2 仅允许 ADR-0013 群聊所需且先独立冻结接受的公共 HTTP/错误/必要 additive migration 增量；不实现 AI API/chat/Agent/RAG、Plugin runtime、Marketplace、S4 renderer 或其他新公共 API；Web 始终 React/TypeScript memory only、no SQLite、no offline history。偏好仅存外观设置，不授权聊天持久化；未冻结具体存储机制按 §2.3 先决策后实现。

<a id="section-20"></a>
## 20. 后续任务队列与依赖

| Task ID | 依赖 | 目标 | Gate |
| --- | --- | --- | --- |
| LOOP1-CLIENT-UI-ARCH-001 | LOOP1-CLIENT-SQLITE-001 | UI architecture 冻结与当前 MVP 规划补充验收 | S2 |
| LOOP1-CLIENT-SEND-001 | LOOP1-CLIENT-SQLITE-001 + LOOP1-CLIENT-UI-ARCH-001 | Desktop/Mobile 发送编排；Repository 先持久化再 WSS，ACK/realtime/Sync 收敛、FAILED/retry 同 ID | S2 |
| LOOP1-SYNC-001 | LOOP1-CLIENT-SEND-001 | 双层 Sync 编排及断线重连；保留领域职责 | S2 |
| LOOP1-CLIENT-GUI-001 | LOOP1-CLIENT-SQLITE-001 + LOOP1-CLIENT-UI-ARCH-001 + LOOP1-CLIENT-SEND-001 + LOOP1-SYNC-001 | Desktop/Mobile 完整 GUI；CLIENT-UI-ARCH、client-gui 截图/Architect/独立 Review/CI/main 验收 | S2 |
| LOOP1-WEB-001 | LOOP1-CLIENT-GUI-001 | Web 完整 Loop1 GUI；React/TypeScript memory only，无 SQLite/离线历史，同一截图验收 | S2 |
| LOOP1-CLIENT-STATE-001 | LOOP1-WEB-001 + LOOP1-CLIENT-SUPPLEMENT-PLAN-001正式生效 | §6.6真实A/B、排序恢复和好友同步 | S2 |
| LOOP1-CLIENT-UI-REF-001 | LOOP1-CLIENT-STATE-001独立接受/集成/同步 | §6.6组件拆分与全回归/Architect | S2 |
| LOOP1-CLIENT-I18N-001 | LOOP1-CLIENT-UI-REF-001独立接受/集成/同步 | §6.6三语言资源与本地语言偏好/Architect | S2 |
| LOOP1-GROUP-001 | LOOP1-CLIENT-I18N-001 + LOOP1-GROUP-PLAN-001独立接受/集成/同步 | §4.3/§6.7群契约先冻结、建群/任意有效成员加本人好友/三端入口及sender身份 | S2 |
| LOOP1-JAVA-AUTH-001 | S2 PASS + Auth contracts | Java/Spring Auth/Session 等价实现 | S3 |
| LOOP1-JAVA-IM-001 | Java Auth + IM contracts | Friend/Conversation/Message/Sync/Outbox/NATS | S3 |
| LOOP1-PARITY-001 | Go + Java core + S2 PASS | Golden parity；同一客户端制品/代码无需业务修改切换 Go/Java profile，GUI 不改写协议，两 profile 当前关键纵向流程通过 | S3 |
| LOOP1-S4-ARCH-001 | S3 PASS | 分类插件架构及启动条件 | S4 |
| LOOP1-PLUGIN-REG-001 | S4-ARCH 接受与同步 + Plugin API v1；新包按独立接受的分类契约 | Registry、immutable artifact、validation | S4 |
| LOOP1-PLUGIN-WASM-001 | Registry | WASM host、permissions、limits、circuit breaker | S4 |
| LOOP1-PLUGIN-UI-001 | Registry + client hosts | Declarative UI/Render Bundle review/sandbox；遵守 CLIENT-UI-ARCH，禁止控制一级导航；真实宿主 UI 证据，显著视觉变化按 client-gui Architect 截图验收 | S4 |
| LOOP1-PLUGIN-LIFE-001 | WASM/UI | install/enable/disable/uninstall/upgrade/rollback | S4 |
| LOOP1-PLUGIN-FIX-001 | Plugin runtime | Echo/Poll 在 Web/Desktop/Mobile 真实宿主 UI 与两 profile 验证；真实运行证据及适用 Architect 截图批准 | S4 |
| LOOP1-COMPAT-001 | S4 PASS | Web/Desktop/Android 与 old-client 兼容矩阵、SQLite migration、UI/theme/local preference 与 Plugin UI compatibility | S5 |
| LOOP1-RELEASE-001 | compat CI | Desktop/Android 实际制品、Web 制品、manifest/hash/signing、install/upgrade/rollback smoke 和 staging rehearsal | S5 |
| LOOP1-LOAD-001 | S5 PASS | Go load generator + scenarios + evidence format | S6 |
| LOOP1-LOAD-GO-001 | load harness | Go 500->5000 benchmark/soak | S6 |
| LOOP1-LOAD-JAVA-001 | load harness | Java 500->5000 benchmark/soak | S6 |
| LOOP1-RC-001 | all gates | 三端最终可运行制品、关键 GUI smoke；相对最近 Architect-approved 截图集有实质视觉变化则重拍并批准；最终 5k/RC/rollback/architecture snapshot，容量负载由 harness 承担，不把 GUI 自动化放入 5000 WSS 热路径 | Loop 1 |

S4 从 LOOP1-S4-ARCH-001 架构冻结开始。其接受并同步后，REG 先在 contracts/ 冻结登记所需的新版本及可迁移存储约束，再实现 Registry。WASM 与 UI 各依赖已验收的 Registry，LIFE 依赖两种宿主，FIX 依赖可运行的生命周期。writer 仍串行。Gate 同时要求双 profile、真实 Web/Desktop/Android 宿主和既有 Echo/Poll；增补两个真实纯 UI 样包覆盖分类数据、加载失败、权限和隔离负例。同一个测试输入分别记录 Core 配置修订、各端加载与服务端执行次数。S5 兼容矩阵、S6 容量不作为 S4 启动条件。

<a id="section-20-1"></a>
### 20.1 依赖纪律

- 先契约与不变量，后实现；先 Go reference vertical slice，后客户端，再 Java parity。

- 插件平台不得抢跑到 IM 主链稳定之前；兼容 CI 不得延后到发布前临时补。

- 性能优化必须有 profile/metric 证据和回归测试；禁止先加基础设施再找问题。

- 提前完成形成 schedule buffer，并立即推进下一 Gate，不做无验收价值的额外功能。

<a id="section-21"></a>
## 21. Agent 首日执行清单

<a id="section-21-1"></a>
### 21.1 第 0-2 小时

| 动作 | 输出 |
| --- | --- |
| 按第 13 章读取顺序恢复上下文 | 一段不超过 10 行的理解摘要，引用当前 Stage/Gate/Task |
| 检查 git status/diff 与目录现状 | 明确未提交改动归属，不覆盖 |
| 运行最小 verification | 记录命令、结果、耗时；失败则写 blocker |
| 确认 Task Spec 的 allowed_paths/forbidden | 任何冲突先升级，不扩大范围 |

<a id="section-21-2"></a>
### 21.2 第一个实现回合

- PLAN: 从 acceptance 倒推最小实现与测试
- IMPLEMENT: 只改 allowed_paths；先写/更新测试向量
- TEST: unit -> contract -> integration 的最小相关集合
- REVIEW: 新独立 Reviewer 重新读取权威输入，检查行为、职责归属、依赖方向、最小性、diff 与不变量；实现者自检不能替代
- HANDOFF: 更新 task + current.md；Gate 点生成 checkpoint

<a id="section-21-3"></a>
### 21.3 Agent 的停止条件

- 需要改变 frozen architecture、公共契约或安全边界，但没有批准的 ADR。

- 发现当前任务会覆盖他人未提交改动，且无法安全隔离。

- 验收标准不可执行或相互矛盾；必须先修 Task Spec。

- 迁移/回滚存在不可逆数据风险且无明确授权。

#### 开始工作的最短路径

如果仓库尚为空：领取 LOOP1-CTRL-001。完成后立即创建 LOOP1-CTRL-002、三项 Contract 任务、DB/Infra/CI skeleton，并以 S0 Gate 为第一目标。不得直接开始聊天 UI 或插件功能。

<a id="appendix-a"></a>
## 附录 A. Gate Checklist

| Gate | 全部为 PASS 才可前进 |
| --- | --- |
| S0 | spec/contracts/tasks/progress 完整；CI/Compose/TLS/PostgreSQL/NATS skeleton；Agent dry-run 可恢复；无重复权威 |
| S1 | Go Auth -> Friend -> Direct -> Message 全链；durable ACK/outbox/NATS；contract/integration/E2E PASS |
| S2 | SQLITE/UI-ARCH/SEND/SYNC/CLIENT-GUI/WEB及LOOP1-CLIENT-STATE-001、LOOP1-CLIENT-UI-REF-001、LOOP1-CLIENT-I18N-001、LOOP1-GROUP-001全部独立接受、集成与主仓库同步；Desktop/Mobile 完整 Loop1 GUI，Web memory only/no SQLite/no offline history；client-gui 真实截图/Architect Approval、fresh independent Review、精确 HEAD CI/main 验证；ACK 丢失/离线 gap/乱序重复 PASS |
| S3 | Java 核心等价；Go/Java Golden Tests；客户端零修改 profile switch |
| S4 | Registry/WASM/UI/Render Bundle/lifecycle；Echo/Poll 与两个纯 UI 样包；双 profile、三端宿主，含纯 UI 零后端、权限、隔离、修订与恢复负例 |
| S5 | Path-aware CI、全平台 compatibility、migration、manifest、security、rollback rehearsal |
| S6 | 两 profile 各自 500->5000；authenticated WSS；soak；正确性红线 0；RC 可回滚 |

#### 通用 Gate 条件

- 功能/交付物完成且与 Task Spec 一致。

- 自动化测试在干净环境通过，兼容性未破坏；适用源码/依赖/规范检查通过，新独立 Review 与精确候选 hosted CI 有效。

- 无未处理 blocker、未批准架构偏离或隐藏 skip。

- spec/progress/current.md 已更新，证据可定位。

- 形成可恢复 checkpoint，记录 last known good commit。

<a id="appendix-b"></a>
## 附录 B. 冻结不变量速查

| 域 | 不变量 |
| --- | --- |
| Session | 同 user/client_type 最多一个有效 Session；不同 client_type 可同时登录；epoch 使旧端失效 |
| Friend | 规范化 pair 唯一；好友与唯一 DIRECT Conversation 同事务 |
| Group | 建群自动含创建者；有效成员仅从本人好友加人；create/add request幂等、整批原子；响应丢失原ID重试 |
| Message | ACK=durable commit；conversation 内 seq 单调；服务端幂等 key 含 sender/conversation/request |
| Outbox | 与业务数据同事务；NATS 可重复/短暂遗漏；Sync 保证最终完整 |
| SQLite | UNIQUE(conversation_id, request_id)；所有入口事务 UPSERT；SENT 不回退 |
| Sync | user cursor 只管低频状态；消息按 conversation seq；contiguous_seq 不跨 gap |
| Web | 无聊天 DB、无离线历史；页面生命周期之外不保证消息状态 |
| Plugin | 版本制品不可变；权限最小化；WASM/renderer sandbox；含后端的制品与其 renderer 同版本原子绑定；纯 UI 禁止后端 |
| Architecture | §2.2 权威顺序；contracts/ 是机器可验证公共契约唯一来源；§3/§10 服务职责/源码归属/依赖共同约束 Go/Java；allowed_paths 不豁免架构 |
| CI | 后端路径感知；shared contract/schema/SDK 变更触发兼容矩阵；规范/Agent/模板/检查器变更触发适用架构验证；必跑作业缺失/失败/异常 skip 不能 PASS |
| Release | 不可变制品 + manifest；expand/migrate/switch/contract；发布前验证回滚 |

#### 文档结束

本方案是 Loop 1 的正式执行基线。任何新增目标必须先进入 backlog；任何架构变更必须走 ACP/ADR；任何阶段前进必须以 Gate 证据为准。

Human-approved client clarification under ADR-0005: version remains v1.1; canonical bytes/hash changed; immutable historical PDF and older ADR/evidence unchanged. PR7 withdrawn implementation deviation is not architecture authority. No public contract/ACK/Sync/security/compatibility change.
