# src/rhosocial/activerecord/backend/impl/mysql/suggestion/specific_data_adapter_suggestion.py
"""MySQL's extra adapter suggestions: none, stated as an empty answer.

The answer is deliberately empty: every adapter this backend ships is a
neutral or portable type, so there is no MySQL-exclusive Python value type
whose adapter a caller would have to be told about separately.
"""

from rhosocial.activerecord.backend.suggestion.definitions import (
    SpecificDataAdapterSuggestion,
)


class MySQLSpecificDataAdapterSuggestionMixin:
    """No backend-owned extra adapter types."""

    def suggest_specific_data_adapters(self) -> SpecificDataAdapterSuggestion:
        """No backend-owned extra adapter types."""
        return SpecificDataAdapterSuggestion(table={})


__all__ = ["MySQLSpecificDataAdapterSuggestionMixin"]
