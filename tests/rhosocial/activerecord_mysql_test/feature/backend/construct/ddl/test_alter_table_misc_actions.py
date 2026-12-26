# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/ddl/test_alter_table_misc_actions.py
"""MySQL niche ALTER TABLE actions: ORDER BY, FORCE, DISCARD/IMPORT TABLESPACE.

These are MySQL-specific alter specifications with no core action equivalent.
They render as action fragments and can be carried by core AlterTableStatement
or by MySQLAlterTableStatement (which adds ALGORITHM/LOCK).
"""

import pytest

from rhosocial.activerecord.backend.expression import statements as core_statements
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements.ddl_alter import (
    AddColumnAction,
    AlterTableStatement,
)
from rhosocial.activerecord.backend.expression.statements.ddl_table import ColumnDefinition
from rhosocial.activerecord.backend.expression.types import IntegerType
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect
from rhosocial.activerecord.backend.impl.mysql.expression.statements.alter_table_actions import (
    MySQLAlterTableDiscardTablespaceAction,
    MySQLAlterTableForceAction,
    MySQLAlterTableImportTablespaceAction,
    MySQLAlterTableOrderByAction,
)
from rhosocial.activerecord.backend.impl.mysql.expression.statements.alter_table_modifiers import (
    MySQLAlterTableStatement,
)


@pytest.fixture
def dialect():
    return MySQLDialect((8, 0, 0))


def _action(dialect, name="c"):
    return AddColumnAction(dialect, ColumnDefinition(dialect, name, IntegerType(dialect)))


class TestOrderByAction:
    def test_renders_single_column(self, dialect):
        stmt = AlterTableStatement(
            dialect, Table(dialect, "t"), MySQLAlterTableOrderByAction(dialect, ["created_at"])
        )
        sql, params = stmt.to_sql()
        assert sql == "ALTER TABLE `t` ORDER BY `created_at`"
        assert params == ()

    def test_renders_multiple_columns(self, dialect):
        stmt = AlterTableStatement(
            dialect,
            Table(dialect, "t"),
            MySQLAlterTableOrderByAction(dialect, ["a", "b", "c"]),
        )
        sql, params = stmt.to_sql()
        assert sql == "ALTER TABLE `t` ORDER BY `a`, `b`, `c`"
        assert params == ()

    def test_works_with_mysql_alter_table_wrapper(self, dialect):
        stmt = MySQLAlterTableStatement(
            dialect,
            Table(dialect, "t"),
            MySQLAlterTableOrderByAction(dialect, ["a", "b"]),
            algorithm="INPLACE",
            lock="NONE",
        )
        sql, params = stmt.to_sql()
        assert sql == "ALTER TABLE `t` ALGORITHM=INPLACE, LOCK=NONE, ORDER BY `a`, `b`"
        assert params == ()

    def test_empty_columns_refused(self, dialect):
        stmt = AlterTableStatement(dialect, Table(dialect, "t"), MySQLAlterTableOrderByAction(dialect, []))
        with pytest.raises(ValueError, match="non-empty"):
            stmt.to_sql()

    def test_blank_column_name_refused(self, dialect):
        stmt = AlterTableStatement(
            dialect, Table(dialect, "t"), MySQLAlterTableOrderByAction(dialect, ["a", "  "])
        )
        with pytest.raises(ValueError, match="must not be empty"):
            stmt.to_sql()

    def test_wrong_column_type_refused(self, dialect):
        stmt = AlterTableStatement(
            dialect, Table(dialect, "t"), MySQLAlterTableOrderByAction(dialect, ["a", 1])
        )
        with pytest.raises(TypeError, match="column must be a str"):
            stmt.to_sql()

    def test_kind_and_not_in_core(self):
        assert MySQLAlterTableOrderByAction.kind() == "mysql_alter_table_order_by_action"
        assert not hasattr(core_statements, "MySQLAlterTableOrderByAction")

    def test_constructor_collects_params_without_dialect(self):
        expr = MySQLAlterTableOrderByAction(None, ["a", "b"])
        assert expr._dialect is None
        assert expr.columns == ["a", "b"]
        assert expr.format_method == "format_mysql_alter_table_order_by_action"


class TestForceAction:
    def test_renders(self, dialect):
        stmt = AlterTableStatement(dialect, Table(dialect, "t"), MySQLAlterTableForceAction(dialect))
        sql, params = stmt.to_sql()
        assert sql == "ALTER TABLE `t` FORCE"
        assert params == ()

    def test_works_with_mysql_alter_table_wrapper(self, dialect):
        stmt = MySQLAlterTableStatement(
            dialect,
            Table(dialect, "t"),
            MySQLAlterTableForceAction(dialect),
            algorithm="INPLACE",
        )
        sql, params = stmt.to_sql()
        assert sql == "ALTER TABLE `t` ALGORITHM=INPLACE, FORCE"
        assert params == ()

    def test_kind_and_not_in_core(self):
        assert MySQLAlterTableForceAction.kind() == "mysql_alter_table_force_action"
        assert not hasattr(core_statements, "MySQLAlterTableForceAction")


class TestTablespaceActions:
    def test_discard_tablespace_renders(self, dialect):
        stmt = AlterTableStatement(
            dialect, Table(dialect, "t"), MySQLAlterTableDiscardTablespaceAction(dialect)
        )
        sql, params = stmt.to_sql()
        assert sql == "ALTER TABLE `t` DISCARD TABLESPACE"
        assert params == ()

    def test_import_tablespace_renders(self, dialect):
        stmt = AlterTableStatement(
            dialect, Table(dialect, "t"), MySQLAlterTableImportTablespaceAction(dialect)
        )
        sql, params = stmt.to_sql()
        assert sql == "ALTER TABLE `t` IMPORT TABLESPACE"
        assert params == ()

    def test_discard_with_algorithm_lock(self, dialect):
        stmt = MySQLAlterTableStatement(
            dialect,
            Table(dialect, "t"),
            MySQLAlterTableDiscardTablespaceAction(dialect),
            algorithm="DEFAULT",
            lock="DEFAULT",
        )
        sql, params = stmt.to_sql()
        assert sql == "ALTER TABLE `t` ALGORITHM=DEFAULT, LOCK=DEFAULT, DISCARD TABLESPACE"
        assert params == ()

    def test_import_with_lock(self, dialect):
        stmt = MySQLAlterTableStatement(
            dialect,
            Table(dialect, "t"),
            MySQLAlterTableImportTablespaceAction(dialect),
            lock="EXCLUSIVE",
        )
        sql, params = stmt.to_sql()
        assert sql == "ALTER TABLE `t` LOCK=EXCLUSIVE, IMPORT TABLESPACE"
        assert params == ()

    def test_kind_and_not_in_core(self):
        assert MySQLAlterTableDiscardTablespaceAction.kind() == "mysql_alter_table_discard_tablespace_action"
        assert MySQLAlterTableImportTablespaceAction.kind() == "mysql_alter_table_import_tablespace_action"
        assert not hasattr(core_statements, "MySQLAlterTableDiscardTablespaceAction")
        assert not hasattr(core_statements, "MySQLAlterTableImportTablespaceAction")


class TestExports:
    def test_actions_exported_from_ddl(self):
        from rhosocial.activerecord.backend.impl.mysql.expression import ddl

        for name in [
            "MySQLAlterTableOrderByAction",
            "MySQLAlterTableForceAction",
            "MySQLAlterTableDiscardTablespaceAction",
            "MySQLAlterTableImportTablespaceAction",
        ]:
            assert hasattr(ddl, name), name
            assert name in ddl.__all__

    def test_partition_ops_exported_from_ddl(self):
        from rhosocial.activerecord.backend.impl.mysql.expression import ddl

        for name in [
            "MySQLTruncatePartitionExpression",
            "MySQLExchangePartitionExpression",
            "MySQLAnalyzePartitionExpression",
            "MySQLCheckPartitionExpression",
            "MySQLOptimizePartitionExpression",
            "MySQLRebuildPartitionExpression",
            "MySQLRepairPartitionExpression",
            "MySQLPartitionMaxValue",
            "MySQLPartitionValue",
            "MySQLSubpartitionStrategy",
            "MySQLSubpartitionClause",
            "MySQLAddSubpartitionHelper",
        ]:
            assert hasattr(ddl, name), name
            assert name in ddl.__all__
