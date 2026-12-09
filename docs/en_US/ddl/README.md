# MySQL DDL Operations

The MySQL backend supports the same type-safe DDL expressions as the core library.

## Supported Operations

| Operation | MySQL Support | Notes |
|----------|--------------|-------|
| `CreateTableStatement` | ✅ Full | PRIMARY KEY, NOT NULL, UNIQUE, etc. |
| `DropTableStatement` | ✅ Full | IF EXISTS support |
| `AlterTableStatement` | ✅ Full | ADD/DROP COLUMN |
| `CreateIndexStatement` | ✅ Full | Index types (BTREE, HASH) |
| `DropIndexStatement` | ✅ Full | |
| `CreateViewStatement` | ✅ Full | MySQL ALGORITHM options |
| `DropViewStatement` | ✅ Full | |
| `CreateTableStatement` | ✅ Full | Partition support (RANGE, LIST, HASH, KEY) |
| `PartitionByRange` | ✅ Full | RANGE and RANGE COLUMNS partitioning |
| `PartitionByList` | ✅ Full | LIST and LIST COLUMNS partitioning |
| `PartitionByHash` | ✅ Full | HASH and LINEAR HASH partitioning |
| `PartitionByKey` | ✅ Full | KEY and LINEAR KEY partitioning |

## MySQL-Specific Features

### Table lifecycle plans

`dialect.suggest_create_table(CreateTableRequest(...))` and
`dialect.suggest_drop_table(DropTableRequest(...))` return an ordered plan
(`steps`, `failure_policy`, `advisories`, `alternatives`/`reason`, and
`sequence_dispositions` for DROP) alongside the flat statement chain. On MySQL
the whole declaration is one `table` step -- indexes, comments, foreign keys
and the partition clause are inline -- and DDL autocommits, so a multi-step
chain carries the non-transactional advisories but is still executable. The
fields and the DROP ordering are described in
[Partition Documentation](../mysql_specific_features/partition.md#table-lifecycle-plans-create-and-drop).

### Partition Support

MySQL supports rich table partitioning strategies. See [Partition Documentation](../mysql_specific_features/partition.md).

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
    ],
)

create_table = CreateTableStatement(
    dialect,
    table_name="orders",
    columns=[...],
    partition_clause=partition,
)
```

### ALGORITHM Option

MySQL views support ALGORITHM to control execution:

```python
from rhosocial.activerecord.backend.expression import ViewOptions, ViewAlgorithm

create_view = CreateViewStatement(
    dialect,
    view_name="optimized_view",
    query=query,
    options=ViewOptions(algorithm=ViewAlgorithm.MERGE)
)
```

### Storage Engine

MySQL supports specifying storage engine:

```python
create_table = CreateTableStatement(
    dialect,
    table_name="users",
    columns=columns,
    dialect_options={"engine": "InnoDB"}
)
```

## Running the Example

```bash
cd python-activerecord-mysql
source .venv3.8/bin/activate
PYTHONPATH=src python docs/examples/chapter_04_ddl/ddl.py
```

The example tests:
1. Create table with constraints
2. Create table with IF NOT EXISTS
3. Alter table - add column
4. Alter table - drop column
5. Drop table with IF EXISTS
6. Introspection to verify schema changes

> **Note**: MySQL has different ALTER TABLE support than SQLite. For full MySQL DDL capabilities, refer to [MySQL 9.6 Documentation](https://dev.mysql.com/doc/refman/9.6/en/sql-statements.html).