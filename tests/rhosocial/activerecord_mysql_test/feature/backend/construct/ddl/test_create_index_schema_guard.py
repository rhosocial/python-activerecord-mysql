# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/ddl/test_create_index_schema_guard.py
"""Guard: CREATE INDEX never emits a schema-qualified index name the engine rejects.

An index is created inside its table's schema, so ``CREATE INDEX s.idx ON s.t``
is invalid on MySQL (and on most engines) even where ``DROP INDEX s.idx`` is
valid. For every installed backend dialect, rendering ``CreateIndexStatement``
with the same schema on the index and the table must either omit the schema
from the index name -- the ``ON <table>`` clause carries it -- or refuse with
``UnsupportedFeatureError``. No other outcome is acceptable.
"""

import importlib
import inspect

import pytest

from rhosocial.activerecord.backend.dialect.exceptions import UnsupportedFeatureError
from rhosocial.activerecord.backend.expression.objects import Index, Table
from rhosocial.activerecord.backend.expression.statements import CreateIndexStatement
from rhosocial.activerecord.backend.impl.dummy.dialect import DummyDialect
from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect

BACKENDS = [
    "postgres",
    "mariadb",
    "sqlserver",
    "oracle",
    "clickhouse",
    "snowflake",
    "bigquery",
    "firebird",
]


def _dialects():
    """Load every installed backend dialect, skipping absent ones.

    A backend repository runs its own suite with core and itself installed; the
    others are skipped when their package is absent.
    """
    dialects = [("dummy", DummyDialect), ("sqlite", SQLiteDialect), ("mysql", MySQLDialect)]
    for name in BACKENDS:
        try:
            module = importlib.import_module(f"rhosocial.activerecord.backend.impl.{name}.dialect")
        except ImportError:
            continue
        candidates = [
            getattr(module, attr)
            for attr in dir(module)
            if attr.endswith("Dialect")
            and inspect.isclass(getattr(module, attr))
            and getattr(module, attr).__module__ == module.__name__
        ]
        if candidates:
            dialects.append((name, candidates[0]))
    return dialects


DIALECTS = _dialects()


def _flattened(sql: str) -> str:
    """Normalise quoting and case so one assertion serves every dialect.

    SQL Server quotes with brackets and upper-cases bare names, Oracle
    upper-cases, MySQL quotes with backticks, PostgreSQL quotes with double
    quotes: the letter of the SQL differs while the question -- is the schema
    written onto the index name -- does not.
    """
    return sql.lower().replace("[", '"').replace("]", '"').replace("`", '"').replace(" ", "")


@pytest.mark.parametrize("name, dialect_class", DIALECTS, ids=[name for name, _ in DIALECTS])
def test_create_index_omits_or_refuses_the_index_schema(name, dialect_class):
    dialect = dialect_class()
    statement = CreateIndexStatement(
        dialect,
        index=Index(dialect, "idx_x", schema_name="x"),
        table=Table(dialect, "t_x", schema_name="x"),
        columns=["a"],
    )

    try:
        sql, params = statement.to_sql()
    except UnsupportedFeatureError:
        return

    flat = _flattened(sql)
    assert params == (), name
    assert '"idx_x"' in flat, name
    assert '"x"."idx_x"' not in flat, name
