# src/rhosocial/activerecord/backend/impl/mysql/suggestion/dml_returning_suggestion.py
"""MySQLDMLReturningSuggestionMixin -- mysql's DML-return policy.

MySQL has no DML ``RETURNING`` clause at any version. A single-column,
integer, database-generated primary key therefore falls back to
``LAST_INSERT_ID``; any other insert can only be read back with a follow-up
``SELECT``. An UPDATE reads after the write, by the caller key or the write
predicate; a DELETE must read before the write, because the row is gone
afterwards. This is a suggestion over engine facts, not a capability probe, so
no ``supports_last_insert_id`` switch is introduced for it.
"""

from typing import Optional

from rhosocial.activerecord.backend.suggestion.definitions import (
    DMLOperation,
    DMLReturningRequest,
    DMLReturningSuggestion,
    FollowUpKeySource,
    FollowUpTiming,
    ObjectKind,
    PrimaryKeyShape,
    ReturningColumns,
    ReturningConsistency,
    ReturningMechanism,
    ReturningResult,
    ReturningScope,
    ReturningValueType,
    follow_up_read,
)

_NOT_WRITABLE = DMLReturningSuggestion(
    writable=False,
    mechanism=ReturningMechanism.NONE,
    result=ReturningResult.NONE,
    columns=ReturningColumns.NONE,
    value_type=ReturningValueType.NONE,
    scope=ReturningScope.NONE,
    consistency=ReturningConsistency.NONE,
)

_NO_RETURN = DMLReturningSuggestion(
    writable=True,
    mechanism=ReturningMechanism.NONE,
    result=ReturningResult.NONE,
    columns=ReturningColumns.NONE,
    value_type=ReturningValueType.NONE,
    scope=ReturningScope.NONE,
    consistency=ReturningConsistency.NONE,
)


def _has_single_generated_integer_key(primary_key: Optional[PrimaryKeyShape]) -> bool:
    """Whether ``LAST_INSERT_ID`` can stand for the new row's key."""
    if primary_key is None:
        return False
    return len(primary_key.columns) == 1 and primary_key.integer and primary_key.database_generated


def _last_insert_id_plan(bulk: bool) -> DMLReturningSuggestion:
    return DMLReturningSuggestion(
        writable=True,
        mechanism=ReturningMechanism.LAST_INSERT_ID,
        result=ReturningResult.SCALAR,
        columns=ReturningColumns.PRIMARY_KEY_ONLY,
        value_type=ReturningValueType.INTEGER,
        scope=ReturningScope.FIRST_OF_BATCH if bulk else ReturningScope.SINGLE,
        consistency=ReturningConsistency.NONE,
    )


def _follow_up_plan(
    key_source: FollowUpKeySource, *, timing: FollowUpTiming
) -> DMLReturningSuggestion:
    """Build a single-row follow-up recipe.

    An after-write read only needs the same session to see the write, while a
    before-write read must be pinned to the same transaction as the delete.
    """
    consistency = (
        ReturningConsistency.SAME_TRANSACTION
        if timing is FollowUpTiming.BEFORE_WRITE
        else ReturningConsistency.SAME_SESSION
    )
    return DMLReturningSuggestion(
        writable=True,
        mechanism=ReturningMechanism.FOLLOW_UP,
        result=ReturningResult.ROW,
        columns=ReturningColumns.ANY,
        value_type=ReturningValueType.ANY,
        scope=ReturningScope.SINGLE,
        consistency=consistency,
        follow_up=follow_up_read(key_source, timing=timing, consistency=consistency),
    )


def _insert_follow_up_key(request: DMLReturningRequest) -> Optional[FollowUpKeySource]:
    if request.caller_key:
        return FollowUpKeySource.PRIMARY_KEY
    if request.natural_key:
        return FollowUpKeySource.NATURAL_KEY
    return None


class MySQLDMLReturningSuggestionMixin:
    """Suggest how a write hands an affected row or identity back."""

    def suggest_dml_returning(self, request: DMLReturningRequest) -> DMLReturningSuggestion:
        """Answer with mysql's available mechanisms for the operation.

        A view is refused outright. MySQL never returns a row with the
        statement, so the answer is either an identity value, a follow-up read,
        or nothing.
        """
        if request.object_kind is ObjectKind.VIEW:
            return _NOT_WRITABLE

        if request.operation is DMLOperation.INSERT:
            if _has_single_generated_integer_key(request.primary_key):
                return _last_insert_id_plan(request.bulk)
            key_source = _insert_follow_up_key(request)
            if key_source is not None:
                return _follow_up_plan(key_source, timing=FollowUpTiming.AFTER_WRITE)
            return _NO_RETURN

        if request.operation is DMLOperation.UPDATE:
            key_source = (
                FollowUpKeySource.PRIMARY_KEY
                if request.caller_key
                else FollowUpKeySource.WRITE_PREDICATE
            )
            return _follow_up_plan(key_source, timing=FollowUpTiming.AFTER_WRITE)

        key_source = (
            FollowUpKeySource.PRIMARY_KEY
            if request.caller_key
            else FollowUpKeySource.WRITE_PREDICATE
        )
        return _follow_up_plan(key_source, timing=FollowUpTiming.BEFORE_WRITE)


__all__ = ["MySQLDMLReturningSuggestionMixin"]
