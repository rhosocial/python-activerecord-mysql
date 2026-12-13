# docs/examples/ar-migration/01_partition_build.py
"""Build-partition suggestions on MySQL (offline, no server).

The same migration intent -- "create a partitioned table" -- is rendered by the
MySQL backend for every one of its eight partition strategies. Nothing here
connects to a database: a dialect is constructed with a version, a
``PartitionRequest`` is assembled from real expression nodes, and each
suggestion's operations are printed straight from ``expr.to_sql()``.

The strategy is a ``PartitionStrategy`` member (a str-Enum, so a historical
word would also work), and a RANGE/LIST request may declare a subpartition
through ``PartitionSubpartition``.

Run from the repository root with ``PYTHONPATH=src``:

    python docs/examples/ar-migration/01_partition_build.py
"""

from rhosocial.activerecord.backend.expression import Column
from rhosocial.activerecord.backend.expression.statements import PartitionDefinitionExpression
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect
from rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition import (
    MySQLPartitionValue,
)
from rhosocial.activerecord.backend.suggestion import (
    PartitionRequest,
    PartitionStrategy,
    PartitionSubpartition,
)

DIALECT = MySQLDialect(version=(8, 0, 0))


def _range(name, bound):
    return PartitionDefinitionExpression(
        DIALECT, name=name, less_than=[MySQLPartitionValue(DIALECT, bound)]
    )


def _list(name, value):
    return PartitionDefinitionExpression(
        DIALECT, name=name, in_values=[MySQLPartitionValue(DIALECT, value)]
    )


def _show(title, suggestion):
    """Print a suggestion's operations; SQL text comes only from to_sql()."""
    print(f"\n== {title} ==")
    operations = suggestion.operations  # type: ignore[attr-defined]
    if operations is False:
        print(f"   <declined: {suggestion.reason}>")  # type: ignore[attr-defined]
        return
    if operations is None:
        print("   <no-op>")
        return
    for expr in operations:
        print("  ", expr.to_sql()[0])


def main():
    d = DIALECT
    ranges = [_range("p0", 100), _range("p1", 200)]
    lists = [_list("p0", "a"), _list("p1", "b")]

    # Value-based partitioning: keys + explicit partition definitions.
    _show(
        "RANGE",
        d.suggest_partition_build(
            PartitionRequest.for_build(
                PartitionStrategy.RANGE,
                keys=[Column(d, "id")],
                definitions=ranges,
            )
        ),
    )
    _show(
        "RANGE COLUMNS",
        d.suggest_partition_build(
            PartitionRequest.for_build(
                PartitionStrategy.RANGE_COLUMNS,
                keys=[Column(d, "created_at")],
                definitions=ranges,
            )
        ),
    )
    _show(
        "LIST",
        d.suggest_partition_build(
            PartitionRequest.for_build(
                PartitionStrategy.LIST,
                keys=[Column(d, "region")],
                definitions=lists,
            )
        ),
    )
    _show(
        "LIST COLUMNS",
        d.suggest_partition_build(
            PartitionRequest.for_build(
                PartitionStrategy.LIST_COLUMNS,
                keys=[Column(d, "region")],
                definitions=lists,
            )
        ),
    )
    # Multi-column keys render as one comma-separated list.
    _show(
        "RANGE COLUMNS (multi-column keys)",
        d.suggest_partition_build(
            PartitionRequest.for_build(
                PartitionStrategy.RANGE_COLUMNS,
                keys=[Column(d, "created_year"), Column(d, "created_month")],
                definitions=ranges,
            )
        ),
    )

    # Subpartitioning: a RANGE/LIST parent carries a SUBPARTITION BY clause.
    _show(
        "RANGE + SUBPARTITION BY HASH",
        d.suggest_partition_build(
            PartitionRequest.for_build(
                PartitionStrategy.RANGE,
                keys=[Column(d, "created_at")],
                definitions=ranges,
                subpartition=PartitionSubpartition(
                    strategy=PartitionStrategy.HASH,
                    keys=("tenant_id",),
                    count=2,
                ),
            )
        ),
    )
    _show(
        "LIST COLUMNS + SUBPARTITION BY KEY",
        d.suggest_partition_build(
            PartitionRequest.for_build(
                PartitionStrategy.LIST_COLUMNS,
                keys=[Column(d, "region")],
                definitions=lists,
                subpartition=PartitionSubpartition(
                    strategy=PartitionStrategy.KEY,
                    keys=("tenant_id",),
                ),
            )
        ),
    )

    # Algorithmic partitioning: a key expression plus a partition count.
    _show(
        "HASH",
        d.suggest_partition_build(
            PartitionRequest.for_build(
                PartitionStrategy.HASH, keys=[Column(d, "id")], count=4
            )
        ),
    )
    _show(
        "LINEAR HASH",
        d.suggest_partition_build(
            PartitionRequest.for_build(
                PartitionStrategy.LINEAR_HASH, keys=[Column(d, "id")], count=4
            )
        ),
    )
    _show(
        "KEY",
        d.suggest_partition_build(
            PartitionRequest.for_build(
                PartitionStrategy.KEY, keys=[Column(d, "id")], count=4
            )
        ),
    )
    _show(
        "LINEAR KEY",
        d.suggest_partition_build(
            PartitionRequest.for_build(
                PartitionStrategy.LINEAR_KEY, keys=[Column(d, "id")], count=4
            )
        ),
    )

    # Tri-state: an unknown strategy, a RANGE request without definitions, a
    # subpartition on a HASH parent and a sub-strategy MySQL does not offer all
    # decline with a reason naming what is wrong.
    _show(
        "declined (unknown strategy)",
        d.suggest_partition_build(
            PartitionRequest.for_build(PartitionStrategy.INTERVAL, keys=[Column(d, "id")])
        ),
    )
    _show(
        "declined (RANGE without definitions)",
        d.suggest_partition_build(
            PartitionRequest.for_build(
                PartitionStrategy.RANGE, keys=[Column(d, "id")]
            )
        ),
    )
    _show(
        "declined (subpartition on a HASH parent)",
        d.suggest_partition_build(
            PartitionRequest.for_build(
                PartitionStrategy.HASH,
                keys=[Column(d, "id")],
                count=4,
                subpartition=PartitionSubpartition(
                    strategy=PartitionStrategy.KEY,
                    keys=("tenant_id",),
                ),
            )
        ),
    )
    _show(
        "declined (SUBPARTITION BY RANGE)",
        d.suggest_partition_build(
            PartitionRequest.for_build(
                PartitionStrategy.RANGE,
                keys=[Column(d, "id")],
                definitions=ranges,
                subpartition=PartitionSubpartition(strategy=PartitionStrategy.RANGE),
            )
        ),
    )


if __name__ == "__main__":
    main()