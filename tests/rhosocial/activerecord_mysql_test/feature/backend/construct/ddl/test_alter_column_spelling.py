# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/ddl/test_alter_column_spelling.py
"""The shared ``AlterColumnAction`` node versus MySQL's own spelling.

MySQL changes a column's type with ``MODIFY COLUMN`` and the complete column
definition; the SQL-standard ``ALTER COLUMN ... SET DATA TYPE`` is not its
grammar (measured on MySQL 9.7: syntax error near ``DATA TYPE``). The shared
node carries only the new type, so MySQL's formatter refuses it rather than
losing nullability and defaults. ``supports_alter_column_type`` answers False
for that node; the alter-table suggestion reaches the feature through
``ModifyColumnAction``.

Defaults are different: MySQL does accept ``ALTER COLUMN c SET DEFAULT`` /
``DROP DEFAULT`` (measured on 9.7), so that probe answers True.
"""

import pytest

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.statements import (
    AlterColumnAction,
    AlterTableStatement,
    ColumnAlterOperation,
    ColumnDefinition,
    ModifyColumnAction,
)
from rhosocial.activerecord.backend.expression.types import IntegerType
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect


def test_standard_type_change_is_refused():
    dialect = MySQLDialect()
    action = AlterColumnAction(
        dialect,
        "c",
        ColumnAlterOperation.SET_DATA_TYPE,
        new_value=IntegerType(dialect),
    )
    with pytest.raises(UnsupportedFeatureError):
        AlterTableStatement(dialect, Table(dialect, "t"), action).to_sql()


def test_modify_column_is_the_type_change_spelling():
    dialect = MySQLDialect()
    action = ModifyColumnAction(dialect, ColumnDefinition(dialect, "c", IntegerType(dialect)))
    sql, _ = AlterTableStatement(dialect, Table(dialect, "t"), action).to_sql()
    assert sql == "ALTER TABLE `t` MODIFY COLUMN `c` INT"


def test_capability_probes_name_the_spellings():
    dialect = MySQLDialect()
    assert dialect.supports_alter_column_type() is False
    assert dialect.supports_alter_column_default() is True
    assert dialect.supports_modify_column() is True


def test_set_default_is_rendered():
    dialect = MySQLDialect()
    action = AlterColumnAction(
        dialect, "c", ColumnAlterOperation.SET_DEFAULT, new_value=7
    )
    sql, _ = AlterTableStatement(dialect, Table(dialect, "t"), action).to_sql()
    assert sql == "ALTER TABLE `t` ALTER COLUMN `c` SET DEFAULT 7"
