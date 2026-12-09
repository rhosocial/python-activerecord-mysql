# MySQL DDL 操作

MySQL 后端支持与核心库相同的类型安全 DDL 表达式。

## 支持的操作

| 操作 | MySQL 支持 | 备注 |
|----------|--------------|-------|
| `CreateTableStatement` | ✅ 完整 | PRIMARY KEY, NOT NULL, UNIQUE 等 |
| `DropTableStatement` | ✅ 完整 | IF EXISTS 支持 |
| `AlterTableStatement` | ✅ 完整 | ADD/DROP COLUMN |
| `CreateIndexStatement` | ✅ 完整 | 索引类型 (BTREE, HASH) |
| `DropIndexStatement` | ✅ 完整 | |
| `CreateViewStatement` | ✅ 完整 | MySQL ALGORITHM 选项 |
| `DropViewStatement` | ✅ 完整 | |
| `CreateTableStatement` | ✅ 完整 | 分区支持（RANGE, LIST, HASH, KEY） |
| `PartitionByRange` | ✅ 完整 | RANGE 和 RANGE COLUMNS 分区 |
| `PartitionByList` | ✅ 完整 | LIST 和 LIST COLUMNS 分区 |
| `PartitionByHash` | ✅ 完整 | HASH 和 LINEAR HASH 分区 |
| `PartitionByKey` | ✅ 完整 | KEY 和 LINEAR KEY 分区 |

## MySQL 特性

### 表生命周期计划

`dialect.suggest_create_table(CreateTableRequest(...))` 与
`dialect.suggest_drop_table(DropTableRequest(...))` 在平铺语句链之外返回有序
计划（`steps`、`failure_policy`、`advisories`、`alternatives`/`reason`，DROP 还有
`sequence_dispositions`）。在 MySQL 上整个声明就是一个 `table` 步——索引、注释、
外键与分区子句都内联——且 DDL 隐式提交，因此多步链会携带非事务性警告，但仍可
执行。字段含义与 DROP 的次序见
[分区文档](../mysql_specific_features/partition.md)。

### 分区支持

MySQL 支持丰富的表分区策略。详见 [分区文档](../mysql_specific_features/partition.md)。

```python
from rhosocial.activerecord.backend.expression.statements import PartitionDefinitionExpression
from rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition import (
    MySQLPartitionByRange, MySQLPartitionValue, MySQLPartitionMaxValue,
)

partition = MySQLPartitionByRange(
    dialect,
    keys=["created_at"],
    partitions=[
        PartitionDefinitionExpression(dialect, "p1", less_than=[MySQLPartitionValue(dialect, "2024-01-01")]),
        PartitionDefinitionExpression(dialect, "p2", less_than=[MySQLPartitionMaxValue(dialect)]),
    ]
)

create_table = CreateTableStatement(
    dialect,
    table_name="orders",
    columns=[...],
    partition_clause=partition,
)
```

### ALGORITHM 选项

MySQL 视图支持 ALGORITHM 来控制执行方式：

```python
from rhosocial.activerecord.backend.expression import ViewOptions, ViewAlgorithm

create_view = CreateViewStatement(
    dialect,
    view_name="optimized_view",
    query=query,
    options=ViewOptions(algorithm=ViewAlgorithm.MERGE)
)
```

### 存储引擎

MySQL 支持指定存储引擎：

```python
create_table = CreateTableStatement(
    dialect,
    table_name="users",
    columns=columns,
    dialect_options={"engine": "InnoDB"}
)
```

## 运行示例

```bash
cd python-activerecord-mysql
source .venv3.8/bin/activate
PYTHONPATH=src python docs/examples/chapter_04_ddl/ddl.py
```

示例测试：
1. 创建带约束的表
2. 使用 IF NOT EXISTS 创建表
3. ALTER TABLE - 添加列
4. ALTER TABLE - 删除列
5. 使用 IF EXISTS 删除表
6. 内省验证架构变化

> **注意**：MySQL 具有与 SQLite 不同的 ALTER TABLE 支持。完整的 MySQL DDL 功能请参考 [MySQL 9.6 文档](https://dev.mysql.com/doc/refman/9.6/en/sql-statements.html)。