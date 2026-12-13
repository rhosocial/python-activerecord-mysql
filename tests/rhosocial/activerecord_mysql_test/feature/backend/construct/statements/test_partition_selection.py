# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/statements/test_partition_selection.py
"""MySQL's explicit partition selection in DQL/DML statements.

MySQL accepts ``PARTITION (...)`` after the table reference on SELECT,
INSERT, REPLACE, UPDATE and DELETE, and the list may name subpartitions.
There is no ``PARTITION FOR`` form.
"""

import pytest

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression import (
    DeleteStatement,
    InsertStatement,
    NumericColumn,
    Parameter,
    QueryStatement,
    UpdateStatement,
    ValuesSource,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.query_parts import PartitionSelection
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect


class TestMySQLPartitionSelection:
    """The shared clause rendered with MySQL's quoting and placeholders."""

    @staticmethod
    def _table(dialect: MySQLDialect) -> Table:
        return Table(dialect, "orders")

    def test_select_partition(self, mysql_dialect: MySQLDialect):
        selection = PartitionSelection(mysql_dialect, names=("p0", "p1"))
        source = NamedRelationRef(
            mysql_dialect, self._table(mysql_dialect), partition=selection
        )
        sql, params = QueryStatement(
            mysql_dialect, select=[NumericColumn(mysql_dialect, "id")], from_=source
        ).to_sql()
        assert sql == "SELECT `id` FROM `orders` PARTITION (`p0`, `p1`)"
        assert params == ()

    def test_select_partition_precedes_alias(self, mysql_dialect: MySQLDialect):
        selection = PartitionSelection(mysql_dialect, names=("p0",))
        source = NamedRelationRef(
            mysql_dialect,
            self._table(mysql_dialect),
            partition=selection,
            alias="o",
        )
        sql, _ = QueryStatement(
            mysql_dialect, select=[NumericColumn(mysql_dialect, "id")], from_=source
        ).to_sql()
        assert sql == "SELECT `id` FROM `orders` PARTITION (`p0`) AS `o`"

    def test_insert_partition(self, mysql_dialect: MySQLDialect):
        selection = PartitionSelection(mysql_dialect, names=("p0",))
        sql, params = InsertStatement(
            mysql_dialect,
            into=self._table(mysql_dialect),
            source=ValuesSource(mysql_dialect, values_list=[[Parameter(mysql_dialect, 1)]]),
            partition=selection,
        ).to_sql()
        assert sql == "INSERT INTO `orders` PARTITION (`p0`) VALUES (%s)"
        assert params == (1,)

    def test_insert_partition_precedes_columns(self, mysql_dialect: MySQLDialect):
        selection = PartitionSelection(mysql_dialect, names=("p0",))
        sql, _ = InsertStatement(
            mysql_dialect,
            into=self._table(mysql_dialect),
            source=ValuesSource(mysql_dialect, values_list=[[Parameter(mysql_dialect, 1)]]),
            columns=["payload"],
            partition=selection,
        ).to_sql()
        assert sql == "INSERT INTO `orders` PARTITION (`p0`) (`payload`) VALUES (%s)"

    def test_update_partition(self, mysql_dialect: MySQLDialect):
        selection = PartitionSelection(mysql_dialect, names=("p0",))
        sql, params = UpdateStatement(
            mysql_dialect,
            table=self._table(mysql_dialect),
            assignments={"payload": Parameter(mysql_dialect, "x")},
            where=NumericColumn(mysql_dialect, "id") == Parameter(mysql_dialect, 1),
            partition=selection,
        ).to_sql()
        assert (
            sql == "UPDATE `orders` PARTITION (`p0`) SET `payload` = %s WHERE `id` = %s"
        )
        assert params == ("x", 1)

    def test_delete_partition(self, mysql_dialect: MySQLDialect):
        selection = PartitionSelection(mysql_dialect, names=("p0",))
        sql, params = DeleteStatement(
            mysql_dialect,
            tables=self._table(mysql_dialect),
            where=NumericColumn(mysql_dialect, "id") == Parameter(mysql_dialect, 1),
            partition=selection,
        ).to_sql()
        assert sql == "DELETE FROM `orders` PARTITION (`p0`) WHERE `id` = %s"
        assert params == (1,)

    def test_subpartition_names_are_allowed(self, mysql_dialect: MySQLDialect):
        selection = PartitionSelection(
            mysql_dialect, names=("p0sp0",), subpartition=True
        )
        sql, _ = DeleteStatement(
            mysql_dialect, tables=self._table(mysql_dialect), partition=selection
        ).to_sql()
        assert sql == "DELETE FROM `orders` SUBPARTITION (`p0sp0`)"

    def test_partition_for_is_refused(self, mysql_dialect: MySQLDialect):
        selection = PartitionSelection(
            mysql_dialect, for_key=(Parameter(mysql_dialect, 1),)
        )
        with pytest.raises(UnsupportedFeatureError, match="PARTITION FOR"):
            DeleteStatement(
                mysql_dialect, tables=self._table(mysql_dialect), partition=selection
            ).to_sql()

    def test_multi_table_delete_with_partition_is_refused(
        self, mysql_dialect: MySQLDialect
    ):
        selection = PartitionSelection(mysql_dialect, names=("p0",))
        with pytest.raises(ValueError, match="addresses one table"):
            DeleteStatement(
                mysql_dialect,
                tables=[Table(mysql_dialect, "a"), Table(mysql_dialect, "b")],
                partition=selection,
            ).to_sql()
