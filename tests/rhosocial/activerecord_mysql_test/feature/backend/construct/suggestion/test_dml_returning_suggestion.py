# tests/rhosocial/activerecord_mysql_test/feature/backend/construct/suggestion/test_dml_returning_suggestion.py
"""MySQL's DML-returning suggestion, offline.

MySQL has no DML ``RETURNING``, so the suggestion is a closed decision tree:
views are refused; an INSERT with a single-column integer database-generated
primary key reports ``LAST_INSERT_ID``; an INSERT otherwise reads back by a
caller or natural key. UPDATE reads after the write, by the caller key or the
write predicate; DELETE reads before the write, because the row disappears
afterwards, and that pre-read takes a row lock. Every follow-up shares the
write's transaction. Every branch is asserted here without a server.
"""

import pytest
from rhosocial.activerecord.backend.suggestion.definitions import (
    BatchKeyLayout,
    DMLOperation,
    DMLReturningRequest,
    DMLReturningSuggestion,
    FollowUpKeySource,
    FollowUpLock,
    FollowUpTiming,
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
from rhosocial.activerecord.base.bulk_operations import _first_generated_key

from rhosocial.activerecord.backend.impl.mysql.dialect import MySQLDialect

SUGGESTION_MODULE = "rhosocial.activerecord.backend.impl.mysql.suggestion.dml_returning_suggestion"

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
    operation=DMLOperation.INSERT,
):
    return DMLReturningRequest(
        object_kind=object_kind,
        primary_key=primary_key,
        natural_key=natural_key,
        caller_key=caller_key,
        bulk=bulk,
        operation=operation,
    )


def _assert_answer(
    answer,
    *,
    writable,
    mechanism,
    result,
    columns,
    value_type,
    scope,
    consistency,
):
    assert isinstance(answer, DMLReturningSuggestion)
    assert answer.writable is writable
    assert answer.mechanism is mechanism
    assert answer.result is result
    assert answer.columns is columns
    assert answer.value_type is value_type
    assert answer.scope is scope
    assert answer.consistency is consistency
    if mechanism is ReturningMechanism.FOLLOW_UP:
        assert answer.follow_up is not None
        assert answer.follow_up.scope is ReturningScope.SINGLE
        assert answer.follow_up.consistency is consistency
    else:
        assert answer.follow_up is None


def _assert_follow_up(answer, *, timing, key_source, consistency, lock=FollowUpLock.NONE):
    _assert_answer(
        answer,
        writable=True,
        mechanism=ReturningMechanism.FOLLOW_UP,
        result=ReturningResult.ROW,
        columns=ReturningColumns.ANY,
        value_type=ReturningValueType.ANY,
        scope=ReturningScope.SINGLE,
        consistency=consistency,
    )
    assert answer.follow_up.timing is timing
    assert answer.follow_up.key_source is key_source
    assert answer.follow_up.lock is lock


def test_protocol_and_module(dialect):
    assert isinstance(dialect, DMLReturningSuggestionSupport)
    assert MySQLDialect.suggest_dml_returning.__module__ == SUGGESTION_MODULE
    assert "impl/mysql/suggestion/" in SUGGESTION_MODULE.replace(".", "/")


@pytest.mark.parametrize(
    "operation",
    [DMLOperation.INSERT, DMLOperation.UPDATE, DMLOperation.DELETE],
    ids=["insert", "update", "delete"],
)
def test_view_is_not_writable(dialect, operation):
    answer = dialect.suggest_dml_returning(
        _request(object_kind=ObjectKind.VIEW, primary_key=INT_GENERATED_PK, operation=operation)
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


@pytest.mark.parametrize(
    "primary_key",
    [STRING_PK, COMPOSITE_PK, None],
    ids=["string", "composite", "keyless"],
)
def test_insert_without_a_key_is_writable_but_returns_nothing(dialect, primary_key):
    answer = dialect.suggest_dml_returning(_request(primary_key=primary_key))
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
def test_insert_integer_generated_pk_uses_last_insert_id(dialect, bulk, scope):
    answer = dialect.suggest_dml_returning(_request(primary_key=INT_GENERATED_PK, bulk=bulk))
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
    assert answer.batch_keys is BatchKeyLayout.NONE
    assert answer.batch_key_step == 1


@pytest.mark.parametrize("step", [1, 2, 5], ids=["one", "two", "five"])
def test_a_bulk_insert_derives_the_rest_at_the_session_step(dialect, step):
    dialect.set_server_parameters({"auto_increment_increment": str(step)})

    answer = dialect.suggest_dml_returning(_request(primary_key=INT_GENERATED_PK, bulk=True))

    assert answer.scope is ReturningScope.FIRST_OF_BATCH
    assert answer.batch_keys is BatchKeyLayout.FROM_FIRST
    assert answer.batch_key_step == step


def test_a_bulk_insert_claims_no_layout_without_a_session_step(dialect):
    """No session was read, so the increment is unknown -- it is not assumed."""
    answer = dialect.suggest_dml_returning(_request(primary_key=INT_GENERATED_PK, bulk=True))

    assert answer.batch_keys is BatchKeyLayout.NONE
    assert answer.batch_key_step == 1


def test_the_session_step_is_read_from_the_recorded_parameters(dialect):
    assert dialect.auto_increment_increment() is None

    dialect.set_server_parameters({"auto_increment_increment": "3"})

    assert dialect.auto_increment_increment() == 3


@pytest.mark.parametrize(
    "recorded",
    ["", "zero", "0", "-2"],
    ids=["empty", "text", "zero", "negative"],
)
def test_an_unusable_session_step_is_not_a_step(dialect, recorded):
    dialect.set_server_parameters({"auto_increment_increment": recorded})

    assert dialect.auto_increment_increment() is None
    answer = dialect.suggest_dml_returning(_request(primary_key=INT_GENERATED_PK, bulk=True))
    assert answer.batch_keys is BatchKeyLayout.NONE


class _Record:
    def __init__(self, value=None):
        self.id = value


def test_a_mixed_explicit_key_breaks_the_consecutive_layout(dialect):
    """One supplied id inside the batch means the reported first key implies nothing."""
    dialect.set_server_parameters({"auto_increment_increment": "1"})
    plan = dialect.suggest_dml_returning(_request(primary_key=INT_GENERATED_PK, bulk=True))
    assert plan.batch_keys is BatchKeyLayout.FROM_FIRST

    pure = [_Record(), _Record(), _Record()]
    assert _first_generated_key(plan, 10, 3, pure, "id") == 10
    mixed = [_Record(7), _Record(), _Record()]
    assert _first_generated_key(plan, 10, 3, mixed, "id") is None


def test_insert_string_pk_with_natural_key_reads_after_the_write(dialect):
    answer = dialect.suggest_dml_returning(_request(primary_key=STRING_PK, natural_key=True))
    _assert_follow_up(
        answer,
        timing=FollowUpTiming.AFTER_WRITE,
        key_source=FollowUpKeySource.NATURAL_KEY,
        consistency=ReturningConsistency.SAME_TRANSACTION,
    )


def test_insert_integer_pk_with_caller_key_reads_after_the_write(dialect):
    answer = dialect.suggest_dml_returning(_request(primary_key=INT_CALLER_PK, caller_key=True))
    _assert_follow_up(
        answer,
        timing=FollowUpTiming.AFTER_WRITE,
        key_source=FollowUpKeySource.PRIMARY_KEY,
        consistency=ReturningConsistency.SAME_TRANSACTION,
    )


def test_insert_composite_pk_with_caller_key_reads_after_the_write(dialect):
    answer = dialect.suggest_dml_returning(_request(primary_key=COMPOSITE_PK, caller_key=True))
    _assert_follow_up(
        answer,
        timing=FollowUpTiming.AFTER_WRITE,
        key_source=FollowUpKeySource.PRIMARY_KEY,
        consistency=ReturningConsistency.SAME_TRANSACTION,
    )


def test_insert_keyless_table_with_natural_key_reads_after_the_write(dialect):
    answer = dialect.suggest_dml_returning(_request(natural_key=True))
    _assert_follow_up(
        answer,
        timing=FollowUpTiming.AFTER_WRITE,
        key_source=FollowUpKeySource.NATURAL_KEY,
        consistency=ReturningConsistency.SAME_TRANSACTION,
    )


def test_insert_prefers_the_caller_key_over_a_natural_key(dialect):
    answer = dialect.suggest_dml_returning(
        _request(primary_key=STRING_PK, natural_key=True, caller_key=True)
    )
    _assert_follow_up(
        answer,
        timing=FollowUpTiming.AFTER_WRITE,
        key_source=FollowUpKeySource.PRIMARY_KEY,
        consistency=ReturningConsistency.SAME_TRANSACTION,
    )


def test_bulk_insert_does_not_upgrade_follow_up_scope(dialect):
    answer = dialect.suggest_dml_returning(
        _request(primary_key=STRING_PK, natural_key=True, bulk=True)
    )
    assert answer.mechanism is ReturningMechanism.FOLLOW_UP
    assert answer.scope is ReturningScope.SINGLE
    assert answer.follow_up.scope is ReturningScope.SINGLE


def test_update_with_caller_key_reads_after_the_write_by_primary_key(dialect):
    answer = dialect.suggest_dml_returning(
        _request(primary_key=INT_GENERATED_PK, caller_key=True, operation=DMLOperation.UPDATE)
    )
    _assert_follow_up(
        answer,
        timing=FollowUpTiming.AFTER_WRITE,
        key_source=FollowUpKeySource.PRIMARY_KEY,
        consistency=ReturningConsistency.SAME_TRANSACTION,
    )


@pytest.mark.parametrize(
    "primary_key",
    [INT_GENERATED_PK, INT_CALLER_PK, STRING_PK, None],
    ids=["generated", "caller", "string", "keyless"],
)
def test_update_without_caller_key_reuses_the_write_predicate(dialect, primary_key):
    answer = dialect.suggest_dml_returning(
        _request(primary_key=primary_key, natural_key=True, operation=DMLOperation.UPDATE)
    )
    _assert_follow_up(
        answer,
        timing=FollowUpTiming.AFTER_WRITE,
        key_source=FollowUpKeySource.WRITE_PREDICATE,
        consistency=ReturningConsistency.SAME_TRANSACTION,
    )


def test_update_never_answers_last_insert_id(dialect):
    answer = dialect.suggest_dml_returning(
        _request(primary_key=INT_GENERATED_PK, operation=DMLOperation.UPDATE)
    )
    assert answer.mechanism is not ReturningMechanism.LAST_INSERT_ID


def test_delete_with_caller_key_reads_before_the_write_by_primary_key(dialect):
    answer = dialect.suggest_dml_returning(
        _request(primary_key=INT_GENERATED_PK, caller_key=True, operation=DMLOperation.DELETE)
    )
    _assert_follow_up(
        answer,
        timing=FollowUpTiming.BEFORE_WRITE,
        key_source=FollowUpKeySource.PRIMARY_KEY,
        consistency=ReturningConsistency.SAME_TRANSACTION,
        lock=FollowUpLock.ROW,
    )


@pytest.mark.parametrize(
    "primary_key",
    [INT_GENERATED_PK, INT_CALLER_PK, STRING_PK, None],
    ids=["generated", "caller", "string", "keyless"],
)
def test_delete_without_caller_key_reads_before_the_write_by_predicate(dialect, primary_key):
    answer = dialect.suggest_dml_returning(
        _request(primary_key=primary_key, natural_key=True, operation=DMLOperation.DELETE)
    )
    _assert_follow_up(
        answer,
        timing=FollowUpTiming.BEFORE_WRITE,
        key_source=FollowUpKeySource.WRITE_PREDICATE,
        consistency=ReturningConsistency.SAME_TRANSACTION,
        lock=FollowUpLock.ROW,
    )


def test_delete_never_answers_last_insert_id(dialect):
    answer = dialect.suggest_dml_returning(
        _request(primary_key=INT_GENERATED_PK, operation=DMLOperation.DELETE)
    )
    assert answer.mechanism is not ReturningMechanism.LAST_INSERT_ID
