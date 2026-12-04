# src/rhosocial/activerecord/backend/impl/mysql/suggestion/dml_returning_suggestion.py
"""MySQLDMLReturningSuggestionMixin -- mysql's DML-return policy.

MySQL has no DML ``RETURNING`` clause at any version. A single-column,
integer, database-generated primary key therefore falls back to
``LAST_INSERT_ID``; any other insert can only be read back with a follow-up
``SELECT`` in the write's transaction. An UPDATE reads after the write, by the
caller key or the write predicate; a DELETE must read before the write, because
the row is gone afterwards, and that pre-read takes a row lock (``FOR UPDATE``
on MySQL). This is a suggestion over engine facts, not a capability probe, so
no ``supports_last_insert_id`` switch is introduced for it.
"""

from typing import Optional, Tuple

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
    SuggestionPropertyReport,
    follow_up_read,
    suggestion_property_reports,
)

_REQUESTED = ("object_kind", "primary_key", "natural_key", "caller_key", "bulk", "operation")

_NOT_EVALUATED = "not evaluated: a view is refused before this property is used"


def _reports(
    honoured,
    reasons=None,
) -> Tuple[SuggestionPropertyReport, ...]:
    return suggestion_property_reports(_REQUESTED, honoured, reasons)


_NOT_WRITABLE = DMLReturningSuggestion(
    writable=False,
    mechanism=ReturningMechanism.NONE,
    result=ReturningResult.NONE,
    columns=ReturningColumns.NONE,
    value_type=ReturningValueType.NONE,
    scope=ReturningScope.NONE,
    consistency=ReturningConsistency.NONE,
    reason="a view is not assumed writable",
    alternatives=("write to the underlying table instead",),
    property_reports=_reports(
        ("object_kind",),
        {
            "primary_key": _NOT_EVALUATED,
            "natural_key": _NOT_EVALUATED,
            "caller_key": _NOT_EVALUATED,
            "bulk": _NOT_EVALUATED,
            "operation": _NOT_EVALUATED,
        },
    ),
)

_NO_RETURN_REASON = (
    "MySQL has no DML RETURNING and the request names no generated integer key or "
    "other key to read the new row back by"
)

_NO_RETURN_ALTERNATIVES = (
    "declare a single generated integer primary key and use LAST_INSERT_ID",
    "supply a caller or natural key and read the row back with a follow-up SELECT",
)


def _has_single_generated_integer_key(primary_key: Optional[PrimaryKeyShape]) -> bool:
    """Whether ``LAST_INSERT_ID`` can stand for the new row's key."""
    if primary_key is None:
        return False
    return len(primary_key.columns) == 1 and primary_key.integer and primary_key.database_generated


def _last_insert_id_plan(
    request: DMLReturningRequest, key_step: Optional[int]
) -> DMLReturningSuggestion:
    honoured = ["object_kind", "primary_key", "bulk", "operation"]
    reasons = {}
    if request.caller_key:
        honoured.append("caller_key")
    else:
        reasons["caller_key"] = (
            "the request offers no caller-supplied key; the generated key is returned"
        )
    reasons["natural_key"] = (
        "LAST_INSERT_ID identifies the row by its generated primary key, not the natural key"
        if request.natural_key
        else "the request offers no natural key"
    )
    # LAST_INSERT_ID() reports the first generated value of a multi-row insert.
    # The rest follow from that value only at the session's known increment;
    # an unread session is not assumed to increment by 1.
    derivable = request.bulk and key_step is not None
    return DMLReturningSuggestion(
        writable=True,
        mechanism=ReturningMechanism.LAST_INSERT_ID,
        result=ReturningResult.SCALAR,
        columns=ReturningColumns.PRIMARY_KEY_ONLY,
        value_type=ReturningValueType.INTEGER,
        scope=ReturningScope.FIRST_OF_BATCH if request.bulk else ReturningScope.SINGLE,
        consistency=ReturningConsistency.NONE,
        batch_keys=BatchKeyLayout.FROM_FIRST if derivable else BatchKeyLayout.NONE,
        batch_key_step=key_step if derivable else 1,
        property_reports=_reports(honoured, reasons),
    )


def _no_return(request: DMLReturningRequest) -> DMLReturningSuggestion:
    honoured = ["object_kind", "operation"]
    reasons = {}
    if request.primary_key is None:
        reasons["primary_key"] = "the request names no primary-key shape"
    else:
        honoured.append("primary_key")
    reasons["natural_key"] = "the request offers no natural key"
    reasons["caller_key"] = "the request offers no caller-supplied key"
    if request.bulk:
        reasons["bulk"] = "no mechanism can answer the whole batch"
    else:
        honoured.append("bulk")
    return DMLReturningSuggestion(
        writable=True,
        mechanism=ReturningMechanism.NONE,
        result=ReturningResult.NONE,
        columns=ReturningColumns.NONE,
        value_type=ReturningValueType.NONE,
        scope=ReturningScope.NONE,
        consistency=ReturningConsistency.NONE,
        reason=_NO_RETURN_REASON,
        alternatives=_NO_RETURN_ALTERNATIVES,
        property_reports=_reports(honoured, reasons),
    )


def _follow_up_reports(
    request: DMLReturningRequest, key_source: FollowUpKeySource
) -> Tuple[SuggestionPropertyReport, ...]:
    honoured = ["object_kind", "operation"]
    reasons = {}
    if request.primary_key is None:
        reasons["primary_key"] = "the request names no primary-key shape"
    elif key_source is FollowUpKeySource.PRIMARY_KEY:
        honoured.append("primary_key")
    else:
        reasons["primary_key"] = "the follow-up reads by another key, not the primary key"
    if request.caller_key:
        honoured.append("caller_key")
    elif key_source is FollowUpKeySource.NATURAL_KEY:
        reasons["caller_key"] = (
            "the request offers no caller-supplied key; the natural key identifies the row"
        )
    else:
        reasons["caller_key"] = (
            "the request offers no caller-supplied key; the write predicate identifies the row"
        )
    if key_source is FollowUpKeySource.NATURAL_KEY:
        honoured.append("natural_key")
    elif request.natural_key:
        reasons["natural_key"] = (
            "the caller-supplied primary key takes precedence over the natural key"
        )
    else:
        reasons["natural_key"] = "the request offers no natural key"
    if request.bulk:
        reasons["bulk"] = "the follow-up reads one row at a time, not a batch"
    else:
        honoured.append("bulk")
    return _reports(honoured, reasons)


def _follow_up_plan(
    request: DMLReturningRequest,
    key_source: FollowUpKeySource,
    *,
    timing: FollowUpTiming,
) -> DMLReturningSuggestion:
    """Build a single-row follow-up recipe.

    The read shares the write's transaction, so it observes the version the
    write produced. A before-write read (the DELETE pre-read) also takes a row
    lock, because another transaction can replace the row between the read and
    the delete.
    """
    lock = FollowUpLock.ROW if timing is FollowUpTiming.BEFORE_WRITE else FollowUpLock.NONE
    return DMLReturningSuggestion(
        writable=True,
        mechanism=ReturningMechanism.FOLLOW_UP,
        result=ReturningResult.ROW,
        columns=ReturningColumns.ANY,
        value_type=ReturningValueType.ANY,
        scope=ReturningScope.SINGLE,
        consistency=ReturningConsistency.SAME_TRANSACTION,
        follow_up=follow_up_read(
            key_source,
            timing=timing,
            consistency=ReturningConsistency.SAME_TRANSACTION,
            lock=lock,
        ),
        property_reports=_follow_up_reports(request, key_source),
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
                return _last_insert_id_plan(request, self.auto_increment_increment())
            key_source = _insert_follow_up_key(request)
            if key_source is not None:
                return _follow_up_plan(request, key_source, timing=FollowUpTiming.AFTER_WRITE)
            return _no_return(request)

        if request.operation is DMLOperation.UPDATE:
            key_source = (
                FollowUpKeySource.PRIMARY_KEY
                if request.caller_key
                else FollowUpKeySource.WRITE_PREDICATE
            )
            return _follow_up_plan(request, key_source, timing=FollowUpTiming.AFTER_WRITE)

        key_source = (
            FollowUpKeySource.PRIMARY_KEY
            if request.caller_key
            else FollowUpKeySource.WRITE_PREDICATE
        )
        return _follow_up_plan(request, key_source, timing=FollowUpTiming.BEFORE_WRITE)


__all__ = ["MySQLDMLReturningSuggestionMixin"]
