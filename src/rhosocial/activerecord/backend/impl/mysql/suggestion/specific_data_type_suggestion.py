# src/rhosocial/activerecord/backend/impl/mysql/suggestion/specific_data_type_suggestion.py
"""MySQL's extra data-type suggestions: none, stated as an empty answer.

Every Python type the framework models is answered by the committed table, and
the MySQL-only type families are reached through ``mysql_``-namespaced classes
rather than a separate annotation. There is therefore no backend-owned extra
type whose declaration a caller would have to be told about here. An empty
table is a legitimate ``satisfied/absent`` answer, not a structural skip.
"""

from rhosocial.activerecord.backend.suggestion.definitions.data_types import (
    SpecificDataTypeRequest,
    SpecificDataTypeSuggestion,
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
_DEFAULT_SPECIFIC_DATA_TYPE_REQUEST = SpecificDataTypeRequest()


class MySQLSpecificDataTypeSuggestionMixin:
    """No backend-owned specific data types."""

    def suggest_specific_data_types(
        self, request: SpecificDataTypeRequest = _DEFAULT_SPECIFIC_DATA_TYPE_REQUEST
    ) -> SpecificDataTypeSuggestion:
        """Answer with an empty, satisfied table: MySQL has no extra value classes."""
        return SpecificDataTypeSuggestion(
            SuggestionAnswerStatus.SATISFIED,
            SuggestionValueState.ABSENT,
            {},
            property_reports=type_property_reports(
                request.requested, request.requested
            ),
        )


__all__ = ["MySQLSpecificDataTypeSuggestionMixin"]
