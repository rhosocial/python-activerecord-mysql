"""MySQL partition expression construction and safety tests."""

from decimal import Decimal

import pytest

from rhosocial.activerecord.backend.expression.statements import (
    PartitionDefinitionExpression,
    SubpartitionDefinitionExpression,
    PartitionOptionsExpression,
)
from rhosocial.activerecord.backend.expression import Column
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect
from rhosocial.activerecord.backend.impl.mysql.expression import (
    MySQLAddPartitionExpression,
    MySQLAddPartitionHelper,
    MySQLAddSubpartitionHelper,
    MySQLCoalescePartitionExpression,
    MySQLCoalescePartitionHelper,
    MySQLDropOldestPartitionHelper,
    MySQLDropPartitionExpression,
    MySQLExchangePartitionExpression,
    MySQLGetPartitionsExpression,
    MySQLRemovePartitioningExpression,
    MySQLAnalyzePartitionExpression,
    MySQLCheckPartitionExpression,
    MySQLOptimizePartitionExpression,
    MySQLRebuildPartitionExpression,
    MySQLReorganizePartitionHelper,
    MySQLRepairPartitionExpression,
    MySQLPartitionByHash,
    MySQLPartitionByKey,
    MySQLPartitionByList,
    MySQLPartitionByListColumns,
    MySQLPartitionByRange,
    MySQLPartitionByRangeColumns,
    MySQLPartitionMaxValue,
    MySQLPartitionValue,
    MySQLSubpartitionStrategy,
    MySQLSubpartitionClause,
    MySQLTruncatePartitionExpression,
)
from rhosocial.activerecord.backend.expression.objects import Table

@pytest.fixture
def dialect():
    """Create a MySQL dialect for expression tests."""
    return MySQLDialect()


def _partition_value(dialect, value):
    return MySQLPartitionValue(dialect, value)


def test_partition_capabilities_and_direct_drop_expression(dialect):
    assert dialect.supports_add_partition() is True
    assert dialect.supports_drop_partition() is True
    expression = MySQLDropPartitionExpression(dialect, Table(dialect, "events"), ["p0"])
    assert isinstance(expression, MySQLDropPartitionExpression)
    assert "DROP PARTITION" in expression.to_sql()[0]


def test_partition_by_range_expression(dialect):
    """PARTITION BY RANGE should format expression keys and bounds."""
    expr = MySQLPartitionByRange(
        dialect=dialect,
        keys=[Column(dialect, "created_year")],
        partitions=[
            PartitionDefinitionExpression(dialect, 
                name="p2026",
                less_than=[_partition_value(dialect, 2027)],
            )
        ],
    )

    sql, params = expr.to_sql()

    assert "PARTITION BY RANGE" in sql
    assert "created_year" in sql
    assert "PARTITION" in sql
    assert "p2026" in sql
    assert "VALUES LESS THAN (2027)" in sql
    assert params == ()


@pytest.mark.parametrize(
    "expr_factory, expected",
    [
        (
            lambda dialect: MySQLPartitionByList(
                dialect=dialect,
                keys=[Column(dialect, "tenant_id")],
                partitions=[
                    PartitionDefinitionExpression(dialect, 
                        name="p_tenant_10_20",
                        in_values=[_partition_value(dialect, 10), _partition_value(dialect, 20)],
                    )
                ],
            ),
            "PARTITION BY LIST",
        ),
        (
            lambda dialect: MySQLPartitionByListColumns(
                dialect=dialect,
                keys=[Column(dialect, "status")],
                partitions=[
                    PartitionDefinitionExpression(dialect, 
                        name="p_active",
                        in_values=[_partition_value(dialect, "active"), _partition_value(dialect, "pending")],
                    )
                ],
            ),
            "PARTITION BY LIST COLUMNS",
        ),
    ],
)
def test_values_in_partition_definitions(dialect, expr_factory, expected):
    """LIST and LIST COLUMNS should render VALUES IN definitions."""
    sql, params = expr_factory(dialect).to_sql()

    assert expected in sql
    assert "VALUES IN" in sql
    assert "p_" in sql
    assert params == ()


def test_hash_and_key_partition_counts(dialect):
    """HASH and KEY partition expressions should support PARTITIONS count."""
    hash_sql, hash_params = MySQLPartitionByHash(
        dialect=dialect,
        keys=[Column(dialect, "id")],
        partitions_count=4,
    ).to_sql()
    key_sql, key_params = MySQLPartitionByKey(
        dialect=dialect,
        keys=[Column(dialect, "id")],
        partitions_count=4,
    ).to_sql()

    assert "PARTITION BY HASH" in hash_sql
    assert "PARTITIONS 4" in hash_sql
    assert hash_params == ()
    assert "PARTITION BY KEY" in key_sql
    assert "PARTITIONS 4" in key_sql
    assert key_params == ()


def test_linear_hash_and_key_partition_counts(dialect):
    """LINEAR HASH and LINEAR KEY should be expressible."""
    hash_sql, _ = MySQLPartitionByHash(
        dialect=dialect,
        keys=[Column(dialect, "id")],
        partitions_count=4,
        linear=True,
    ).to_sql()
    key_sql, _ = MySQLPartitionByKey(
        dialect=dialect,
        keys=[Column(dialect, "id")],
        partitions_count=4,
        linear=True,
    ).to_sql()

    assert "PARTITION BY LINEAR HASH" in hash_sql
    assert "PARTITION BY LINEAR KEY" in key_sql


def test_multiple_partition_maintenance_statements(dialect):
    """ADD, DROP, and TRUNCATE should format multiple partitions."""
    partitions = [
        PartitionDefinitionExpression(dialect, name="p2026_03", less_than=[_partition_value(dialect, "2026-04-01")]),
        PartitionDefinitionExpression(dialect, name="p2026_04", less_than=[_partition_value(dialect, "2026-05-01")]),
    ]

    add_sql, add_params = MySQLAddPartitionExpression(dialect, Table(dialect, "events"), partitions).to_sql()
    drop_sql, drop_params = MySQLDropPartitionExpression(dialect, Table(dialect, "events"), ["p2026_03", "p2026_04"]).to_sql()
    truncate_sql, truncate_params = MySQLTruncatePartitionExpression(
        dialect,
        Table(dialect, "events"),
        ["p2026_03", "p2026_04"],
    ).to_sql()

    assert "ADD PARTITION" in add_sql
    assert "p2026_03" in add_sql and "p2026_04" in add_sql
    assert add_params == ()
    assert "DROP PARTITION" in drop_sql
    assert "p2026_03" in drop_sql and "p2026_04" in drop_sql
    assert drop_params == ()
    assert "TRUNCATE PARTITION" in truncate_sql
    assert "p2026_03" in truncate_sql and "p2026_04" in truncate_sql
    assert truncate_params == ()


def test_exchange_partition_without_validation(dialect):
    """EXCHANGE PARTITION should support WITHOUT VALIDATION."""
    sql, params = MySQLExchangePartitionExpression(
        dialect,
        Table(dialect, "events"),
        "p2026",
        Table(dialect, "events_archive"),
        without_validation=True,
    ).to_sql()

    assert "EXCHANGE PARTITION" in sql
    assert "WITHOUT VALIDATION" in sql
    assert params == ()


def test_exchange_partition_with_validation():
    """EXCHANGE PARTITION should support the explicit WITH VALIDATION spelling."""
    adapted = MySQLDialect(version=(8, 0, 0))
    sql, params = MySQLExchangePartitionExpression(
        adapted,
        Table(adapted, "events"),
        "p2026",
        Table(adapted, "events_archive"),
        with_validation=True,
    ).to_sql()

    assert "EXCHANGE PARTITION" in sql
    assert "WITH VALIDATION" in sql
    assert "WITHOUT VALIDATION" not in sql
    assert params == ()


def test_exchange_partition_unspecified_omits_validation_clause(dialect):
    """With neither spelling set the clause is left out (server default)."""
    sql, params = MySQLExchangePartitionExpression(
        dialect,
        Table(dialect, "events"),
        "p2026",
        Table(dialect, "events_archive"),
    ).to_sql()

    assert "EXCHANGE PARTITION" in sql
    assert "WITH VALIDATION" not in sql
    assert "WITHOUT VALIDATION" not in sql
    assert params == ()


def test_exchange_partition_validation_spellings_are_mutually_exclusive(dialect):
    with pytest.raises(ValueError, match="mutually exclusive"):
        MySQLExchangePartitionExpression(
            dialect,
            Table(dialect, "events"),
            "p2026",
            Table(dialect, "events_archive"),
            with_validation=True,
            without_validation=True,
        )


def test_partition_definition_rejects_invalid_value_mode_combinations(dialect):
    """Partition definitions require exactly one value mode."""
    with pytest.raises(ValueError, match="mutually exclusive"):
        PartitionDefinitionExpression(dialect, 
            name="p_bad",
            less_than=[_partition_value(dialect, 10)],
            in_values=[_partition_value(dialect, 1)],
        )

    with pytest.raises(ValueError, match="requires less_than or in_values"):
        dialect.format_partition_definition_expression(PartitionDefinitionExpression(dialect, name="p_bad"))


def test_partition_value_rejects_unsafe_or_invalid_values(dialect):
    """Partition values should reject invalid types and non-finite numbers."""
    with pytest.raises(TypeError, match="must not be bool"):
        MySQLPartitionValue(dialect, True).to_sql()

    with pytest.raises(ValueError, match="float must be finite"):
        MySQLPartitionValue(dialect, float("inf"))

    with pytest.raises(ValueError, match="Decimal must be finite"):
        MySQLPartitionValue(dialect, Decimal("NaN")).to_sql()

    with pytest.raises(TypeError, match="partition value must be"):
        MySQLPartitionValue(dialect, object())


def test_partition_value_escapes_string_literals(dialect):
    """String boundary values should be escaped as SQL literals."""
    sql, params = MySQLPartitionValue(dialect, "x'); DROP TABLE users; --").to_sql()

    assert "DROP TABLE" in sql
    assert "''" in sql
    assert params == ()


def test_maxvalue_uses_capability(dialect):
    """MAXVALUE should format through the partition value formatter."""
    sql, params = MySQLPartitionMaxValue(dialect).to_sql()

    assert sql == "MAXVALUE"
    assert params == ()


def test_partition_definition_options_are_formatted(dialect):
    """Supported partition definition options should render explicitly."""
    definition = PartitionDefinitionExpression(dialect, 
        name="p2026",
        less_than=[_partition_value(dialect, "2027-01-01")],
        options=PartitionOptionsExpression(
            dialect,
            {
                "engine": "InnoDB",
                "comment": "tenant's partition",
                "max_rows": 1000,
                "tablespace": "ts_hot",
            },
        ),
    )

    sql, params = dialect.format_partition_definition_expression(definition)

    assert "ENGINE" in sql and "InnoDB" in sql
    assert "COMMENT" in sql and "tenant''s partition" in sql
    assert "MAX_ROWS 1000" in sql
    assert "TABLESPACE" in sql and "ts_hot" in sql
    assert params == ()


def test_partition_definition_options_reject_invalid_options(dialect):
    """Unsupported or invalid partition options should fail clearly."""
    with pytest.raises(TypeError, match="engine option must be a non-empty string"):
        dialect.format_partition_options_expression(PartitionOptionsExpression(dialect, {"engine": ""}))

    with pytest.raises(TypeError, match="max_rows option"):
        dialect.format_partition_options_expression(PartitionOptionsExpression(dialect, {"max_rows": -1}))

def test_extended_partition_maintenance_expressions(dialect):
    """MySQL maintenance expressions should delegate to public formatters."""
    cases = [
        (MySQLRemovePartitioningExpression(dialect, Table(dialect, "events")), "REMOVE PARTITIONING"),
        (MySQLCoalescePartitionExpression(dialect, Table(dialect, "events"), 2), "COALESCE PARTITION 2"),
        (MySQLAnalyzePartitionExpression(dialect, Table(dialect, "events"), ["p0", "p1"]), "ANALYZE PARTITION"),
        (MySQLCheckPartitionExpression(dialect, Table(dialect, "events"), ["p0", "p1"]), "CHECK PARTITION"),
        (MySQLOptimizePartitionExpression(dialect, Table(dialect, "events"), ["p0", "p1"]), "OPTIMIZE PARTITION"),
        (MySQLRebuildPartitionExpression(dialect, Table(dialect, "events"), ["p0", "p1"]), "REBUILD PARTITION"),
        (MySQLRepairPartitionExpression(dialect, Table(dialect, "events"), ["p0", "p1"]), "REPAIR PARTITION"),
    ]

    for expr, expected in cases:
        sql, params = expr.to_sql()
        assert expected in sql
    assert params == ()


def test_partition_value_finite_float(dialect):
    """Partition values with finite float should work correctly."""
    sql, params = MySQLPartitionValue(dialect, 3.14).to_sql()
    assert "3.14" in sql
    assert params == ()


def test_partition_value_finite_decimal(dialect):
    """Partition values with finite Decimal should work correctly."""
    sql, params = MySQLPartitionValue(dialect, Decimal("10.5")).to_sql()
    assert "10.5" in sql
    assert params == ()


def test_partition_by_list_columns_multi_column_row_tuples(dialect):
    """Multi-column LIST COLUMNS should render row tuples correctly."""
    expr = MySQLPartitionByListColumns(
        dialect=dialect,
        keys=[Column(dialect, "col_a"), Column(dialect, "col_b")],
        partitions=[
            PartitionDefinitionExpression(dialect, 
                name="p1",
                in_values=[
                    [_partition_value(dialect, 1), _partition_value(dialect, "a")],
                    [_partition_value(dialect, 2), _partition_value(dialect, "b")],
                ],
            ),
        ],
    )

    sql, params = expr.to_sql()

    assert "PARTITION BY LIST COLUMNS" in sql
    assert "`col_a`" in sql
    assert "VALUES IN" in sql
    assert "(1, 'a')" in sql or "(1,`a`)" in sql
    assert params == ()


def test_columns_clauses_render_multi_column_key_lists(dialect):
    """RANGE COLUMNS / LIST COLUMNS render their key list comma-separated."""
    range_sql, range_params = MySQLPartitionByRangeColumns(
        dialect=dialect,
        keys=[Column(dialect, "created_year"), Column(dialect, "created_month")],
        partitions=[
            PartitionDefinitionExpression(
                dialect,
                name="p2026",
                less_than=[
                    _partition_value(dialect, 2026),
                    _partition_value(dialect, 6),
                ],
            ),
        ],
    ).to_sql()
    assert "PARTITION BY RANGE COLUMNS (`created_year`, `created_month`)" in range_sql
    assert range_params == ()

    list_sql, list_params = MySQLPartitionByListColumns(
        dialect=dialect,
        keys=[Column(dialect, "region"), Column(dialect, "status")],
        partitions=[
            PartitionDefinitionExpression(
                dialect,
                name="p_active",
                in_values=[
                    [_partition_value(dialect, "us"), _partition_value(dialect, "active")],
                    [_partition_value(dialect, "eu"), _partition_value(dialect, "pending")],
                ],
            ),
        ],
    ).to_sql()
    assert "PARTITION BY LIST COLUMNS (`region`, `status`)" in list_sql
    assert "('us', 'active')" in list_sql or "('us','active')" in list_sql
    assert list_params == ()


def test_extended_partition_maintenance_rejects_invalid_arguments(dialect):
    """Maintenance expressions should reject invalid counts and empty lists."""
    with pytest.raises(ValueError, match="positive integer"):
        MySQLCoalescePartitionExpression(dialect, Table(dialect, "events"), 0)

    with pytest.raises(ValueError, match="partitions must not be empty"):
        MySQLAnalyzePartitionExpression(dialect, Table(dialect, "events"), []).to_sql()


# --- Subpartition expression tests ---


def test_subpartition_by_hash_with_expression(dialect):
    """SUBPARTITION BY HASH with expression should produce correct SQL."""
    expr = MySQLPartitionByRange(
        dialect=dialect,
        keys=[Column(dialect, "created_at")],
        partitions=[
            PartitionDefinitionExpression(dialect, "p0", less_than=[_partition_value(dialect, "2026-01-01")]),
            PartitionDefinitionExpression(dialect, "p1", less_than=[_partition_value(dialect, "2027-01-01")]),
        ],
        subpartition_by=MySQLSubpartitionClause(
            dialect=dialect,
            strategy=MySQLSubpartitionStrategy.HASH,
            expression=Column(dialect, "id"),
            count=4,
        ),
    )

    sql, params = expr.to_sql()

    assert "PARTITION BY RANGE" in sql
    assert "SUBPARTITION BY HASH" in sql
    assert "`id`" in sql
    assert "SUBPARTITIONS 4" in sql
    assert "PARTITION" in sql
    assert params == ()


def test_subpartition_by_key_requires_columns(dialect):
    """SUBPARTITION BY KEY has no default column, so omitting it is refused."""
    with pytest.raises(ValueError, match="requires an expression"):
        MySQLSubpartitionClause(
            dialect=dialect,
            strategy=MySQLSubpartitionStrategy.KEY,
            count=4,
        )


def test_subpartition_by_key_with_explicit_columns(dialect):
    """SUBPARTITION BY KEY renders the required column list."""
    sub = MySQLSubpartitionClause(
        dialect=dialect,
        strategy=MySQLSubpartitionStrategy.KEY,
        expression=Column(dialect, "id"),
        count=4,
    )

    sql, params = sub.to_sql()

    assert "SUBPARTITION BY KEY (`id`)" in sql
    assert "SUBPARTITIONS 4" in sql
    assert params == ()


def test_subpartition_by_linear_hash(dialect):
    """SUBPARTITION BY LINEAR HASH should produce correct SQL."""
    sub = MySQLSubpartitionClause(
        dialect=dialect,
        strategy=MySQLSubpartitionStrategy.LINEAR_HASH,
        expression=Column(dialect, "id"),
        count=2,
    )

    sql, params = dialect.format_mysql_subpartition_clause(sub)

    assert "SUBPARTITION BY LINEAR HASH" in sql
    assert "`id`" in sql
    assert "SUBPARTITIONS 2" in sql
    assert params == ()


def test_subpartition_by_linear_key(dialect):
    """SUBPARTITION BY LINEAR KEY should produce correct SQL."""
    sub = MySQLSubpartitionClause(
        dialect=dialect,
        strategy=MySQLSubpartitionStrategy.LINEAR_KEY,
        expression=Column(dialect, "id"),
        count=4,
    )

    sql, params = dialect.format_mysql_subpartition_clause(sub)

    assert "SUBPARTITION BY LINEAR KEY" in sql
    assert "`id`" in sql
    assert "SUBPARTITIONS 4" in sql
    assert params == ()


def test_subpartition_with_explicit_definitions(dialect):
    """Explicit subpartition definitions within a RANGE partition should format correctly."""
    definition = PartitionDefinitionExpression(dialect, 
        name="p0",
        less_than=[_partition_value(dialect, "2026-01-01")],
        subpartitions=[
            SubpartitionDefinitionExpression(dialect, name="sp0"),
            SubpartitionDefinitionExpression(dialect, name="sp1"),
        ],
    )

    sql, params = dialect.format_partition_definition_expression(definition)

    assert "`p0`" in sql
    assert "`sp0`" in sql
    assert "`sp1`" in sql
    assert params == ()


def test_subpartition_definition_rejects_empty_name(dialect):
    """Subpartition definition should reject empty names at construction."""
    with pytest.raises(ValueError, match="non-empty string"):
        SubpartitionDefinitionExpression(dialect, name="")


def test_subpartition_clause_accepts_strategy_word(dialect):
    """The word the artifact carries is a valid entry, and storage is the member.

    The constructor used to refuse the plain word outright, which made the
    serialized form of its own parameter unreadable (§10: the entry accepts
    the member or the word it spells, and stores the member).
    """
    clause = MySQLSubpartitionClause(
        dialect, strategy="HASH", expression=Column(dialect, "id")
    )  # type: ignore[arg-type]
    assert clause.strategy is MySQLSubpartitionStrategy.HASH


def test_subpartition_clause_rejects_unknown_strategy_word(dialect):
    """A word the vocabulary does not name is refused, naming the word."""
    with pytest.raises(ValueError, match="INVALID"):
        MySQLSubpartitionClause(dialect, strategy="INVALID")  # type: ignore[arg-type]


def test_subpartition_clause_rejects_invalid_count(dialect):
    """Subpartition clause should reject non-positive count."""
    with pytest.raises(ValueError, match="positive integer"):
        MySQLSubpartitionClause(
            dialect=dialect,
            strategy=MySQLSubpartitionStrategy.HASH,
            expression=Column(dialect, "id"),
            count=0,
        )


def test_subpartition_preserves_partition_options_on_subpartition_definitions(dialect):
    """A subpartition node carrying storage options still renders them."""
    sub_def = PartitionDefinitionExpression(
        dialect,
        name="sp_active",
        options=PartitionOptionsExpression(
            dialect, {"engine": "InnoDB", "comment": "active subpartition"}
        ),
    )

    sql, params = dialect.format_subpartition_definition_expression(sub_def)

    assert "`sp_active`" in sql
    assert "ENGINE" in sql
    assert "InnoDB" in sql
    assert params == ()


def test_get_partitions_expression_contains_select_and_from(dialect):
    """GetPartitionsExpression should build a SELECT query against information_schema.PARTITIONS."""
    expr = MySQLGetPartitionsExpression(dialect, "my_table")

    sql, params = expr.to_sql()

    assert sql.startswith("SELECT") or "SELECT" in sql.upper()
    assert "information_schema" in sql or "PARTITIONS" in sql
    assert "TABLE_NAME" in sql
    assert "PARTITION_NAME" in sql
    assert params == ("my_table",)


def test_get_partitions_expression_rejects_empty_table_name(dialect):
    """GetPartitionsExpression should reject empty table names."""
    with pytest.raises(ValueError, match="must not be empty"):
        MySQLGetPartitionsExpression(dialect, "")
    with pytest.raises(ValueError, match="must not be empty"):
        MySQLGetPartitionsExpression(dialect, "  ")


def test_add_partition_helper_generates_sql(dialect):
    """AddPartitionHelper should generate ADD PARTITION SQL."""
    expr = MySQLAddPartitionHelper(dialect, Table(dialect, "orders"), partition_values=[2020, 2021])

    sql, params = expr.to_sql()

    assert "ALTER TABLE" in sql
    assert "ADD PARTITION" in sql
    assert "orders" in sql
    assert "p2020" in sql
    assert "p2021" in sql
    assert params == ()


def test_add_partition_helper_rejects_empty_values(dialect):
    """AddPartitionHelper should reject empty partition_values."""
    with pytest.raises(ValueError, match="must not be empty"):
        MySQLAddPartitionHelper(dialect, Table(dialect, "orders"), partition_values=[])


def test_coalesce_partition_helper_generates_sql(dialect):
    """CoalescePartitionHelper should generate COALESCE PARTITION SQL."""
    expr = MySQLCoalescePartitionHelper(dialect, Table(dialect, "orders"), target_count=4, current_count=6)

    sql, params = expr.to_sql()

    assert "ALTER TABLE" in sql
    assert "COALESCE PARTITION" in sql
    assert "2" in sql
    assert params == ()


def test_coalesce_partition_helper_rejects_invalid_target(dialect):
    """CoalescePartitionHelper should reject target_count >= current_count."""
    with pytest.raises(ValueError, match="must be less than"):
        MySQLCoalescePartitionHelper(dialect, Table(dialect, "orders"), target_count=6, current_count=6).to_sql()

    with pytest.raises(ValueError, match="must be less than"):
        MySQLCoalescePartitionHelper(dialect, Table(dialect, "orders"), target_count=7, current_count=6).to_sql()


def test_coalesce_partition_helper_rejects_non_positive_target(dialect):
    """CoalescePartitionHelper should reject non-positive target_count."""
    with pytest.raises(ValueError, match="must be positive"):
        MySQLCoalescePartitionHelper(dialect, Table(dialect, "orders"), target_count=0, current_count=6)


def test_drop_oldest_partition_helper_generates_sql(dialect):
    """DropOldestPartitionHelper should drop the lexicographically first partition."""
    expr = MySQLDropOldestPartitionHelper(
        dialect, Table(dialect, "orders"), partition_names=["p2020", "p2019", "p2021"]
    )

    sql, params = expr.to_sql()

    assert "ALTER TABLE" in sql
    assert "DROP PARTITION" in sql
    assert "p2019" in sql
    assert params == ()


def test_drop_oldest_partition_helper_rejects_empty_names(dialect):
    """DropOldestPartitionHelper should reject empty partition_names."""
    with pytest.raises(ValueError, match="must not be empty"):
        MySQLDropOldestPartitionHelper(dialect, Table(dialect, "orders"), partition_names=[])


def test_reorganize_partition_helper_generates_sql(dialect):
    """ReorganizePartitionHelper should generate REORGANIZE PARTITION SQL."""
    new_partitions = [
        PartitionDefinitionExpression(dialect, name="p2020a", less_than=[MySQLPartitionValue(dialect, 2021)]),
        PartitionDefinitionExpression(dialect, name="p2020b", less_than=[MySQLPartitionValue(dialect, 2022)]),
    ]
    expr = MySQLReorganizePartitionHelper(dialect, Table(dialect, "orders"), "p2020", into=new_partitions)

    sql, params = expr.to_sql()

    assert "ALTER TABLE" in sql
    assert "REORGANIZE PARTITION" in sql
    assert "p2020" in sql
    assert params == ()


def test_add_subpartition_helper_generates_sql(dialect):
    """AddSubpartitionHelper should generate ADD PARTITION with subpartition definitions."""
    expr = MySQLAddSubpartitionHelper(
        dialect, Table(dialect, "orders"), "p2025",
        less_than=[2026],
        subpartition_names=["sp0", "sp1"],
    )

    sql, params = expr.to_sql()

    assert "ALTER TABLE" in sql
    assert "ADD PARTITION" in sql
    assert "p2025" in sql
    assert "`sp0`" in sql
    assert "`sp1`" in sql
    assert params == ()


def test_subpartition_clause_to_sql(dialect):
    """SubpartitionClause.to_sql() should produce correct SQL directly."""
    from rhosocial.activerecord.backend.impl.mysql.expression import MySQLSubpartitionClause, MySQLSubpartitionStrategy
    sub = MySQLSubpartitionClause(
        dialect,
        strategy=MySQLSubpartitionStrategy.HASH,
        expression=Column(dialect, "id"),
        count=4,
    )
    sql, params = sub.to_sql()
    assert "SUBPARTITION BY HASH" in sql
    assert "`id`" in sql
    assert params == ()


def test_partition_value_with_date(dialect):
    """MySQLPartitionValue should accept datetime.date values."""
    from datetime import date
    value = MySQLPartitionValue(dialect, date(2026, 6, 1))
    sql, params = value.to_sql()
    assert "2026-06-01" in sql
    assert params == ()


def test_partition_value_with_datetime(dialect):
    """MySQLPartitionValue should accept datetime.datetime values."""
    from datetime import datetime
    value = MySQLPartitionValue(dialect, datetime(2026, 6, 1, 12, 30, 0))
    sql, params = value.to_sql()
    assert "2026-06-01" in sql
    assert params == ()


def test_partition_definition_rejects_invalid_partition_options(dialect):
    """The formatter refuses option payloads that are not an expression node."""
    with pytest.raises(TypeError, match="partition options must be a PartitionOptionsExpression"):
        dialect.format_partition_options_expression("invalid")  # type: ignore[arg-type]


def test_partition_by_range_rejects_invalid_subpartition_by(dialect):
    """RANGE partition clause should reject non-MySQLSubpartitionClause subpartition_by."""
    with pytest.raises(TypeError, match="subpartition_by must be a MySQLSubpartitionClause"):
        MySQLPartitionByRange(
            dialect, keys=[Column(dialect, "id")],
            subpartition_by="invalid",  # type: ignore[arg-type]
        )


def test_partition_by_range_columns_rejects_invalid_subpartition_by(dialect):
    """RANGE COLUMNS partition clause should reject invalid subpartition_by."""
    with pytest.raises(TypeError, match="subpartition_by must be a MySQLSubpartitionClause"):
        MySQLPartitionByRangeColumns(
            dialect, keys=[Column(dialect, "id")],
            subpartition_by="invalid",  # type: ignore[arg-type]
        )


def test_partition_by_list_rejects_invalid_subpartition_by(dialect):
    """LIST partition clause should reject non-MySQLSubpartitionClause subpartition_by."""
    with pytest.raises(TypeError, match="subpartition_by must be a MySQLSubpartitionClause"):
        MySQLPartitionByList(
            dialect, keys=[Column(dialect, "id")],
            subpartition_by="invalid",  # type: ignore[arg-type]
        )


def test_partition_by_list_columns_rejects_invalid_subpartition_by(dialect):
    """LIST COLUMNS partition clause should reject non-MySQLSubpartitionClause subpartition_by."""
    with pytest.raises(TypeError, match="subpartition_by must be a MySQLSubpartitionClause"):
        MySQLPartitionByListColumns(
            dialect, keys=[Column(dialect, "id")],
            subpartition_by="invalid",  # type: ignore[arg-type]
        )


def test_add_subpartition_helper_without_subpartitions(dialect):
    """AddSubpartitionHelper should work without subpartition_names."""
    expr = MySQLAddSubpartitionHelper(
        dialect, Table(dialect, "orders"), "p2025",
        less_than=[2026],
    )
    sql, params = expr.to_sql()
    assert "ADD PARTITION" in sql
    assert "`p2025`" in sql
    assert params == ()


def test_add_subpartition_helper_with_in_values(dialect):
    """AddSubpartitionHelper should accept in_values for LIST-based partitioning."""
    expr = MySQLAddSubpartitionHelper(
        dialect, Table(dialect, "orders"), "p_ny",
        subpartition_names=["sp_active", "sp_archived"],
        in_values=["NY"],
    )
    sql, params = expr.to_sql()
    assert "ADD PARTITION" in sql
    assert "`p_ny`" in sql
    assert params == ()


def test_partition_by_range_columns_expression(dialect):
    """PARTITION BY RANGE COLUMNS should format correctly."""
    expr = MySQLPartitionByRangeColumns(
        dialect=dialect,
        keys=[Column(dialect, "created_year"), Column(dialect, "created_month")],
        partitions=[
            PartitionDefinitionExpression(dialect, 
                name="p2026",
                less_than=[_partition_value(dialect, 2026), _partition_value(dialect, 6)],
            )
        ],
    )

    sql, params = expr.to_sql()

    assert "PARTITION BY RANGE COLUMNS" in sql
    assert "created_year" in sql
    assert "created_month" in sql
    assert "PARTITION" in sql
    assert "p2026" in sql
    assert "VALUES LESS THAN" in sql
    assert params == ()


def test_partition_by_range_columns_with_subpartition(dialect):
    """PARTITION BY RANGE COLUMNS with subpartition should format correctly."""
    from rhosocial.activerecord.backend.impl.mysql.expression import MySQLSubpartitionClause, MySQLSubpartitionStrategy
    expr = MySQLPartitionByRangeColumns(
        dialect=dialect,
        keys=[Column(dialect, "created_year")],
        partitions=[
            PartitionDefinitionExpression(dialect, 
                name="p2026",
                less_than=[_partition_value(dialect, 2026)],
            )
        ],
        subpartition_by=MySQLSubpartitionClause(
            dialect=dialect,
            strategy=MySQLSubpartitionStrategy.HASH,
            expression=Column(dialect, "id"),
            count=4,
        ),
    )

    sql, params = expr.to_sql()

    assert "PARTITION BY RANGE COLUMNS" in sql
    assert "SUBPARTITION BY HASH" in sql
    assert "`id`" in sql
    assert params == ()


def test_partition_by_list_with_subpartition(dialect):
    """PARTITION BY LIST with subpartition should format correctly."""
    from rhosocial.activerecord.backend.impl.mysql.expression import MySQLSubpartitionClause, MySQLSubpartitionStrategy
    expr = MySQLPartitionByList(
        dialect=dialect,
        keys=[Column(dialect, "status")],
        partitions=[
            PartitionDefinitionExpression(dialect, 
                name="p_active",
                in_values=[_partition_value(dialect, "active")],
            )
        ],
        subpartition_by=MySQLSubpartitionClause(
            dialect=dialect,
            strategy=MySQLSubpartitionStrategy.HASH,
            expression=Column(dialect, "id"),
            count=2,
        ),
    )

    sql, params = expr.to_sql()

    assert "PARTITION BY LIST" in sql
    assert "SUBPARTITION BY HASH" in sql
    assert "`id`" in sql
    assert params == ()


def test_partition_by_list_columns_with_subpartition(dialect):
    """PARTITION BY LIST COLUMNS with subpartition should format correctly."""
    from rhosocial.activerecord.backend.impl.mysql.expression import MySQLSubpartitionClause, MySQLSubpartitionStrategy
    expr = MySQLPartitionByListColumns(
        dialect=dialect,
        keys=[Column(dialect, "status")],
        partitions=[
            PartitionDefinitionExpression(dialect, 
                name="p_active",
                in_values=[_partition_value(dialect, "active")],
            )
        ],
        subpartition_by=MySQLSubpartitionClause(
            dialect=dialect,
            strategy=MySQLSubpartitionStrategy.HASH,
            expression=Column(dialect, "id"),
            count=2,
        ),
    )

    sql, params = expr.to_sql()

    assert "PARTITION BY LIST COLUMNS" in sql
    assert "SUBPARTITION BY HASH" in sql
    assert "`id`" in sql
    assert params == ()

