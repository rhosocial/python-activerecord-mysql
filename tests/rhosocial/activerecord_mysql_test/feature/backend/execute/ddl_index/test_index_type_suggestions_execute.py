# tests/rhosocial/activerecord_mysql_test/feature/backend/execute/ddl_index/test_index_type_suggestions_execute.py
"""A live server accepts the suggested index types as CREATE INDEX clauses.

Rendering is not acceptance: the statements are built from
``dialect.suggest_index_types()``, executed, and the stored index type is read
back from ``SHOW INDEX``. ``BTREE`` runs on InnoDB (the recommended engine);
``HASH`` runs on a MEMORY table, because InnoDB accepts the clause but silently
builds a BTREE -- MEMORY is the engine that actually stores a hash index.
"""

from rhosocial.activerecord.backend.expression import (
    ColumnConstraint,
    ColumnDefinition,
    ColumnPrimaryKeyConstraint,
    CreateIndexStatement,
    CreateTableStatement,
    DropIndexStatement,
    DropTableStatement,
)
from rhosocial.activerecord.backend.expression.objects import Index, Table
from rhosocial.activerecord.backend.expression.types import IntegerType, VarCharType
from rhosocial.activerecord.backend.suggestion import IndexTypeVerdict

from rhosocial.activerecord.backend.impl.mysql.expression import MySQLCreateTableOptions

_PROBE_TABLE = "_probe_index_type_suggestion"
_PROBE_COLUMN = "name"
_INDEX_NAME = "idx_probe_index_type"


def _drop_index(backend, dialect, table):
    backend.execute(*DropIndexStatement(dialect, Index(dialect, _INDEX_NAME), table).to_sql())


def _create_table(dialect, engine=None):
    options = MySQLCreateTableOptions(dialect, engine=engine) if engine else None
    return CreateTableStatement(
        dialect,
        Table(dialect, _PROBE_TABLE),
        [
            ColumnDefinition(
                dialect,
                "id",
                IntegerType(dialect),
                constraints=[ColumnConstraint(dialect, branch=ColumnPrimaryKeyConstraint(dialect))],
            ),
            ColumnDefinition(dialect, _PROBE_COLUMN, VarCharType(dialect, 50)),
        ],
        table_options=options,
    )


def _run_index_type(backend, index_type, engine=None):
    """Create the probe table and index, then read the stored index type back."""
    dialect = backend.dialect
    table = Table(dialect, _PROBE_TABLE)
    create_table = _create_table(dialect, engine=engine)

    try:
        backend.execute(*DropTableStatement(dialect, table, if_exists=True).to_sql())
        backend.execute(*create_table.to_sql())

        suggestion = dialect.suggest_index_types()
        assert suggestion.verdict(index_type) is IndexTypeVerdict.LISTED

        create_index = CreateIndexStatement(
            dialect,
            index=Index(dialect, _INDEX_NAME),
            table=table,
            columns=[_PROBE_COLUMN],
            index_type=index_type,
        )
        sql, params = create_index.to_sql()
        assert f"USING {index_type}" in sql
        assert sql.endswith(f"(`{_PROBE_COLUMN}`) USING {index_type}")
        backend.execute(sql, params)

        result = backend.execute(
            "SHOW INDEX FROM `" + _PROBE_TABLE + "` WHERE Key_name = %s",
            (_INDEX_NAME,),
        )
        assert len(result.data) == 1, result.data
        assert result.data[0]["Index_type"] == index_type

        _drop_index(backend, dialect, table)
        backend.execute(*DropTableStatement(dialect, table, if_exists=True).to_sql())
    finally:
        try:
            _drop_index(backend, dialect, table)
        except Exception:
            pass
        backend.execute(*DropTableStatement(dialect, table, if_exists=True).to_sql())


def test_suggested_btree_index_is_accepted_by_innodb(mysql_backend_single):
    _run_index_type(mysql_backend_single, "BTREE")


def test_suggested_hash_index_is_accepted_by_memory_engine(mysql_backend_single):
    # MEMORY is the engine that stores a real HASH index; asking InnoDB for
    # HASH succeeds but produces a BTREE, which would not prove the suggestion.
    _run_index_type(mysql_backend_single, "HASH", engine="MEMORY")
