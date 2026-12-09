# MySQL Partitioning

MySQL supports table partitioning to improve management and query performance for large tables.

## Partitioning Strategies

| Strategy | Expression Class | Description |
|----------|-----------------|-------------|
| RANGE | `MySQLPartitionByRange` | Range-based partitioning, e.g. `PARTITION BY RANGE (id)` |
| RANGE COLUMNS | `MySQLPartitionByRangeColumns` | Multi-column range partitioning |
| LIST | `MySQLPartitionByList` | Value list partitioning |
| LIST COLUMNS | `MySQLPartitionByListColumns` | Multi-column value list partitioning |
| HASH | `MySQLPartitionByHash` | Hash partitioning, supports LINEAR |
| KEY | `MySQLPartitionByKey` | Like HASH, uses MySQL built-in hash function |

### Creating a Partitioned Table

```python
from rhosocial.activerecord.backend.expression.statements import PartitionDefinitionExpression
from rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition import (
    MySQLPartitionByRange, MySQLPartitionValue, MySQLPartitionMaxValue,
)

partition_by = MySQLPartitionByRange(
    dialect,
    keys=["created_at"],
    partitions=[
        PartitionDefinitionExpression(dialect, "p_old", less_than=[MySQLPartitionValue(dialect, "2024-01-01")]),
        PartitionDefinitionExpression(dialect, "p_current", less_than=[MySQLPartitionMaxValue(dialect)]),
    ]
)
# sql: 'PARTITION BY RANGE (created_at) (PARTITION p_old VALUES LESS THAN ("2024-01-01"), PARTITION p_current VALUES LESS THAN MAXVALUE)'
```

## Partition Lifecycle Management

### ADD PARTITION

```python
add_part = MySQLAddPartitionExpression(
    dialect, table="orders",
    partitions=[PartitionDefinitionExpression(dialect, "p_new", less_than=[MySQLPartitionValue(dialect, "2025-01-01")])],
)
```

### DROP PARTITION

```python
drop_part = MySQLDropPartitionExpression(dialect, table="orders", partitions=["p_old"])
```

### EXCHANGE PARTITION

```python
exchange = MySQLExchangePartitionExpression(
    dialect, table="orders", partition="p_current",
    exchange_table="orders_staging", with_validation=True,
)
```

## Partition Capabilities: Suggestions and Introspection

MySQL does not ship a separate partition-maintenance helper.  Partition DDL is
offered through the backend's **partition-suggestion** protocol, and the
catalogue side through the engine's own **partition introspection** family.
Together they are the single source for how this backend handles partitions.

A caller describes the target layout in one `PartitionRequest` -- a frozen value
with named fields such as `table`, `keys`, `definitions`, `names`, `source`,
`target`, `cutoff`, `count` and `mode`.  The `PartitionRequest.for_<verb>()`
constructors fill the fields a lifecycle verb needs, and the dialect turns that
request into real MySQL statement chains.  Every closed vocabulary the request and
the answers speak is a core enum: `strategy` is a `PartitionStrategy`, `mode` a
`PartitionMode`, `requested` (the properties to be reported) a tuple of
`PartitionProperty`, and a refusal's `alternatives` a tuple of
`PartitionFallback` -- mechanism kinds, not SQL text.  The members are
`str`-Enums, so a caller that still writes the historical word keeps working.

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

Each suggestion is a frozen value whose `operations` is one of three things: a
tuple of real MySQL expression nodes the dialect can render and the caller can
execute, `False` when this backend has no such mechanism for the
strategy/request, or `None` when nothing needs doing.  The eight methods cover
`build`, `add`,
`drop`, `retention`, `split`, `merge`, `table_alter` and `table_drop`; the dialect
formatter owns the exact SQL spelling.  For RANGE retention, a partition whose
upper bound is less than or equal to the cutoff is considered old, and the last
partition of a table is never dropped.

The catalogue side is answered by introspection:

```python
if dialect.supports_partition_metadata_introspection():
    state = backend.introspector.get_partition_state("orders")
    if state.scheme is None:
        print("not partitioned")
    for bound in state.bounds:
        print(bound.name, bound.upper, bound.is_maxvalue)
```

`get_partition_state()` returns core's neutral `PartitionState`: `scheme is
None` means the table is not partitioned, `upper` carries
`PARTITION_DESCRIPTION`, `MAXVALUE` sets `is_maxvalue`, and per-partition
`row_count` / `size_bytes` are filled only when `include_stats=True`.  The
probe above is core's, and it is the only one for the partition family here;
see [Database Introspection](introspection.md) for the full probe table.

## Table Lifecycle Plans: CREATE and DROP

`suggest_create_table(CreateTableRequest(...))` and
`suggest_drop_table(DropTableRequest(...))` answer with an ordered plan, not
only a flat statement list. Every field a caller reads:

| Field | Meaning |
|-------|---------|
| `steps` | Ordered `TableStep`s. Each carries a `role` (`TableStepRole`), an optional `statement` (a real expression, or `None` when the consumer materialises that role) and an optional `target` naming the object it addresses |
| `failure_policy` | `atomic` only where DDL joins the surrounding transaction; `stop_and_report` for a multi-step chain that cannot roll back; `single_statement` for a one-step answer |
| `advisories` | `non_transactional_chain`, `external_interference`, `no_success_guarantee`. Warnings only: the chain is still returned and still executable |
| `alternatives` / `reason` | What to take instead when the answer is refused or limited |
| `sequence_dispositions` | Per named sequence: `dropped_with_table`, `kept` or `external_owner` |
| `transactional_ddl` | MySQL's answer is always `False`: DDL commits implicitly |

MySQL inlines indexes, comments, foreign keys and the partition clause in
CREATE TABLE, so a declaration is one `table` step. There is no
`partition_child` step (the clause travels with the table), and no `index`,
`comment` or `constraint` step either: foreign keys are last *inside* the
statement, not after it. A bare table reference keeps the historical answer:
`steps` is empty and the flat `statements` chain is the whole answer; `inline`
is the stronger claim that the plan is exactly one `table` step.
`generated_key_object` only appears when a sequence must exist before the
table; an `AUTO_INCREMENT` key needs no pre-step, and MySQL has no
sequence-backed column mechanism at all -- asking for one is refused in the
generated-key answer with `auto_increment` as the alternative.

DROP TABLE is the reverse order: each `dependent_constraint` step (an
`ALTER TABLE ... DROP CONSTRAINT` for one inbound foreign key, when the dialect
can render it), then `table`. MySQL has no standalone SEQUENCE object, so a
sequence never becomes a step: `sequence_dispositions` reports it instead --
`kept` for one the caller says the table owns, `external_owner` for one owned
elsewhere -- and the caller drops it separately.

Because DDL autocommits, a multi-step chain is `stop_and_report` with all three
advisories: run it, but know that a later failure leaves the earlier steps
applied. An advisory never removes the chain.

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
# [roles] dependent_constraint, table
# [policy] stop_and_report; advisories include NON_TRANSACTIONAL_CHAIN
# [dispositions] orders_id_seq: kept, orders_audit_seq: external_owner
```

## Subpartitioning

MySQL supports subpartitioning only with `HASH` and `KEY` (and their `LINEAR`
variants).  `SUBPARTITION BY RANGE` or `LIST` raises `UnsupportedFeatureError`
instead of being silently downgraded.

The `build` suggestion accepts the subpartition declaration as
`request.subpartition` -- a `PartitionSubpartition` carrying `strategy`, `keys`,
`count` and `definitions`.  When one is declared, `suggest_partition_build`
appends a real `MySQLSubpartitionClause` to the parent RANGE/LIST clause, so the
rendered CREATE TABLE carries `SUBPARTITION BY ...` between the parent clause and
the partition definitions:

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

The same contract as everywhere else applies: only a RANGE/LIST parent on a server
where `supports_subpartitioning()` is `True` can carry the clause, and every
other case is an explicit `False` whose `reason` names what is wrong -- a parent
that is not RANGE/LIST, a subpartition strategy that is not HASH/KEY, a missing
subpartition key, a non-positive count, or a declaration this server cannot spell.
`PartitionSubpartition.definitions` (explicit subpartition names) is refused for
the same reason: MySQL spells explicit subpartitions per parent partition.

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

A partition definition may carry explicit `subpartition_definitions`; those
names override the template for that parent partition.

## Dialect Feature Detection

```python
if dialect.supports_table_partitioning():
    pass
if dialect.supports_exchange_partition():
    pass
```
