# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/suggestion/test_dml_returning_suggestion.py
"""MySQL's DML-returning suggestion, offline.

MySQL has no DML ``RETURNING``, so the suggestion is a closed decision tree:
views are refused; a single-column integer database-generated primary key
reports ``LAST_INSERT_ID``; otherwise a follow-up read is only possible when a
natural or caller-supplied key exists. Every branch is asserted here without a
server.
"""

import pytest
from rhosocial.activerecord.backend.suggestion.definitions import (
    DMLReturningRequest,
    DMLReturningSuggestion,
    ObjectKind,
    PrimaryKeyShape,
    ReturningColumns,
    ReturningConsistency,
    ReturningMechanism,
    ReturningResult,
    ReturningScope,
    ReturningValueType,
)
from rhosocial.activerecord.backend.suggestion.protocols import (
    DMLReturningSuggestionSupport,
)

from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect

SUGGESTION_MODULE = (
    "rhosocial.activerecord.backend.impl.mysql.suggestion.dml_returning_suggestion"
)

INT_GENERATED_PK = PrimaryKeyShape(columns=("id",), integer=True, database_generated=True)
INT_CALLER_PK = PrimaryKeyShape(columns=("id",), integer=True, database_generated=False)
STRING_PK = PrimaryKeyShape(columns=("code",), integer=False, database_generated=False)
COMPOSITE_PK = PrimaryKeyShape(
    columns=("tenant_id", "user_id"), integer=True, database_generated=True
)


@pytest.fixture
def dialect():
    return MySQLDialect((8, 0, 0))


def _request(
    *,
    object_kind=ObjectKind.TABLE,
    primary_key=None,
    natural_key=False,
    caller_key=False,
    bulk=False,
):
    return DMLReturningRequest(
        object_kind=object_kind,
        primary_key=primary_key,
        natural_key=natural_key,
        caller_key=caller_key,
        bulk=bulk,
    )


def _assert_answer(answer, *, writable, mechanism, result, columns, value_type, scope,
                   consistency):
    assert isinstance(answer, DMLReturningSuggestion)
    assert answer.writable is writable
    assert answer.mechanism is mechanism
    assert answer.result is result
    assert answer.columns is columns
    assert answer.value_type is value_type
    assert answer.scope is scope
    assert answer.consistency is consistency


def test_protocol_and_module(dialect):
    assert isinstance(dialect, DMLReturningSuggestionSupport)
    assert MySQLDialect.suggest_dml_returning.__module__ == SUGGESTION_MODULE
    assert "impl/mysql/suggestion/" in SUGGESTION_MODULE.replace(".", "/")


def test_view_is_not_writable(dialect):
    answer = dialect.suggest_dml_returning(
        _request(object_kind=ObjectKind.VIEW, primary_key=INT_GENERATED_PK)
    )
    _assert_answer(
        answer,
        writable=False,
        mechanism=ReturningMechanism.NONE,
        result=ReturningResult.NONE,
        columns=ReturningColumns.NONE,
        value_type=ReturningValueType.NONE,
        scope=ReturningScope.NONE,
        consistency=ReturningConsistency.NONE,
    )


def test_table_without_key_is_writable_but_returns_nothing(dialect):
    answer = dialect.suggest_dml_returning(
        _request(primary_key=STRING_PK)
    )
    _assert_answer(
        answer,
        writable=True,
        mechanism=ReturningMechanism.NONE,
        result=ReturningResult.NONE,
        columns=ReturningColumns.NONE,
        value_type=ReturningValueType.NONE,
        scope=ReturningScope.NONE,
        consistency=ReturningConsistency.NONE,
    )


def test_keyless_table_without_keys_is_writable_but_returns_nothing(dialect):
    answer = dialect.suggest_dml_returning(_request())
    _assert_answer(
        answer,
        writable=True,
        mechanism=ReturningMechanism.NONE,
        result=ReturningResult.NONE,
        columns=ReturningColumns.NONE,
        value_type=ReturningValueType.NONE,
        scope=ReturningScope.NONE,
        consistency=ReturningConsistency.NONE,
    )


@pytest.mark.parametrize(
    "bulk, scope",
    [
        (False, ReturningScope.SINGLE),
        (True, ReturningScope.FIRST_OF_BATCH),
    ],
)
def test_integer_generated_pk_uses_last_insert_id(dialect, bulk, scope):
    answer = dialect.suggest_dml_returning(
        _request(primary_key=INT_GENERATED_PK, bulk=bulk)
    )
    _assert_answer(
        answer,
        writable=True,
        mechanism=ReturningMechanism.LAST_INSERT_ID,
        result=ReturningResult.SCALAR,
        columns=ReturningColumns.PRIMARY_KEY_ONLY,
        value_type=ReturningValueType.INTEGER,
        scope=scope,
        consistency=ReturningConsistency.NONE,
    )


def test_string_pk_with_natural_key_uses_follow_up(dialect):
    answer = dialect.suggest_dml_returning(
        _request(primary_key=STRING_PK, natural_key=True)
    )
    _assert_answer(
        answer,
        writable=True,
        mechanism=ReturningMechanism.FOLLOW_UP,
        result=ReturningResult.ROW,
        columns=ReturningColumns.ANY,
        value_type=ReturningValueType.ANY,
        scope=ReturningScope.SINGLE,
        consistency=ReturningConsistency.SAME_TRANSACTION,
    )


def test_integer_pk_with_caller_key_uses_follow_up(dialect):
    answer = dialect.suggest_dml_returning(
        _request(primary_key=INT_CALLER_PK, caller_key=True)
    )
    _assert_answer(
        answer,
        writable=True,
        mechanism=ReturningMechanism.FOLLOW_UP,
        result=ReturningResult.ROW,
        columns=ReturningColumns.ANY,
        value_type=ReturningValueType.ANY,
        scope=ReturningScope.SINGLE,
        consistency=ReturningConsistency.SAME_TRANSACTION,
    )


def test_composite_pk_without_key_returns_nothing(dialect):
    answer = dialect.suggest_dml_returning(_request(primary_key=COMPOSITE_PK))
    _assert_answer(
        answer,
        writable=True,
        mechanism=ReturningMechanism.NONE,
        result=ReturningResult.NONE,
        columns=ReturningColumns.NONE,
        value_type=ReturningValueType.NONE,
        scope=ReturningScope.NONE,
        consistency=ReturningConsistency.NONE,
    )


def test_composite_pk_with_caller_key_uses_follow_up(dialect):
    answer = dialect.suggest_dml_returning(
        _request(primary_key=COMPOSITE_PK, caller_key=True)
    )
    _assert_answer(
        answer,
        writable=True,
        mechanism=ReturningMechanism.FOLLOW_UP,
        result=ReturningResult.ROW,
        columns=ReturningColumns.ANY,
        value_type=ReturningValueType.ANY,
        scope=ReturningScope.SINGLE,
        consistency=ReturningConsistency.SAME_TRANSACTION,
    )


def test_keyless_table_with_natural_key_uses_follow_up(dialect):
    answer = dialect.suggest_dml_returning(_request(natural_key=True))
    _assert_answer(
        answer,
        writable=True,
        mechanism=ReturningMechanism.FOLLOW_UP,
        result=ReturningResult.ROW,
        columns=ReturningColumns.ANY,
        value_type=ReturningValueType.ANY,
        scope=ReturningScope.SINGLE,
        consistency=ReturningConsistency.SAME_TRANSACTION,
    )


def test_bulk_does_not_upgrade_follow_up_scope(dialect):
    answer = dialect.suggest_dml_returning(
        _request(primary_key=STRING_PK, natural_key=True, bulk=True)
    )
    assert answer.mechanism is ReturningMechanism.FOLLOW_UP
    assert answer.scope is ReturningScope.SINGLE
