# tests/rhosocial/activerecord_mysql_test/feature/backend/execute/query/test_typed_expression_roundtrip.py
"""Typed expression round trips through the MySQL backend.

Each case builds a QueryStatement from typed nodes, checks the rendered SQL,
and then runs it against a real MySQL server (EXPLAIN and, where a result set
is expected, fetch_all).  Sync and async paths are mirrored.
"""

import pytest
import pytest_asyncio
from rhosocial.activerecord.backend.expression import (
    AllColumnsWildcard,
    Column,
    ComparisonPredicate,
    FunctionCall,
    Parameter,
    QueryStatement,
    current_timestamp,
    now,
)
from rhosocial.activerecord.backend.expression.objects import Table
from rhosocial.activerecord.backend.expression.query_parts import WhereClause
from rhosocial.activerecord.backend.expression.sources import NamedRelationRef

from rhosocial.activerecord.backend.impl.mysql.explain import MySQLExplainResult

# ---------------------------------------------------------------------------
# Schema helpers
# ---------------------------------------------------------------------------

_SETUP_SQL = """
    DROP TABLE IF EXISTS typed_roundtrip;

    CREATE TABLE typed_roundtrip (
        id          INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
        label       VARCHAR(20)  NOT NULL,
        created_at  DATETIME     DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB;

    INSERT INTO typed_roundtrip (label) VALUES ('bind_target_42'), ('b');
"""

_CLEANUP_SQL = """
    DROP TABLE IF EXISTS typed_roundtrip;
"""

_LABEL = "bind_target_42"
_TIMESTAMP_LABEL = "ts-row"
_FUTURE_TIMESTAMP = "2099-01-01 00:00:00"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def typed_backend(mysql_backend_single):
    """Sync backend with an isolated table for typed round trips."""
    mysql_backend_single.executescript(_SETUP_SQL)
    yield mysql_backend_single
    try:
        mysql_backend_single.executescript(_CLEANUP_SQL)
    except Exception:
        pass


@pytest_asyncio.fixture(scope="function")
async def async_typed_backend(async_mysql_backend):
    """Async backend with an isolated table for typed round trips."""
    await async_mysql_backend.executescript(_SETUP_SQL)
    yield async_mysql_backend
    try:
        await async_mysql_backend.executescript(_CLEANUP_SQL)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Shared typed building blocks
# ---------------------------------------------------------------------------


def _from_table(dialect):
    return NamedRelationRef(dialect, Table(dialect, "typed_roundtrip"))


def _select_query(dialect, condition=None, select=None):
    selected = select if select is not None else [Column(dialect, "label")]
    kwargs = {"where": WhereClause(dialect, condition=condition)} if condition is not None else {}
    return QueryStatement(dialect, select=selected, from_=_from_table(dialect), **kwargs)


def _parameter_query(dialect):
    return _select_query(
        dialect,
        condition=ComparisonPredicate(
            dialect, "=", Column(dialect, "label"), Parameter(dialect, _LABEL)
        ),
    )


def _timestamp_queries(dialect):
    """One query per current-time factory, paired with its rendered text."""
    queries = []
    for function in (now(dialect), current_timestamp(dialect)):
        rendered = function.to_sql()[0]
        query = _select_query(
            dialect,
            select=[AllColumnsWildcard(dialect)],
            condition=ComparisonPredicate(dialect, ">=", Column(dialect, "created_at"), function),
        )
        sql, params = query.to_sql()
        assert rendered in sql
        assert params == ()
        queries.append(query)
    return queries


def _function_query(dialect):
    return _select_query(
        dialect,
        select=[FunctionCall(dialect, "UPPER", Column(dialect, "label"), alias="upper_label")],
    )


def _assert_explained(result):
    assert isinstance(result, MySQLExplainResult)
    assert result.sql.upper().startswith("EXPLAIN")
    assert "typed_roundtrip" in result.sql.lower()


def _assert_one_labelled_row(rows):
    assert len(rows) == 1
    assert rows[0]["label"] == _LABEL


def _assert_timestamp_row(rows):
    assert any(row["label"] == _TIMESTAMP_LABEL for row in rows)


def _insert_timestamp_row(backend):
    backend.executescript(
        "INSERT INTO typed_roundtrip (label, created_at) "
        f"VALUES ('{_TIMESTAMP_LABEL}', '{_FUTURE_TIMESTAMP}');"
    )


async def _insert_timestamp_row_async(backend):
    await backend.executescript(
        "INSERT INTO typed_roundtrip (label, created_at) "
        f"VALUES ('{_TIMESTAMP_LABEL}', '{_FUTURE_TIMESTAMP}');"
    )


# ---------------------------------------------------------------------------
# Identifier quoting
# ---------------------------------------------------------------------------


class TestIdentifierQuotingRoundtrip:
    def test_identifier_quoting_sync(self, typed_backend):
        dialect = typed_backend.dialect
        query = _select_query(dialect)
        sql, params = query.to_sql()
        assert "`label`" in sql
        assert "`typed_roundtrip`" in sql
        assert params == ()
        _assert_explained(typed_backend.explain(query))

    @pytest.mark.asyncio
    async def test_identifier_quoting_async(self, async_typed_backend):
        dialect = async_typed_backend.dialect
        query = _select_query(dialect)
        sql, params = query.to_sql()
        assert "`label`" in sql
        assert "`typed_roundtrip`" in sql
        assert params == ()
        _assert_explained(await async_typed_backend.explain(query))


# ---------------------------------------------------------------------------
# Bound predicate
# ---------------------------------------------------------------------------


class TestParameterPredicateRoundtrip:
    def test_parameter_predicate_sync(self, typed_backend):
        dialect = typed_backend.dialect
        query = _parameter_query(dialect)
        sql, params = query.to_sql()
        assert params == (_LABEL,)
        assert _LABEL not in sql
        _assert_explained(typed_backend.explain(query))
        _assert_one_labelled_row(typed_backend.fetch_all(*query.to_sql()))

    @pytest.mark.asyncio
    async def test_parameter_predicate_async(self, async_typed_backend):
        dialect = async_typed_backend.dialect
        query = _parameter_query(dialect)
        sql, params = query.to_sql()
        assert params == (_LABEL,)
        assert _LABEL not in sql
        _assert_explained(await async_typed_backend.explain(query))
        _assert_one_labelled_row(await async_typed_backend.fetch_all(*query.to_sql()))


# ---------------------------------------------------------------------------
# Current-time function predicates
# ---------------------------------------------------------------------------


class TestTimestampFunctionPredicateRoundtrip:
    def test_timestamp_function_predicate_sync(self, typed_backend):
        dialect = typed_backend.dialect
        queries = _timestamp_queries(dialect)
        _insert_timestamp_row(typed_backend)
        for query in queries:
            _assert_explained(typed_backend.explain(query))
            _assert_timestamp_row(typed_backend.fetch_all(*query.to_sql()))

    @pytest.mark.asyncio
    async def test_timestamp_function_predicate_async(self, async_typed_backend):
        dialect = async_typed_backend.dialect
        queries = _timestamp_queries(dialect)
        await _insert_timestamp_row_async(async_typed_backend)
        for query in queries:
            _assert_explained(await async_typed_backend.explain(query))
            _assert_timestamp_row(await async_typed_backend.fetch_all(*query.to_sql()))


# ---------------------------------------------------------------------------
# Function call in SELECT
# ---------------------------------------------------------------------------


class TestFunctionCallPredicateRoundtrip:
    def test_function_call_predicate_sync(self, typed_backend):
        dialect = typed_backend.dialect
        query = _function_query(dialect)
        sql, params = query.to_sql()
        assert "UPPER" in sql
        assert "`label`" in sql
        assert params == ()
        _assert_explained(typed_backend.explain(query))
        values = [next(iter(row.values())) for row in typed_backend.fetch_all(*query.to_sql())]
        assert set(values) == {_LABEL.upper(), "B"}

    @pytest.mark.asyncio
    async def test_function_call_predicate_async(self, async_typed_backend):
        dialect = async_typed_backend.dialect
        query = _function_query(dialect)
        sql, params = query.to_sql()
        assert "UPPER" in sql
        assert "`label`" in sql
        assert params == ()
        _assert_explained(await async_typed_backend.explain(query))
        values = [
            next(iter(row.values())) for row in await async_typed_backend.fetch_all(*query.to_sql())
        ]
        assert set(values) == {_LABEL.upper(), "B"}
