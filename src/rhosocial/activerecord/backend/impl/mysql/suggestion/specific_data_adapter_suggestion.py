# src/rhosocial/activerecord/backend/impl/mysql/suggestion/specific_data_adapter_suggestion.py
"""MySQL's extra adapter suggestions: none, stated as an empty answer.

The answer is deliberately empty: every adapter this backend ships is a
neutral or portable type, so there is no MySQL-exclusive Python value type
whose adapter a caller would have to be told about separately. An empty table
is a legitimate ``satisfied/absent`` answer, not a structural skip.
"""

from rhosocial.activerecord.backend.suggestion.definitions.data_adapters import (
    SpecificDataAdapterRequest,
    SpecificDataAdapterSuggestion,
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
_DEFAULT_SPECIFIC_DATA_ADAPTER_REQUEST = SpecificDataAdapterRequest()


class MySQLSpecificDataAdapterSuggestionMixin:
    """No backend-owned extra adapter types."""

    def suggest_specific_data_adapters(
        self,
        request: SpecificDataAdapterRequest = _DEFAULT_SPECIFIC_DATA_ADAPTER_REQUEST,
    ) -> SpecificDataAdapterSuggestion:
        """Answer with an empty, satisfied table: MySQL has no extra value types."""
        return SpecificDataAdapterSuggestion(
            SuggestionAnswerStatus.SATISFIED,
            SuggestionValueState.ABSENT,
            {},
            property_reports=type_property_reports(
                request.requested, request.requested
            ),
        )


__all__ = ["MySQLSpecificDataAdapterSuggestionMixin"]
