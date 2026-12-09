# MySQL 分区

MySQL 支持表分区以改善大表的管理和查询性能。

## 分区策略

MySQL 支持以下分区策略：

| 策略 | 表达式类 | 说明 |
|------|---------|------|
| RANGE | `MySQLPartitionByRange` | 按范围分区，如 `PARTITION BY RANGE (id)` |
| RANGE COLUMNS | `MySQLPartitionByRangeColumns` | 按多列范围分区 |
| LIST | `MySQLPartitionByList` | 按值列表分区 |
| LIST COLUMNS | `MySQLPartitionByListColumns` | 按多列值列表分区 |
| HASH | `MySQLPartitionByHash` | 哈希分区，支持 LINEAR |
| KEY | `MySQLPartitionByKey` | 类似 HASH，使用 MySQL 内置哈希函数 |

### 创建分区表

```python
from rhosocial.activerecord.backend.expression.statements import PartitionDefinitionExpression
from rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition import (
    MySQLPartitionByRange, MySQLPartitionValue, MySQLPartitionMaxValue,
)

# RANGE 分区
partition_by = MySQLPartitionByRange(
    dialect,
    keys=["created_at"],
    partitions=[
        PartitionDefinitionExpression(dialect, "p_old", less_than=[MySQLPartitionValue(dialect, "2024-01-01")]),
        PartitionDefinitionExpression(dialect, "p_current", less_than=[MySQLPartitionMaxValue(dialect)]),
    ]
)

# 在 CREATE TABLE 中使用
# sql: 'PARTITION BY RANGE (created_at) (PARTITION p_old VALUES LESS THAN ("2024-01-01"), PARTITION p_current VALUES LESS THAN MAXVALUE)'
```

## 分区生命周期管理

### ADD PARTITION

```python
from rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition import (
    MySQLAddPartitionExpression,
)

add_part = MySQLAddPartitionExpression(
    dialect,
    table="orders",
    partitions=[
        PartitionDefinitionExpression(dialect, "p_new", less_than=[MySQLPartitionValue(dialect, "2025-01-01")]),
    ]
)
# sql: 'ALTER TABLE orders ADD PARTITION (PARTITION p_new VALUES LESS THAN ("2025-01-01"))'
```

### DROP PARTITION

```python
from rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition import MySQLDropPartitionExpression

drop_part = MySQLDropPartitionExpression(dialect, table="orders", partitions=["p_old"])
# sql: 'ALTER TABLE orders DROP PARTITION p_old'
```

### EXCHANGE PARTITION

```python
from rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition import MySQLExchangePartitionExpression

exchange = MySQLExchangePartitionExpression(
    dialect, table="orders", partition="p_current",
    exchange_table="orders_staging", with_validation=True
)
# sql: 'ALTER TABLE orders EXCHANGE PARTITION p_current WITH TABLE orders_staging WITH VALIDATION'
```

## 辅助工具

```python
from rhosocial.activerecord.backend.impl.mysql.expression.statements.partition_lifecycle import (
    MySQLAddPartitionHelper, MySQLDropOldestPartitionHelper,
)

# 批量添加分区（自动命名）
helper = MySQLAddPartitionHelper(dialect, "orders", [less_than_value1, less_than_value2])
for expr in helper:
    # 执行每个 ADD PARTITION
    pass

# 删除最旧分区
helper = MySQLDropOldestPartitionHelper(dialect, "orders")
for expr in helper:
    pass
```

## 分区维护

| 操作 | 表达式 | 说明 |
|------|--------|------|
| 分析 | `MySQLAnalyzePartitionExpression` | 更新索引统计 |
| 检查 | `MySQLCheckPartitionExpression` | 检查数据一致性 |
| 优化 | `MySQLOptimizePartitionExpression` | 回收空间 |
| 重建 | `MySQLRebuildPartitionExpression` | 重建分区 |
| 修复 | `MySQLRepairPartitionExpression` | 修复损坏 |

## 分区能力：建议与内省

MySQL 不提供独立的分区维护辅助类。分区 DDL 通过后端的**分区建议**协议提供，
目录侧由引擎自身的**分区内省**家族回答；二者共同构成本后端处理分区的唯一来源。

调用方把目标布局描述为一个 `PartitionRequest` —— 一个冻结值，带 `table`、
`keys`、`definitions`、`names`、`source`、`target`、`cutoff`、`count`、
`mode` 等具名字段。`PartitionRequest.for_<verb>()` 构造器按生命周期动词填充
所需字段，dialect 把该请求转成真实的 MySQL 语句链。请求与应答中的每一组封闭
词汇都是核心库的枚举：`strategy` 是 `PartitionStrategy`，`mode` 是
`PartitionMode`，`requested`（要报告的属性）是 `PartitionProperty` 元组，拒绝时的
`alternatives` 是 `PartitionFallback` 元组 —— 机制种类，而非 SQL 文本。这些成员
都是 `str` 枚举，因此仍写历史单词字面量的调用方不受影响。

```python
from rhosocial.activerecord.backend.expression import Column
from rhosocial.activerecord.backend.expression.statements import PartitionDefinitionExpression
from rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition import MySQLPartitionValue
from rhosocial.activerecord.backend.suggestion import PartitionMode, PartitionRequest, PartitionStrategy

strategy = PartitionStrategy.RANGE
definitions = [
    PartitionDefinitionExpression(dialect, "p2026", less_than=[MySQLPartitionValue(dialect, "2027-01-01")]),
    PartitionDefinitionExpression(dialect, "p2027", less_than=[MySQLPartitionValue(dialect, "2028-01-01")]),
]

build = dialect.suggest_partition_build(
    PartitionRequest.for_build(strategy, keys=[Column(dialect, "id")], definitions=definitions)
)
add = dialect.suggest_partition_add(
    PartitionRequest.for_add(strategy, table="orders", definitions=definitions)
)
retention = dialect.suggest_partition_retention(
    PartitionRequest.for_retention(
        strategy, table="orders", definitions=definitions, cutoff="2027-01-01"
    )
)
```

每个建议都是冻结值，其 `operations` 有三种可能：可由 dialect 渲染、由调用方执行的
真实 MySQL 表达式节点元组；本后端对该策略/请求没有相应机制时的 `False`；
以及无需操作时返回的 `None`。八个方法覆盖 `build`、`add`、`drop`、`retention`、
`split`、`merge`、`table_alter` 与 `table_drop`，SQL 的具体拼写由 方言格式化函数负责。
对 RANGE 保留策略，上界小于等于截止时间的分区视为过期，且始终保留表的最后一个分区。

目录侧通过内省回答：

```python
if dialect.supports_partition_metadata_introspection():
    state = backend.introspector.get_partition_state("orders")
    if state.scheme is None:
        print("未分区")
    for bound in state.bounds:
        print(bound.name, bound.upper, bound.is_maxvalue)
```

`get_partition_state()` 返回核心库的中立 `PartitionState`：`scheme is None`
表示该表未分区，`upper` 携带 `PARTITION_DESCRIPTION`，`MAXVALUE` 会设置
`is_maxvalue`，而每个分区的 `row_count` / `size_bytes` 仅在
`include_stats=True` 时填充。上面这个探针来自核心库，也是本后端分区家族
唯一的探针；完整的探针表见 [数据库内省](introspection.md)。

## 表生命周期计划：CREATE 与 DROP

`suggest_create_table(CreateTableRequest(...))` 与
`suggest_drop_table(DropTableRequest(...))` 返回的是有序计划，而不仅是平铺的
语句列表。调用方会读到的每个字段：

| 字段 | 含义 |
|------|------|
| `steps` | 有序的 `TableStep`。每步带 `role`（`TableStepRole`）、可选的 `statement`（真实表达式；为 `None` 时表示该角色由消费方物化）以及可选的 `target`（该步寻址的对象） |
| `failure_policy` | 只有 DDL 能加入外层事务时才是 `atomic`；无法回滚的多步链是 `stop_and_report`；单步答案是 `single_statement` |
| `advisories` | `non_transactional_chain`、`external_interference`、`no_success_guarantee`。只是警告：语句链仍会返回、仍可执行 |
| `alternatives` / `reason` | 答案被拒绝或受限时可改走的路由及原因 |
| `sequence_dispositions` | 每个具名序列：`dropped_with_table`、`kept` 或 `external_owner` |
| `transactional_ddl` | MySQL 恒为 `False`：DDL 隐式提交 |

MySQL 把索引、注释、外键与分区子句都内联进 CREATE TABLE，因此一个声明就是
一个 `table` 步。不会有 `partition_child` 步（子句随表走），也不会有
`index`、`comment`、`constraint` 步：外键位于语句内部的最末尾，而不是语句之后。
只给表引用的请求保持历史答案：`steps` 为空，平铺的 `statements` 就是全部答案；
`inline` 是更强的声明，表示计划恰好是一个 `table` 步。
`generated_key_object` 只在建表前必须先有序列时出现；`AUTO_INCREMENT` 键不需要
前置步，而且 MySQL 根本没有序列支撑的列机制——请求它会得到带 `auto_increment`
备选的拒绝。

DROP TABLE 是相反的次序：先每个 `dependent_constraint` 步（对每个入向外键执行
`ALTER TABLE ... DROP CONSTRAINT`，前提是方言能渲染它），再 `table`。MySQL 没有
独立的 SEQUENCE 对象，所以序列永远不会成为一步：由 `sequence_dispositions`
报告——调用方声明归表所有的记为 `kept`，归别处所有的记为 `external_owner`，
由调用方另行删除。

由于 DDL 隐式提交，多步链是 `stop_and_report` 并携带全部三条警告：可以执行，
但要明白后面失败时前面的步骤已经生效。警告从不移除语句链。

```python
from rhosocial.activerecord.backend.suggestion import DropTableRequest

answer = dialect.suggest_drop_table(
    DropTableRequest(
        table=Table(dialect, "orders"),
        inbound_foreign_keys=("order_items.order_id",),
        owned_sequences=("orders_id_seq",),
        external_sequences=("orders_audit_seq",),
    )
)
# 角色：dependent_constraint、table
# 策略：stop_and_report；警告包含 NON_TRANSACTIONAL_CHAIN
# 处置：orders_id_seq: kept，orders_audit_seq: external_owner
```

## 子分区

MySQL 只支持 `HASH` 与 `KEY`（及其 `LINEAR` 变体）子分区。
`SUBPARTITION BY RANGE` 或 `LIST` 会抛出 `UnsupportedFeatureError`，不会静默降级。

`build` 建议通过 `request.subpartition`（一个带 `strategy`、`keys`、`count`、
`definitions` 的 `PartitionSubpartition`）接收子分区声明。声明存在时，
`suggest_partition_build` 会把一个真实的 `MySQLSubpartitionClause` 追加到父
RANGE/LIST 子句上，渲染出的 CREATE TABLE 在父子句与分区定义之间携带
`SUBPARTITION BY ...`：

```python
from rhosocial.activerecord.backend.suggestion import PartitionRequest, PartitionStrategy, PartitionSubpartition

build = dialect.suggest_partition_build(
    PartitionRequest.for_build(
        PartitionStrategy.RANGE,
        keys=[Column(dialect, "created_at")],
        definitions=ranges,
        subpartition=PartitionSubpartition(
            strategy=PartitionStrategy.HASH,
            keys=("tenant_id",),
            count=2,
        ),
    )
)
# PARTITION BY RANGE (`created_at`)
#   SUBPARTITION BY HASH (`tenant_id`) SUBPARTITIONS 2
#   (PARTITION p0 VALUES LESS THAN 100, PARTITION p1 VALUES LESS THAN 200)
```

其它情形与其他拒答一致：只有 RANGE/LIST 父分区、且 `supports_subpartitioning()`
为 `True` 时才能携带该子句，其余情况一律显式 `False`，其 `reason` 指出问题所在 ——
父分区不是 RANGE/LIST、子分区策略不是 HASH/KEY、缺少子分区键、count 非正数，
或服务端无法拼写该声明。`PartitionSubpartition.definitions`（显式子分区名称）同样
被拒绝：MySQL 的显式子分区按父分区逐个声明。

```python
from rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition import (
    MySQLSubpartitionClause, MySQLSubpartitionStrategy,
)

subpartition_by = MySQLSubpartitionClause(
    dialect,
    strategy=MySQLSubpartitionStrategy.HASH,
    expression=Column(dialect, "tenant_id"),
    count=4,
)
```

分区定义可携带显式 `subpartition_definitions`，这些名称会覆盖父分区的模板。

## 方言检查

```python
if dialect.supports_table_partitioning():
    # 支持表分区

if dialect.supports_range_columns_partitioning():
    # 支持 RANGE COLUMNS 分区

if dialect.supports_exchange_partition():
    # 支持 EXCHANGE PARTITION
```
