# tests/rhosocial/activerecord_mysql_test/feature/backend/execute/ddl_table/test_table_option_suggestions_execute.py
"""A live server accepts the engine/encoding suggestions as table options.

Rendering is not acceptance: the CREATE TABLE built from
``MySQLCreateTableOptions.recommended(dialect)`` is executed, the server's
stored ENGINE and collation are read back from ``information_schema``, and the
table is dropped. That proves the recommended spelling is one the server
actually accepts, not merely one the formatter can produce.
"""

from rhosocial.activerecord.backend.expression import (
    ColumnConstraint,
    ColumnDefinition,
    ColumnPrimaryKeyConstraint,
    CreateTableStatement,
    DropTableStatement,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.types import IntegerType

from rhosocial.activerecord.backend.impl.mysql.expression import MySQLCreateTableOptions


def test_recommended_options_are_accepted_by_the_server(mysql_backend):
    dialect = mysql_backend.dialect
    engine = dialect.suggest_storage_engine().selected
    encoding = dialect.suggest_text_encoding().selected
    table = Table(dialect, "_probe_suggested_options")
    create = CreateTableStatement(
        dialect,
        table,
        [
            ColumnDefinition(
                dialect,
                "id",
                IntegerType(dialect),
                constraints=[ColumnConstraint(dialect, branch=ColumnPrimaryKeyConstraint(dialect))],
            )
        ],
        table_options=MySQLCreateTableOptions.recommended(dialect),
    )
    sql, params = create.to_sql()

    # The statement must carry the recommended values; acceptance without
    # them would confirm nothing about the suggestions.
    assert f"ENGINE='{engine.engine}'" in sql
    assert f"DEFAULT CHARSET='{encoding.charset}'" in sql
    assert f"COLLATE='{encoding.collation}'" in sql

    try:
        mysql_backend.execute(sql, params)
        result = mysql_backend.execute(
            "SELECT ENGINE, TABLE_COLLATION FROM information_schema.tables "
            "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s",
            (table.name,),
        )
        assert len(result.data) == 1, result.data
        row = result.data[0]
        assert row["ENGINE"] == engine.engine
        assert row["TABLE_COLLATION"] == encoding.collation
    finally:
        mysql_backend.execute(*DropTableStatement(dialect, table, if_exists=True).to_sql())
