# src/rhosocial/activerecord/backend/impl/mysql/suggestion/dml_returning_suggestion.py
"""MySQLDMLReturningSuggestionMixin -- mysql's insert-return policy.

MySQL has no DML ``RETURNING`` clause at any version. A single-column,
integer, database-generated primary key therefore falls back to
``LAST_INSERT_ID``; any other table can only be read back with a follow-up
``SELECT`` when the caller knows a key. This is a suggestion over engine facts,
not a capability probe, so no ``supports_last_insert_id`` switch is introduced
for it.
"""

from rhosocial.activerecord.backend.suggestion.definitions import (
    DMLReturningRequest,
    DMLReturningSuggestion,
    ObjectKind,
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


class MySQLDMLReturningSuggestionMixin(DMLReturningSuggestionSupport):
    """Suggest how an INSERT hands the new record or identity back."""

    def suggest_dml_returning(self, request: DMLReturningRequest) -> DMLReturningSuggestion:
        """Answer with mysql's only two available mechanisms.

        A view is refused outright. A table whose primary key is a single
        database-generated integer column can report that value through
        ``LAST_INSERT_ID``. Every other table has no built-in way back: it is
        writable, but a row can only be recovered by a follow-up read when a
        natural or caller-supplied key exists.
        """
        if request.object_kind is ObjectKind.VIEW:
            return DMLReturningSuggestion(
                writable=False,
                mechanism=ReturningMechanism.NONE,
                result=ReturningResult.NONE,
                columns=ReturningColumns.NONE,
                value_type=ReturningValueType.NONE,
                scope=ReturningScope.NONE,
                consistency=ReturningConsistency.NONE,
            )

        primary_key = request.primary_key
        if (
            primary_key is not None
            and len(primary_key.columns) == 1
            and primary_key.integer
            and primary_key.database_generated
        ):
            return DMLReturningSuggestion(
                writable=True,
                mechanism=ReturningMechanism.LAST_INSERT_ID,
                result=ReturningResult.SCALAR,
                columns=ReturningColumns.PRIMARY_KEY_ONLY,
                value_type=ReturningValueType.INTEGER,
                scope=(
                    ReturningScope.FIRST_OF_BATCH
                    if request.bulk
                    else ReturningScope.SINGLE
                ),
                consistency=ReturningConsistency.NONE,
            )

        if request.natural_key or request.caller_key:
            return DMLReturningSuggestion(
                writable=True,
                mechanism=ReturningMechanism.FOLLOW_UP,
                result=ReturningResult.ROW,
                columns=ReturningColumns.ANY,
                value_type=ReturningValueType.ANY,
                scope=ReturningScope.SINGLE,
                consistency=ReturningConsistency.SAME_TRANSACTION,
            )

        return DMLReturningSuggestion(
            writable=True,
            mechanism=ReturningMechanism.NONE,
            result=ReturningResult.NONE,
            columns=ReturningColumns.NONE,
            value_type=ReturningValueType.NONE,
            scope=ReturningScope.NONE,
            consistency=ReturningConsistency.NONE,
        )
