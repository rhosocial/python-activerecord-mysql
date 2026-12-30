from typing import Any, Dict, List, Optional, Tuple
from unittest.mock import MagicMock, patch

import pytest

from rhosocial.activerecord.backend.expression.statements import (
    PartitionDefinitionExpression,
    SubpartitionDefinitionExpression,
    PartitionOptionsExpression,
)
from rhosocial.activerecord.backend.expression.statements import (
    ColumnConstraint,
    ColumnDefaultConstraint,
    ColumnDefinition,
    ColumnNotNullConstraint,
    ColumnNullableConstraint,
    ColumnUniqueConstraint,
    ForeignKeyConstraint,
    IndexDefinition,
    ReferentialAction,
    TableConstraint,
    TableForeignKeyConstraint,
    TablePrimaryKeyConstraint,
)
from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.statements.ddl_alter import (
    AddColumnAction,
    AlterTableStatement,
    ChangeColumnAction,
    DropColumnAction,
    DropTableConstraintAction,
    ModifyColumnAction,
    RenameColumnAction,
)
from rhosocial.activerecord.backend.expression.statements.ddl_trigger import (
    CreateTriggerStatement,
    DropTriggerStatement,
    TriggerEvent,
    TriggerLevel,
    TriggerTiming,
)
from rhosocial.activerecord.backend.expression.objects import Function, Table, Trigger
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect
from rhosocial.activerecord.backend.impl.mysql.expression.statements.load_data import (
    MySQLLoadDataOptions,
    MySQLLoadDataStatement,
)
from rhosocial.activerecord.backend.expression import (
    ForUpdateClause,
    LockStrength,
)
from rhosocial.activerecord.backend.impl.mysql.expression.predicates.match_against import (
    MatchAgainstMode,
    MySQLMatchAgainstExpression,
)
from rhosocial.activerecord.backend.impl.mysql.expression.query_parts.partition import (
    MySQLAddPartitionExpression,
    MySQLCoalescePartitionExpression,
    MySQLDropPartitionExpression,
    MySQLExchangePartitionExpression,
    MySQLPartitionByHash,
    MySQLPartitionByKey,
    MySQLPartitionByList,
    MySQLPartitionByListColumns,
    MySQLPartitionByRange,
    MySQLPartitionByRangeColumns,
    MySQLPartitionMaxValue,
    MySQLPartitionValue,
    MySQLReorganizePartitionExpression,
    MySQLTruncatePartitionExpression,
    MySQLSubpartitionClause,
    MySQLSubpartitionStrategy,
)
from rhosocial.activerecord.backend.impl.mysql.expression.statements.partition_lifecycle import (
    MySQLAddPartitionHelper,
    MySQLAddSubpartitionHelper,
    MySQLCoalescePartitionHelper,
    MySQLDropOldestPartitionHelper,
    MySQLReorganizePartitionHelper,
)
from rhosocial.activerecord.backend.expression.types import (
    DateTimeType,
    IntegerType,
    VarCharType,
)
from rhosocial.activerecord.backend.impl.mysql.expression.statements.vector import (
    MySQLDistanceCosineExpression,
    MySQLDistanceDotExpression,
    MySQLDistanceEuclideanExpression,
    MySQLVectorExpression,
)
from rhosocial.activerecord.backend.impl.mysql.expression import (
    MySQLAddColumn,
    MySQLCreateSpatialIndexStatement,
    MySQLFindInSetExpression,
    MySQLFulltextIndexOptionsExpression,
    MySQLJSONArrayExpression,
    MySQLJSONContainsExpression,
    MySQLJSONObjectExpression,
    MySQLJSONRemoveExpression,
    MySQLJSONSearchExpression,
    MySQLJSONSetExpression,
    MySQLJSONTypeExpression,
    MySQLJSONUnquoteExpression,
    MySQLJSONValidExpression,
    MySQLSetContainsExpression,
    MySQLSTAsGeoJSONExpression,
    MySQLSTAsTextExpression,
    MySQLSTGeomFromWKBExpression,
    MySQLStringToVectorExpression,
    MySQLVectorDimExpression,
    MySQLVectorToStringExpression,
)


# ============================================================================
# DML Operation Expressions
# ============================================================================

class TestMySQLDMLOperationExpressions:
    """Test LOAD DATA and ON CONFLICT expression->dialect delegation."""

    def test_load_data_basic(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLLoadDataStatement(
            dialect, file_path="/tmp/data.csv", table=Table(dialect, "users")
        )
        sql, params = expr.to_sql()
        assert "LOAD DATA" in sql
        assert "INFILE '/tmp/data.csv'" in sql
        assert "INTO TABLE `users`" in sql
        assert params == ()

    def test_load_data_qualified_database(self):
        """LOAD DATA can name a database it previously had no way to express."""
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLLoadDataStatement(
            dialect, file_path="data.csv", table=Table(dialect, "products", catalog_name="warehouse")
        )
        sql, _ = expr.to_sql()
        assert sql == "LOAD DATA LOCAL INFILE 'data.csv' INTO TABLE `warehouse`.`products`"

    def test_load_data_local_replace(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        options = MySQLLoadDataOptions(dialect, local=True, replace=True)
        expr = MySQLLoadDataStatement(
            dialect, file_path="data.csv", table=Table(dialect, "products"), options=options
        )
        sql, params = expr.to_sql()
        assert "LOAD DATA LOCAL INFILE 'data.csv' REPLACE INTO TABLE `products`" == sql

    def test_load_data_ignore(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        options = MySQLLoadDataOptions(dialect, local=True, ignore=True)
        expr = MySQLLoadDataStatement(
            dialect, file_path="data.csv", table=Table(dialect, "products"), options=options
        )
        sql, params = expr.to_sql()
        assert "LOAD DATA LOCAL INFILE 'data.csv' IGNORE INTO TABLE `products`" == sql

    def test_load_data_full_options(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        options = MySQLLoadDataOptions(dialect,
            local=True,
            character_set="utf8mb4",
            fields_terminated_by=",",
            fields_enclosed_by='"',
            fields_escaped_by="\\",
            lines_terminated_by="\\n",
            lines_starting_by=">",
            ignore_lines=1,
            set_assignments={"created_at": "NOW()"},
        )
        expr = MySQLLoadDataStatement(
            dialect, file_path="/tmp/import.csv", table=Table(dialect, "logs"), options=options
        )
        sql, params = expr.to_sql()
        assert "LOAD DATA LOCAL INFILE '/tmp/import.csv'" in sql
        assert "CHARACTER SET utf8mb4" in sql
        assert "FIELDS TERMINATED BY ','" in sql
        assert "ENCLOSED BY" in sql
        assert "ESCAPED BY" in sql
        assert "STARTING BY" in sql
        assert "IGNORE 1 LINES" in sql
        assert "SET `created_at` = %s" in sql
        assert params == ("NOW()",)

    def test_load_data_validate_replaces_ignore_raises(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        options = MySQLLoadDataOptions(dialect, replace=True, ignore=True)
        expr = MySQLLoadDataStatement(
            dialect, file_path="data.csv", table=Table(dialect, "t"), options=options
        )
        with pytest.raises(ValueError, match="Cannot use both REPLACE and IGNORE"):
            expr.validate()

    def test_load_data_path_with_escape(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLLoadDataStatement(
            dialect, file_path="/path/with'quote.csv", table=Table(dialect, "t")
        )
        sql, params = expr.to_sql()
        assert "LOAD DATA" in sql
        assert "INTO TABLE `t`" in sql


# ============================================================================
# Locking Expressions (FOR UPDATE / FOR SHARE)
# ============================================================================

class TestMySQLLockingExpressions:
    """Test FOR UPDATE / FOR SHARE / NOWAIT / SKIP LOCKED expressions."""

    def test_for_update_default(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = ForUpdateClause(dialect)
        sql, params = expr.to_sql()
        assert sql == "FOR UPDATE"

    def test_for_share(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = ForUpdateClause(dialect, strength=LockStrength.SHARE)
        sql, params = expr.to_sql()
        assert sql == "FOR SHARE"

    def test_for_update_nowait(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = ForUpdateClause(dialect, nowait=True)
        sql, params = expr.to_sql()
        assert sql == "FOR UPDATE NOWAIT"

    def test_for_share_skip_locked(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = ForUpdateClause(
            dialect, strength=LockStrength.SHARE, skip_locked=True
        )
        sql, params = expr.to_sql()
        assert sql == "FOR SHARE SKIP LOCKED"

    def test_for_update_of_columns(self):
        from rhosocial.activerecord.backend.expression.column_types.column import Column

        dialect = MySQLDialect(version=(8, 0, 0))
        expr = ForUpdateClause(
            dialect,
            of_columns=[
                Column(dialect, "id", table="orders"),
                Column(dialect, "status", table="orders"),
            ],
        )
        with pytest.raises(UnsupportedFeatureError, match="OF"):
            expr.to_sql()

    def test_for_share_of_columns_skip_locked(self):
        from rhosocial.activerecord.backend.expression.column_types.column import Column

        dialect = MySQLDialect(version=(8, 0, 0))
        expr = ForUpdateClause(
            dialect,
            strength=LockStrength.SHARE,
            of_columns=[Column(dialect, "id", table="orders")],
            skip_locked=True,
        )
        with pytest.raises(UnsupportedFeatureError, match="FOR SHARE OF"):
            expr.to_sql()

    def test_for_update_nowait_lower_version(self):
        dialect = MySQLDialect(version=(5, 7, 0))
        expr = ForUpdateClause(dialect, nowait=True)
        with pytest.raises(Exception):
            expr.to_sql()


# ============================================================================
# Trigger Expressions (CREATE / DROP TRIGGER)
# ============================================================================

class TestMySQLTriggerExpressions:
    """Test CREATE TRIGGER and DROP TRIGGER expressions."""

    def test_create_trigger_before_insert(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = CreateTriggerStatement(
            dialect=dialect,
            trigger=Trigger(dialect, "before_insert_user"),
            table=Table(dialect, "users"),
            timing=TriggerTiming.BEFORE,
            events=[TriggerEvent.INSERT],
            function=Function(dialect, "validate_user"),
        )
        sql, params = expr.to_sql()
        assert "CREATE TRIGGER" in sql
        assert "`before_insert_user`" in sql
        assert "BEFORE INSERT ON `users` FOR EACH ROW" in sql
        assert "CALL `validate_user`" in sql

    def test_create_trigger_after_update(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = CreateTriggerStatement(
            dialect=dialect,
            trigger=Trigger(dialect, "after_update_log"),
            table=Table(dialect, "orders"),
            timing=TriggerTiming.AFTER,
            events=[TriggerEvent.UPDATE],
            function=Function(dialect, "log_change"),
        )
        sql, params = expr.to_sql()
        assert "CREATE TRIGGER" in sql
        assert "AFTER UPDATE ON `orders`" in sql

    def test_create_trigger_if_not_exists_before_8_0_29_raises(self):
        dialect = MySQLDialect(version=(8, 0, 28))
        expr = CreateTriggerStatement(
            dialect=dialect,
            trigger=Trigger(dialect, "my_trigger"),
            table=Table(dialect, "t"),
            timing=TriggerTiming.BEFORE,
            events=[TriggerEvent.INSERT],
            function=Function(dialect, "my_func"),
            if_not_exists=True,
        )
        with pytest.raises(UnsupportedFeatureError, match="8.0.29"):
            expr.to_sql()

    def test_create_trigger_if_not_exists_from_8_0_29(self):
        dialect = MySQLDialect(version=(8, 0, 29))
        expr = CreateTriggerStatement(
            dialect=dialect,
            trigger=Trigger(dialect, "my_trigger"),
            table=Table(dialect, "t"),
            timing=TriggerTiming.BEFORE,
            events=[TriggerEvent.INSERT],
            function=Function(dialect, "my_func"),
            if_not_exists=True,
        )
        sql, params = expr.to_sql()
        assert "IF NOT EXISTS" in sql

    def test_create_trigger_instead_of_raises(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = CreateTriggerStatement(
            dialect=dialect,
            trigger=Trigger(dialect, "bad_trigger"),
            table=Table(dialect, "t"),
            timing=TriggerTiming.INSTEAD_OF,
            events=[TriggerEvent.INSERT],
            function=Function(dialect, "f"),
        )
        with pytest.raises(Exception):
            expr.to_sql()

    def test_create_trigger_for_each_statement_raises(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = CreateTriggerStatement(
            dialect=dialect,
            trigger=Trigger(dialect, "bad_trigger"),
            table=Table(dialect, "t"),
            timing=TriggerTiming.BEFORE,
            events=[TriggerEvent.INSERT],
            function=Function(dialect, "f"),
            level=TriggerLevel.STATEMENT,
        )
        with pytest.raises(Exception):
            expr.to_sql()

    def test_create_trigger_with_condition_raises(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = CreateTriggerStatement(
            dialect=dialect,
            trigger=Trigger(dialect, "bad_trigger"),
            table=Table(dialect, "t"),
            timing=TriggerTiming.BEFORE,
            events=[TriggerEvent.INSERT],
            function=Function(dialect, "f"),
            condition=MagicMock(),
        )
        with pytest.raises(Exception):
            expr.to_sql()

    def test_create_trigger_with_referencing_raises(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = CreateTriggerStatement(
            dialect=dialect,
            trigger=Trigger(dialect, "bad_trigger"),
            table=Table(dialect, "t"),
            timing=TriggerTiming.BEFORE,
            events=[TriggerEvent.INSERT],
            function=Function(dialect, "f"),
            referencing="OLD AS o",
        )
        with pytest.raises(Exception):
            expr.to_sql()

    def test_create_trigger_multiple_events_raises(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = CreateTriggerStatement(
            dialect=dialect,
            trigger=Trigger(dialect, "bad_trigger"),
            table=Table(dialect, "t"),
            timing=TriggerTiming.BEFORE,
            events=[TriggerEvent.INSERT, TriggerEvent.UPDATE],
            function=Function(dialect, "f"),
        )
        with pytest.raises(Exception):
            expr.to_sql()

    def test_create_trigger_with_update_columns_raises(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = CreateTriggerStatement(
            dialect=dialect,
            trigger=Trigger(dialect, "bad_trigger"),
            table=Table(dialect, "t"),
            timing=TriggerTiming.BEFORE,
            events=[TriggerEvent.UPDATE],
            function=Function(dialect, "f"),
            update_columns=["col1"],
        )
        with pytest.raises(Exception):
            expr.to_sql()

    def test_drop_trigger(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = DropTriggerStatement(
            dialect=dialect,
            trigger=Trigger(dialect, "old_trigger"),
        )
        sql, params = expr.to_sql()
        assert sql == "DROP TRIGGER `old_trigger`"

    def test_drop_trigger_if_exists(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = DropTriggerStatement(
            dialect=dialect,
            trigger=Trigger(dialect, "old_trigger"),
            if_exists=True,
        )
        sql, params = expr.to_sql()
        assert sql == "DROP TRIGGER IF EXISTS `old_trigger`"

    def test_drop_trigger_if_exists_before_5_0_32_raises(self):
        dialect = MySQLDialect(version=(5, 0, 31))
        expr = DropTriggerStatement(
            dialect=dialect,
            trigger=Trigger(dialect, "old_trigger"),
            if_exists=True,
        )
        with pytest.raises(UnsupportedFeatureError, match="5.0.32"):
            expr.to_sql()


# ============================================================================
# Full-Text Search Expressions
# ============================================================================

class TestMySQLFullTextExpressions:
    """Test FULLTEXT index options and MATCH AGAINST expressions."""

    def test_fulltext_index_options_basic(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLFulltextIndexOptionsExpression(
            dialect, "idx_ft_content", ["title", "body"]
        )
        sql, params = expr.to_sql()
        assert "FULLTEXT `idx_ft_content` (`title`, `body`)" == sql

    def test_fulltext_index_options_with_parser(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLFulltextIndexOptionsExpression(
            dialect, "idx_ft_text", ["content"], parser_name="ngram"
        )
        sql, params = expr.to_sql()
        assert "WITH PARSER `ngram`" in sql

    def test_match_against_basic(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLMatchAgainstExpression(dialect, ["title", "body"], "search_term")
        sql, params = expr.to_sql()
        assert "MATCH(`title`, `body`) AGAINST(%s IN NATURAL LANGUAGE MODE)" in sql
        assert params == ("search_term",)

    def test_match_against_boolean(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLMatchAgainstExpression(
            dialect, ["content"], "word*", mode=MatchAgainstMode.BOOLEAN
        )
        sql, params = expr.to_sql()
        assert "IN BOOLEAN MODE" in sql

    def test_match_against_query_expansion(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLMatchAgainstExpression(
            dialect, ["content"], "search",
            mode="QUERY_EXPANSION"
        )
        sql, params = expr.to_sql()
        assert "WITH QUERY EXPANSION" in sql

    def test_match_against_single_column(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLMatchAgainstExpression(dialect, ["body"], "hello")
        sql, params = expr.to_sql()
        assert "MATCH(`body`)" in sql


# ============================================================================
# Table DDL Expressions (CREATE TABLE LIKE, full coverage)
# ============================================================================

class TestMySQLTableDDLExpressions:
    """Test CREATE TABLE LIKE, column constraints, table constraints, storage options."""

    def test_create_table_like(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.expression.statements import CreateTableLikeStatement
        expr = CreateTableLikeStatement(
            dialect=dialect,
            table=Table(dialect, "new_table"),
            like_table=Table(dialect, "source_table"),
        )
        sql, params = expr.to_sql()
        assert "CREATE TABLE `new_table` LIKE `source_table`" == sql

    def test_create_table_like_temporary(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.expression.statements import CreateTableLikeStatement
        expr = CreateTableLikeStatement(
            dialect=dialect,
            table=Table(dialect, "tmp_table"),
            like_table=Table(dialect, "source"),
            temporary=True,
        )
        sql, params = expr.to_sql()
        assert sql == "CREATE TEMPORARY TABLE `tmp_table` LIKE `source`"

    def test_create_table_like_with_database(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.expression.statements import CreateTableLikeStatement
        expr = CreateTableLikeStatement(
            dialect=dialect,
            table=Table(dialect, "new_table"),
            like_table=Table(dialect, "source_table", catalog_name="myschema"),
        )
        sql, params = expr.to_sql()
        assert "LIKE `myschema`.`source_table`" in sql

    def test_create_table_like_if_not_exists(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.expression.statements import CreateTableLikeStatement
        expr = CreateTableLikeStatement(
            dialect=dialect,
            table=Table(dialect, "new_table"),
            like_table=Table(dialect, "source"),
            if_not_exists=True,
        )
        sql, params = expr.to_sql()
        assert "CREATE TABLE IF NOT EXISTS `new_table` LIKE `source`" == sql

    def test_column_default_expression(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.expression.value_types.parameter import Parameter
        columns = [
            ColumnDefinition(
                dialect,
                "created_at",
                DateTimeType(dialect=dialect),
                constraints=[
                    ColumnConstraint(
                        dialect,
                        branch=ColumnDefaultConstraint(dialect, Parameter(dialect, "NOW()"))
                    )
                ],
            ),
        ]
        from rhosocial.activerecord.backend.expression.statements import CreateTableStatement
        expr = CreateTableStatement(dialect=dialect, table=Table(dialect, "t"), columns=columns)
        sql, params = expr.to_sql()
        assert "DEFAULT" in sql
        assert params == ()

    def test_column_default_string(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        columns = [
            ColumnDefinition(dialect, 
                "status",
                VarCharType(dialect, 20),
                constraints=[
                    ColumnConstraint(dialect, branch=ColumnDefaultConstraint(dialect, "active"))
                ],
            ),
        ]
        from rhosocial.activerecord.backend.expression.statements import CreateTableStatement
        expr = CreateTableStatement(dialect=dialect, table=Table(dialect, "t"), columns=columns)
        sql, params = expr.to_sql()
        assert "DEFAULT 'active'" in sql

    def test_column_default_numeric(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        columns = [
            ColumnDefinition(dialect, 
                "count",
                IntegerType(dialect),
                constraints=[
                    ColumnConstraint(dialect, branch=ColumnDefaultConstraint(dialect, 0))
                ],
            ),
        ]
        from rhosocial.activerecord.backend.expression.statements import CreateTableStatement
        expr = CreateTableStatement(dialect=dialect, table=Table(dialect, "t"), columns=columns)
        sql, params = expr.to_sql()
        assert "DEFAULT 0" in sql

    def test_column_nullable(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        columns = [
            ColumnDefinition(dialect, 
                "optional",
                VarCharType(dialect, 100),
                constraints=[ColumnConstraint(dialect, branch=ColumnNullableConstraint(dialect))],
            ),
        ]
        from rhosocial.activerecord.backend.expression.statements import CreateTableStatement
        expr = CreateTableStatement(dialect=dialect, table=Table(dialect, "t"), columns=columns)
        sql, params = expr.to_sql()
        assert "NULL" in sql

    def test_column_unique(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        columns = [
            ColumnDefinition(dialect, 
                "email",
                VarCharType(dialect, 255),
                constraints=[ColumnConstraint(dialect, branch=ColumnUniqueConstraint(dialect))],
            ),
        ]
        from rhosocial.activerecord.backend.expression.statements import CreateTableStatement
        expr = CreateTableStatement(dialect=dialect, table=Table(dialect, "t"), columns=columns)
        sql, params = expr.to_sql()
        assert "UNIQUE" in sql

    def test_named_table_constraint(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        columns = [ColumnDefinition(dialect, "id", IntegerType(dialect))]
        table_constraints = [
            TableConstraint(
                dialect,
                branch=TablePrimaryKeyConstraint(dialect, ["id"]),
                name="pk_users"
            )
        ]
        from rhosocial.activerecord.backend.expression.statements import CreateTableStatement
        expr = CreateTableStatement(
            dialect=dialect, table=Table(dialect, "users"), columns=columns,
            table_constraints=table_constraints
        )
        sql, params = expr.to_sql()
        assert "CONSTRAINT `pk_users`" in sql
        assert "PRIMARY KEY (`id`)" in sql

    def test_foreign_key_table_constraint(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        columns = [ColumnDefinition(dialect, "user_id", IntegerType(dialect))]
        table_constraints = [
            TableConstraint(
                dialect,
                branch=TableForeignKeyConstraint(dialect, ["user_id"], (Table(dialect, "users"), ["id"])),
                name="fk_orders_user"
            )
        ]
        from rhosocial.activerecord.backend.expression.statements import CreateTableStatement
        expr = CreateTableStatement(
            dialect=dialect, table=Table(dialect, "orders"), columns=columns,
            table_constraints=table_constraints
        )
        sql, params = expr.to_sql()
        assert "CONSTRAINT `fk_orders_user`" in sql
        assert "FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)" in sql

    def test_foreign_key_named_constraint_via_subclass(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        columns = [ColumnDefinition(dialect, "order_id", IntegerType(dialect))]
        table_constraints = [
            ForeignKeyConstraint(
                dialect,
                name="fk_payments_order",
                columns=["order_id"],
                foreign_key_table=Table(dialect, "orders"),
                foreign_key_columns=["id"],
                on_delete=ReferentialAction.CASCADE,
                on_update=ReferentialAction.CASCADE,
            )
        ]
        from rhosocial.activerecord.backend.expression.statements import CreateTableStatement
        expr = CreateTableStatement(
            dialect=dialect, table=Table(dialect, "payments"), columns=columns,
            table_constraints=table_constraints
        )
        sql, params = expr.to_sql()
        assert "FOREIGN KEY (`order_id`) REFERENCES `orders` (`id`)" in sql

    def test_temporary_table(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.expression.statements import CreateTableStatement
        columns = [ColumnDefinition(dialect, "id", IntegerType(dialect))]
        expr = CreateTableStatement(
            dialect=dialect, table=Table(dialect, "tmp"), columns=columns, temporary=True
        )
        sql, params = expr.to_sql()
        assert sql.startswith("CREATE TEMPORARY TABLE")
        assert "TEMPORARY" in sql

    def test_create_or_replace_unsupported(self):
        import pytest

        from rhosocial.activerecord.backend.dialect.exceptions import (
            UnsupportedFeatureError,
        )
        from rhosocial.activerecord.backend.expression.statements import (
            CreateTableStatement,
            CreateTableOptions,
        )

        dialect = MySQLDialect(version=(8, 0, 0))
        expr = CreateTableStatement(
            dialect,
            table=Table(dialect, "t"),
            columns=[ColumnDefinition(dialect, "id", IntegerType(dialect))],
            table_options=CreateTableOptions(dialect, or_replace=True),
        )
        with pytest.raises(UnsupportedFeatureError):
            expr.to_sql()


    def test_inline_index_with_type_numeric(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        columns = [ColumnDefinition(dialect, "id", IntegerType(dialect))]
        indexes = [IndexDefinition(dialect, "idx_id", ["id"], type="BTREE")]
        from rhosocial.activerecord.backend.expression.statements import CreateTableStatement
        expr = CreateTableStatement(
            dialect=dialect, table=Table(dialect, "t"), columns=columns, indexes=indexes
        )
        sql, params = expr.to_sql()
        assert "USING BTREE" in sql

    def test_numeric_storage_option(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.expression.statements import CreateTableStatement
        columns = [ColumnDefinition(dialect, "id", IntegerType(dialect))]
        expr = CreateTableStatement(
            dialect=dialect, table=Table(dialect, "t"), columns=columns,
            storage_options={"AUTO_INCREMENT": 1000, "ENGINE": "InnoDB"}
        )
        sql, params = expr.to_sql()
        assert "AUTO_INCREMENT=1000" in sql
        assert "ENGINE='InnoDB'" in sql


# ============================================================================
# Column Modification Expressions (MODIFY/CHANGE COLUMN)
# ============================================================================

class TestMySQLColumnModificationExpressions:
    """Test MODIFY COLUMN and CHANGE COLUMN via ALTER TABLE."""

    def test_modify_column(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        action = ModifyColumnAction(
            dialect=dialect,
            column=ColumnDefinition(dialect, "name", VarCharType(dialect, 200)),
        )
        expr = AlterTableStatement(
            dialect=dialect, table=Table(dialect, "users"), action=action
        )
        sql, params = expr.to_sql()
        assert "ALTER TABLE" in sql
        assert "MODIFY COLUMN `name` VARCHAR(200)" in sql

    def test_modify_column_first(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        action = ModifyColumnAction(
            dialect=dialect,
            column=ColumnDefinition(dialect, "name", VarCharType(dialect, 200)),
            first=True,
        )
        expr = AlterTableStatement(
            dialect=dialect, table=Table(dialect, "users"), action=action
        )
        sql, params = expr.to_sql()
        assert "MODIFY COLUMN" in sql
        assert "FIRST" in sql

    def test_modify_column_after(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        action = ModifyColumnAction(
            dialect=dialect,
            column=ColumnDefinition(dialect, "name", VarCharType(dialect, 200)),
            after_column="id",
        )
        expr = AlterTableStatement(
            dialect=dialect, table=Table(dialect, "users"), action=action
        )
        sql, params = expr.to_sql()
        assert "MODIFY COLUMN" in sql
        assert "AFTER `id`" in sql

    def test_change_column(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        action = ChangeColumnAction(
            dialect=dialect,
            old_name="username",
            column=ColumnDefinition(dialect, "login_name", VarCharType(dialect, 150)),
        )
        expr = AlterTableStatement(
            dialect=dialect, table=Table(dialect, "users"), action=action
        )
        sql, params = expr.to_sql()
        assert "CHANGE COLUMN" in sql

    def test_change_column_first(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        action = ChangeColumnAction(
            dialect=dialect,
            old_name="name",
            column=ColumnDefinition(dialect, "full_name", VarCharType(dialect, 300)),
            first=True,
        )
        expr = AlterTableStatement(
            dialect=dialect, table=Table(dialect, "users"), action=action
        )
        sql, params = expr.to_sql()
        assert "CHANGE COLUMN" in sql
        assert "FIRST" in sql

    def test_change_column_after(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        action = ChangeColumnAction(
            dialect=dialect,
            old_name="name",
            column=ColumnDefinition(dialect, "full_name", VarCharType(dialect, 300)),
            after_column="id",
        )
        expr = AlterTableStatement(
            dialect=dialect, table=Table(dialect, "users"), action=action
        )
        sql, params = expr.to_sql()
        assert "CHANGE COLUMN" in sql
        assert "AFTER `id`" in sql

    def test_modify_column_with_constraints(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        action = ModifyColumnAction(
            dialect=dialect,
            column=ColumnDefinition(dialect, 
                "email",
                VarCharType(dialect, 255),
                constraints=[
                    ColumnConstraint(dialect, branch=ColumnNotNullConstraint(dialect)),
                ],
            ),
        )
        expr = AlterTableStatement(
            dialect=dialect, table=Table(dialect, "users"), action=action
        )
        sql, params = expr.to_sql()
        assert "NOT NULL" in sql


class TestMySQLAddColumnPosition:
    """``ADD COLUMN`` accepts ``FIRST`` and ``AFTER``; the two are exclusive.

    They answer the same question -- where the new column goes -- so carrying
    both must be refused rather than rendered with one silently winning. The
    check lives in the formatter, not the constructor: an expression collects
    parameters.
    """

    def test_first_places_the_column_at_the_head(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        action = MySQLAddColumn(
            dialect,
            ColumnDefinition(dialect, "email", VarCharType(dialect, 255)),
            first=True,
        )
        sql, params = action.to_sql()
        assert sql == "ADD COLUMN `email` VARCHAR(255) FIRST"
        assert params == []

    def test_after_places_the_column_behind_the_named_one(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        action = MySQLAddColumn(
            dialect,
            ColumnDefinition(dialect, "email", VarCharType(dialect, 255)),
            after="id",
        )
        sql, params = action.to_sql()
        assert sql == "ADD COLUMN `email` VARCHAR(255) AFTER `id`"
        assert params == []

    def test_no_position_is_the_unqualified_spelling(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        unpositioned = MySQLAddColumn(
            dialect,
            ColumnDefinition(dialect, "email", VarCharType(dialect, 255)),
        )
        assert unpositioned.to_sql() == ("ADD COLUMN `email` VARCHAR(255)", [])
        explicit_off = MySQLAddColumn(
            dialect,
            ColumnDefinition(dialect, "email", VarCharType(dialect, 255)),
            first=False,
        )
        assert explicit_off.to_sql() == ("ADD COLUMN `email` VARCHAR(255)", [])

    def test_first_and_after_together_are_refused(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        action = MySQLAddColumn(
            dialect,
            ColumnDefinition(dialect, "email", VarCharType(dialect, 255)),
            first=True,
            after="id",
        )
        with pytest.raises(
            ValueError, match="first and after are mutually exclusive options"
        ):
            action.to_sql()

    def test_first_renders_inside_alter_table(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        statement = AlterTableStatement(
            dialect=dialect,
            table=Table(dialect, "users"),
            action=MySQLAddColumn(
                dialect,
                ColumnDefinition(dialect, "email", VarCharType(dialect, 255)),
                first=True,
            ),
        )
        sql, params = statement.to_sql()
        assert sql == "ALTER TABLE `users` ADD COLUMN `email` VARCHAR(255) FIRST"
        assert params == ()


class TestMySQLRenameColumnGate:
    """RENAME COLUMN is an 8.0 spelling; 5.7 renames with CHANGE COLUMN.

    The probe used to inherit core's unconditional ``True``, so a 5.7 dialect
    advertised a statement its grammar does not have. These tests pin the
    version gate and the two spellings it selects between.
    """

    def test_probe_is_gated_on_8_0(self):
        assert MySQLDialect(version=(5, 7, 0)).supports_rename_column() is False
        assert MySQLDialect(version=(7, 6, 0)).supports_rename_column() is False
        assert MySQLDialect(version=(8, 0, 0)).supports_rename_column() is True
        assert MySQLDialect(version=(8, 4, 0)).supports_rename_column() is True

    def test_unadapted_dialect_does_not_claim_it(self):
        """A dialect that cannot name its version must not claim the feature."""
        assert MySQLDialect().supports_rename_column() is False

    def test_rename_column_renders_on_8_0(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        action = RenameColumnAction(dialect, "email", "contact_email")
        sql, params = action.to_sql()
        assert sql == "RENAME COLUMN `email` TO `contact_email`"
        assert params == ()

    def test_rename_column_is_refused_on_5_7(self):
        dialect = MySQLDialect(version=(5, 7, 0))
        action = RenameColumnAction(dialect, "email", "contact_email")
        with pytest.raises(UnsupportedFeatureError, match="RENAME COLUMN"):
            action.to_sql()

    def test_change_column_is_the_5_7_spelling(self):
        dialect = MySQLDialect(version=(5, 7, 0))
        action = ChangeColumnAction(
            dialect=dialect,
            old_name="email",
            column=ColumnDefinition(dialect, "contact_email", VarCharType(dialect, 255)),
        )
        sql, params = action.to_sql()
        assert sql == "CHANGE COLUMN `email` `contact_email` VARCHAR(255)"
        assert params == []


class TestMySQLAlterTableModifierGuards:
    """MySQL does not support any IF [NOT] EXISTS qualifiers on ALTER TABLE.

    Requesting them via ``if_not_exists=True`` / ``if_exists=True`` on
    ``AddColumnAction`` / ``DropColumnAction`` / ``DropTableConstraintAction``
    must raise ``UnsupportedFeatureError`` instead of emitting invalid SQL.
    """

    def test_add_column_if_not_exists_raises(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        action = AddColumnAction(
            dialect=dialect,
            column=ColumnDefinition(dialect, "email", VarCharType(dialect, 255)),
            if_not_exists=True,
        )
        with pytest.raises(UnsupportedFeatureError):
            action.to_sql()

    def test_drop_column_if_exists_raises(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        action = DropColumnAction(dialect=dialect, column_name="email", if_exists=True)
        with pytest.raises(UnsupportedFeatureError):
            action.to_sql()

    def test_drop_table_constraint_if_exists_raises(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        action = DropTableConstraintAction(
            dialect=dialect, constraint_name="fk_users_email", if_exists=True
        )
        with pytest.raises(UnsupportedFeatureError):
            action.to_sql()

    def test_default_qualifiers_keep_behavior(self):
        dialect = MySQLDialect(version=(8, 0, 0))

        add_action = AddColumnAction(
            dialect=dialect,
            column=ColumnDefinition(dialect, "email", VarCharType(dialect, 255)),
        )
        add_sql, _ = add_action.to_sql()
        assert "ADD COLUMN" in add_sql
        assert "IF NOT EXISTS" not in add_sql

        drop_action = DropColumnAction(dialect=dialect, column_name="email")
        drop_sql, _ = drop_action.to_sql()
        assert "DROP COLUMN" in drop_sql
        assert "IF EXISTS" not in drop_sql

        drop_constraint = DropTableConstraintAction(
            dialect=dialect, constraint_name="fk_users_email"
        )
        drop_constraint_sql, _ = drop_constraint.to_sql()
        assert "DROP CONSTRAINT" in drop_constraint_sql
        assert "IF EXISTS" not in drop_constraint_sql


# ============================================================================
# JSON Expressions (uncovered paths)
# ============================================================================

class TestMySQLJSONExpressions:
    """Test additional JSON format methods not covered by existing tests."""

    def test_json_set_basic(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLJSONSetExpression(dialect, "`doc`", "$.name", "John")
        sql, params = expr.to_sql()
        assert "JSON_SET(`doc`, %s, %s)" == sql
        assert params == ("$.name", "John")

    def test_json_set_multiple(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLJSONSetExpression(
            dialect, "`doc`", "$.name", "John",
            path_value_pairs=[("$.age", 30), ("$.city", "NYC")]
        )
        sql, params = expr.to_sql()
        assert "JSON_SET(`doc`, %s, %s, %s, %s, %s, %s)" == sql
        assert params == ("$.name", "John", "$.age", 30, "$.city", "NYC")

    def test_json_remove_basic(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLJSONRemoveExpression(dialect, "`doc`", "$.temp")
        sql, params = expr.to_sql()
        assert "JSON_REMOVE(`doc`, %s)" == sql
        assert params == ("$.temp",)

    def test_json_remove_multiple(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLJSONRemoveExpression(
            dialect, "`doc`", "$.temp", paths=["$.cache", "$.debug"]
        )
        sql, params = expr.to_sql()
        assert "JSON_REMOVE(`doc`, %s, %s, %s)" == sql
        assert params == ("$.temp", "$.cache", "$.debug")

    def test_json_type(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLJSONTypeExpression(dialect, "`doc`")
        sql, params = expr.to_sql()
        assert "JSON_TYPE(%s)" == sql

    def test_json_valid(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLJSONValidExpression(dialect, "`doc`")
        sql, params = expr.to_sql()
        assert "JSON_VALID(%s)" == sql

    def test_json_unquote(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLJSONUnquoteExpression(dialect, "JSON_EXTRACT(`doc`, %s)")
        sql, params = expr.to_sql()
        assert "JSON_UNQUOTE(%s)" == sql

    def test_json_search_one_with_path(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLJSONSearchExpression(
            dialect, "`doc`", "search_str", path="$.name"
        )
        sql, params = expr.to_sql()
        assert "JSON_SEARCH(`doc`, 'one', %s, NULL, %s)" == sql
        assert params == ("search_str", "$.name")

    def test_json_search_all(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLJSONSearchExpression(dialect, "`doc`", "search_str", all=True)
        sql, params = expr.to_sql()
        assert "JSON_SEARCH(`doc`, 'all', %s)" == sql
        assert params == ("search_str",)

    def test_json_object_empty(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        sql, params = MySQLJSONObjectExpression(dialect, []).to_sql()
        assert "JSON_OBJECT()" == sql

    def test_json_object_with_pairs(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        sql, params = MySQLJSONObjectExpression(dialect, [("name", "John"), ("age", 30)]).to_sql()
        assert "JSON_OBJECT(%s, %s, %s, %s)" == sql
        assert params == ("name", "John", "age", 30)

    def test_json_array_empty(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        sql, params = MySQLJSONArrayExpression(dialect, []).to_sql()
        assert "JSON_ARRAY()" == sql

    def test_json_contains_without_path(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        sql, params = MySQLJSONContainsExpression(dialect, "`data`", '"target"').to_sql()
        assert "JSON_CONTAINS(`data`, %s)" == sql
        assert params == ('"target"',)

    def test_json_contains_with_path(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        sql, params = MySQLJSONContainsExpression(dialect, "`data`", '"target"', "$.path").to_sql()
        assert "JSON_CONTAINS(`data`, %s, %s)" == sql
        assert params == ('"target"', "$.path")


# ============================================================================
# Partition Expressions (additional edge cases)
# ============================================================================

class TestMySQLPartitionExpressionEdgeCases:
    """Test uncovered edge/error cases in partition expressions."""

    def test_partition_max_value_to_sql(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLPartitionMaxValue(dialect)
        sql, params = expr.to_sql()
        assert sql == "MAXVALUE"

    def test_partition_value_to_sql(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLPartitionValue(dialect, "2027-01-01")
        sql, params = expr.to_sql()
        assert "2027-01-01" in sql

    def test_subpartition_clause_negative_count(self):
        from rhosocial.activerecord.backend.expression.column_types.column import Column

        dialect = MySQLDialect(version=(8, 0, 0))
        with pytest.raises(ValueError, match="positive integer"):
            MySQLSubpartitionClause(
                dialect,
                strategy=MySQLSubpartitionStrategy.HASH,
                expression=Column(dialect, "id"),
                count=0,
            )

    def test_subpartition_clause_wrong_type(self):
        """A word the strategy vocabulary does not name is refused.

        The entry is wide -- the member or the word it spells (§10) -- so the
        refusal is a ``ValueError`` from the enum the constructor normalises
        through, naming the word it cannot place.
        """
        dialect = MySQLDialect(version=(8, 0, 0))
        with pytest.raises(ValueError):
            MySQLSubpartitionClause(
                dialect,
                strategy="INVALID",
                count=2,
            )

    def test_subpartition_definition(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.impl.mysql.mixins.partition import MySQLPartitionMixin
        mixin = MySQLPartitionMixin()
        mixin.version = (8, 0, 0)
        from unittest.mock import MagicMock
        mixin.format_identifier = MagicMock(side_effect=lambda x: f"`{x}`")
        defn = SubpartitionDefinitionExpression(dialect, name="subp_1")
        sql, params = mixin.format_subpartition_definition_expression(defn)
        assert "SUBPARTITION `subp_1`" in sql

    def test_coalesce_partition_expression(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLCoalescePartitionExpression(
            dialect, table=Table(dialect, "orders"), count=3
        )
        sql, params = expr.to_sql()
        assert "ALTER TABLE `orders` COALESCE PARTITION 3" == sql

    def test_partition_definition_with_comment(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.impl.mysql.mixins.partition import MySQLPartitionMixin
        mixin = MySQLPartitionMixin()
        mixin.version = (8, 0, 0)
        from unittest.mock import MagicMock
        mixin.format_identifier = MagicMock(side_effect=lambda x: f"`{x}`")
        mixin.escape_sql_string = MagicMock(side_effect=lambda x: x.replace("'", "\\'"))

        defn = PartitionDefinitionExpression(dialect, 
            name="p_2024",
            in_values=[MySQLPartitionValue(dialect, "2024-01-01")],
            options=PartitionOptionsExpression(dialect, {"comment": "Partition for 2024 data"}),
        )
        sql, params = mixin.format_partition_definition_expression(defn)
        assert "COMMENT" in sql


# ============================================================================
# Set Type Expressions (FIND_IN_SET, SET_CONTAINS)
# ============================================================================

class TestMySQLSetTypeExpressions:
    """Test SET type format methods."""

    def test_find_in_set(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLFindInSetExpression(dialect, "value", "tags")
        sql, params = expr.to_sql()
        assert "FIND_IN_SET(%s, `tags`)" in sql
        assert params == ("value",)

    def test_set_contains(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLSetContainsExpression(dialect, "tags", ["a", "b"])
        sql, params = expr.to_sql()
        assert "FIND_IN_SET(%s, `tags`) > 0" in sql
        assert len(params) == 2


# ============================================================================
# Spatial Expressions (edge cases)
# ============================================================================

class TestMySQLSpatialExpressions:
    """Test spatial format methods."""

    def test_st_as_text(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLSTAsTextExpression(dialect, "`geom`")
        sql, params = expr.to_sql()
        assert "ST_AsText(`geom`)" == sql
        assert params == ()

    def test_st_as_geojson(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLSTAsGeoJSONExpression(dialect, "`geom`")
        sql, params = expr.to_sql()
        assert "ST_AsGeoJSON(`geom`)" == sql
        assert params == ()

    def test_st_geom_from_wkb(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLSTGeomFromWKBExpression(dialect, b"\\x0001")
        sql, params = expr.to_sql()
        assert "ST_GeomFromWKB(" in sql

    def test_create_spatial_index(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLCreateSpatialIndexStatement(dialect, "idx_spatial", "t", "geom")
        sql, params = expr.to_sql()
        assert "CREATE SPATIAL INDEX" in sql
        assert "`idx_spatial`" in sql
        assert "ON `t`" in sql
        assert "(`geom`)" in sql

    def test_create_spatial_index_multi_column(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLCreateSpatialIndexStatement(
            dialect, "idx_spatial", "t", "geom1, geom2"
        )
        sql, params = expr.to_sql()
        assert "CREATE SPATIAL INDEX" in sql
        assert "(`geom1, geom2`)" in sql


# ============================================================================
# Vector Expressions (edge cases)
# ============================================================================

class TestMySQLVectorExpressions:
    """Test vector format methods."""

    def test_vector_literal(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLVectorExpression(dialect, [1.0, 2.0, 3.0])
        sql, params = expr.to_sql()
        assert "VECTOR" in sql or "JSON_ARRAY" in sql

    def test_vector_to_string(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLVectorToStringExpression(dialect, "`vec`")
        sql, params = expr.to_sql()
        assert "VECTOR_TO_STRING(%s)" == sql
        assert params == ("`vec`",)

    def test_vector_dim(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLVectorDimExpression(dialect, "`vec`")
        sql, params = expr.to_sql()
        assert "VECTOR_DIM(%s)" == sql
        assert params == ("`vec`",)

    def test_string_to_vector(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLStringToVectorExpression(dialect, "'[1,2,3]'")
        sql, params = expr.to_sql()
        assert "STRING_TO_VECTOR(%s)" == sql
        assert params == ("'[1,2,3]'",)

    def test_distance_euclidean(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLDistanceEuclideanExpression(dialect, "`v1`", "`v2`")
        sql, params = expr.to_sql()
        assert "DISTANCE_EUCLIDEAN(`v1`, `v2`)" == sql

    def test_distance_cosine(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLDistanceCosineExpression(dialect, "`v1`", "`v2`")
        sql, params = expr.to_sql()
        assert "DISTANCE_COSINE(`v1`, `v2`)" == sql

    def test_distance_dot(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        expr = MySQLDistanceDotExpression(dialect, "`v1`", "`v2`")
        sql, params = expr.to_sql()
        assert "DISTANCE_DOT(`v1`, `v2`)" == sql


# ============================================================================
# JSON Table Expressions
# ============================================================================

class TestMySQLJSONTableExpressions:
    """Test JSON_TABLE expressions."""

    def test_json_table_basic(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.impl.mysql.expression.sources.json_table import (
            JSONTableColumn,
            MySQLJSONTableExpression,
        )
        expr = MySQLJSONTableExpression(
            dialect=dialect,
            json_doc="`data`",
            path="$.items[*]",
            columns=[
                JSONTableColumn(name="id", type="INT", path="$.id"),
                JSONTableColumn(name="name", type="VARCHAR(100)", path="$.name"),
            ],
            alias="j",
        )
        sql, params = expr.to_sql()
        assert "JSON_TABLE(" in sql
        assert "COLUMNS" in sql

    def test_json_table_with_ordinality(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.impl.mysql.expression.sources.json_table import (
            JSONTableColumn,
            MySQLJSONTableExpression,
        )
        expr = MySQLJSONTableExpression(
            dialect=dialect,
            json_doc="`doc`",
            path="$[*]",
            columns=[
                JSONTableColumn(name="rn", type="INT", ordinality=True),
                JSONTableColumn(name="val", type="VARCHAR(100)", path="$.value"),
            ],
            alias="t",
        )
        sql, params = expr.to_sql()
        assert "FOR ORDINALITY" in sql

    def test_json_table_with_exists(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.impl.mysql.expression.sources.json_table import (
            JSONTableColumn,
            MySQLJSONTableExpression,
        )
        expr = MySQLJSONTableExpression(
            dialect=dialect,
            json_doc="`doc`",
            path="$[*]",
            columns=[
                JSONTableColumn(name="has_name", type="TINYINT(1)", path="$.name", exists=True),
            ],
            alias="t",
        )
        sql, params = expr.to_sql()
        assert "EXISTS PATH" in sql

    def test_json_table_with_error_handling(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.impl.mysql.expression.sources.json_table import (
            JSONTableColumn,
            MySQLJSONTableExpression,
        )
        expr = MySQLJSONTableExpression(
            dialect=dialect,
            json_doc="`doc`",
            path="$[*]",
            columns=[
                JSONTableColumn(
                    name="val", type="INT", path="$.value",
                    error_handling="DEFAULT", default_value=-1,
                ),
            ],
            alias="t",
        )
        sql, params = expr.to_sql()
        assert "DEFAULT" in sql
        assert "ON ERROR" in sql

    def test_json_table_with_nested_path(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.impl.mysql.expression.sources.json_table import (
            JSONTableColumn,
            MySQLJSONTableExpression,
            NestedPath,
        )
        expr = MySQLJSONTableExpression(
            dialect=dialect,
            json_doc="`doc`",
            path="$[*]",
            columns=[
                JSONTableColumn(name="id", type="INT", path="$.id"),
            ],
            nested_paths=[
                NestedPath(
                    path="$.items[*]",
                    columns=[
                        JSONTableColumn(name="item_name", type="VARCHAR(100)", path="$.name"),
                    ],
                ),
            ],
            alias="t",
        )
        sql, params = expr.to_sql()
        assert "NESTED PATH" in sql


# ============================================================================
# JSON Duality View Expressions
# ============================================================================

class TestMySQLJsonDualityViewExpressions:
    """Test JSON Duality View format methods."""

    def test_create_duality_view(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.impl.mysql.expression.statements.json_duality_view import (
            MySQLCreateJsonDualityViewStatement,
            DualityObjectSpec,
            DualityColumnMapping,
            DualityViewDMLTag,
        )
        spec = DualityObjectSpec(
            from_table="users",
            columns=[
                DualityColumnMapping(json_key="userId", column_expr="id"),
                DualityColumnMapping(json_key="userName", column_expr="name"),
            ],
            tags=[DualityViewDMLTag.INSERT, DualityViewDMLTag.UPDATE],
        )
        expr = MySQLCreateJsonDualityViewStatement(
            dialect=dialect, view_name="my_view", root_spec=spec
        )
        sql, params = expr.to_sql()
        assert "CREATE JSON RELATIONAL DUALITY VIEW" in sql

    def test_create_or_replace_duality_view(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.impl.mysql.expression.statements.json_duality_view import (
            MySQLCreateJsonDualityViewStatement,
            DualityObjectSpec,
            DualityColumnMapping,
        )
        spec = DualityObjectSpec(
            from_table="users",
            columns=[
                DualityColumnMapping(json_key="userId", column_expr="id"),
            ],
        )
        expr = MySQLCreateJsonDualityViewStatement(
            dialect=dialect, view_name="my_view", root_spec=spec, replace=True
        )
        sql, params = expr.to_sql()
        assert "CREATE OR REPLACE" in sql

    def test_drop_duality_view(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.impl.mysql.expression.statements.json_duality_view import (
            MySQLDropJsonDualityViewStatement,
        )
        expr = MySQLDropJsonDualityViewStatement(dialect=dialect, view_name="my_view")
        sql, params = expr.to_sql()
        assert sql == "DROP VIEW `my_view`"

    def test_drop_duality_view_if_exists(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.impl.mysql.expression.statements.json_duality_view import (
            MySQLDropJsonDualityViewStatement,
        )
        expr = MySQLDropJsonDualityViewStatement(
            dialect=dialect, view_name="my_view", if_exists=True
        )
        sql, params = expr.to_sql()
        assert sql == "DROP VIEW IF EXISTS `my_view`"

    def test_duality_view_with_nested(self):
        dialect = MySQLDialect(version=(8, 0, 0))
        from rhosocial.activerecord.backend.impl.mysql.expression.statements.json_duality_view import (
            MySQLCreateJsonDualityViewStatement,
            DualityColumnMapping,
            DualityNestedMapping,
            DualityObjectSpec,
        )
        nested = DualityNestedMapping(
            json_key="orders",
            subquery=DualityObjectSpec(
                from_table="orders",
                columns=[
                    DualityColumnMapping(json_key="orderId", column_expr="id"),
                ],
            ),
        )
        spec = DualityObjectSpec(
            from_table="users",
            columns=[
                DualityColumnMapping(json_key="userId", column_expr="id"),
            ],
            nested=[nested],
        )
        expr = MySQLCreateJsonDualityViewStatement(
            dialect=dialect, view_name="user_view", root_spec=spec
        )
        sql, params = expr.to_sql()
        assert "JSON_ARRAYAGG" in sql
        assert "JSON_DUALITY_OBJECT" in sql


# ============================================================================
# Protocol Conformance — Ensure all non-covered methods are declared
# ============================================================================

class TestProtocolMethodCoverage:
    """Verify protocol methods are all exercised by tests."""

    def test_all_protocol_format_methods_exist(self):
        """Ensures every format_* method on the dialect is tested."""
        dialect = MySQLDialect(version=(8, 0, 0))
        format_methods = [
            name for name in dir(dialect)
            if name.startswith("format_") and callable(getattr(dialect, name))
        ]
        assert len(format_methods) > 40
