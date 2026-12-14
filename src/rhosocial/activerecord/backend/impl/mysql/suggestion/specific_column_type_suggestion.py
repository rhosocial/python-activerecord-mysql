# src/rhosocial/activerecord/backend/impl/mysql/suggestion/specific_column_type_suggestion.py
"""MySQL's extra column-class suggestions: none, stated as an empty answer.

The answer is deliberately empty: every Python type this backend models has an
entry in the framework-committed table, so there is no MySQL-exclusive value
type whose column class a caller would have to be told about separately. An
empty table is a legitimate ``satisfied/absent`` answer, not a structural skip.
"""

from rhosocial.activerecord.backend.suggestion.definitions.column_types import (
    SpecificColumnTypeRequest,
    SpecificColumnTypeSuggestion,
)
from rhosocial.activerecord.backend.suggestion.definitions.state import (
    SuggestionAnswerStatus,
    SuggestionValueState,
)
from rhosocial.activerecord.backend.suggestion.definitions.type_suggestion import (
    type_property_reports,
)

#: One immutable default: the request is frozen, so sharing it as a parameter
#: default is safe and the signature stays free of a call.
_DEFAULT_SPECIFIC_COLUMN_TYPE_REQUEST = SpecificColumnTypeRequest()


class MySQLSpecificColumnTypeSuggestionMixin:
    """No backend-owned specific column types."""

    def suggest_specific_column_types(
        self,
        request: SpecificColumnTypeRequest = _DEFAULT_SPECIFIC_COLUMN_TYPE_REQUEST,
    ) -> SpecificColumnTypeSuggestion:
        """Answer with an empty, satisfied table: MySQL has no extra value types."""
        return SpecificColumnTypeSuggestion(
            SuggestionAnswerStatus.SATISFIED,
            SuggestionValueState.ABSENT,
            {},
            property_reports=type_property_reports(
                request.requested, request.requested
            ),
        )


__all__ = ["MySQLSpecificColumnTypeSuggestionMixin"]
