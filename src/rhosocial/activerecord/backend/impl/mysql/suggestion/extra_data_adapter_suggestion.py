# src/rhosocial/activerecord/backend/impl/mysql/suggestion/extra_data_adapter_suggestion.py
"""MySQL's extra adapter suggestions: none, stated as an empty answer.

The answer is deliberately empty: every adapter this backend ships is a
neutral or portable type, so there is no MySQL-exclusive Python value type
whose adapter a caller would have to be told about separately.
"""

from rhosocial.activerecord.backend.suggestion.definitions import (
    ExtraDataAdapterSuggestion,
)


class MySQLExtraDataAdapterSuggestionMixin:
    """No backend-owned extra adapter types."""

    def suggest_extra_data_adapters(self) -> ExtraDataAdapterSuggestion:
        """No backend-owned extra adapter types."""
        return ExtraDataAdapterSuggestion(table={})


__all__ = ["MySQLExtraDataAdapterSuggestionMixin"]
