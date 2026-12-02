# 安装实例授权格式批准与验证

已接受的 Registry 分别判定 PREVIEW、TEST 和 PUBLIC 资格。安装时选择的用途和操作授权保存在会话的插件实例上。2026-12-02 协调者就两端如何识别该记录向架构负责人提问。

> 产品接入还缺一个授权事实：Registry 可同时保存 TEST 和 PUBLIC 获取资格，现有实例却只有未定义格式的 grants。若 PUBLIC 已撤而 TEST 仍有效，两个后端无法从现有记录判断该实例应否继续执行。是否授权在现有 grants JSONB 上冻结共享格式，绑定已安装版本、选定用途和实际获准的操作权限，缺失或旧格式先停派、经明确授权后恢复？

用户答复原文如下。

> 授权冻结该格式，保留旧数据，补做两端兼容和撤权验证

[列的读取规则](../../../../contracts/database/README.md#installed-business-instance-grants)及[机器格式](../../../../contracts/plugin-api/instance-grants-v1.schema.json)约束同一数据库中的安装授权记录。会话、插件继续取自实例行键。记录只保存制品版本、单一用途和已获准的操作权限及本格式的标识。已有 JSONB、版本引用和历史校验数据继续保存。

两端产品验收应先读取同一条旧格式实例，核对原始 JSONB、零派发、零副作用；经明确授权替换后重放同一已提交事件并验证获准操作；仅撤销 PUBLIC、保留 TEST，随后检查新派发和原身份 Action 重试均遭拒。相同会话中另外一个合法实例和普通 IM 应继续工作。格式候选的离线向量为这项产品验收提供相同输入。实际结果由 Go、Java 的产品切片记录。

## 本地验证

Recorder `R-INSTANCE-GRANTS-7974` 记录本地校验。命令 `python -Xutf8 -B contracts/plugin-api/verify-instance-grants.py` 验证 20 种存储格式和 23 项授权选择；它们涵盖空授权、旧格式、未知格式、跨作用域与跨版本拒绝、双用途撤权、事件和桥接权限及 UI 插槽限制。现有两项 guest ABI 检查、Plugin API v1 和 Registry 2.0 校验均通过。

本候选以 `2987fc2323915c2d62f06634a2840b926b413caa` 的迁移账本类型修复为基础。托管提交前的两项新独立审查及后续实际主线验收仍待完成。
