# src/rhosocial/activerecord/backend/impl/mysql/suggestion/specific_column_type_suggestion.py
"""MySQL's extra column-class suggestions: none, stated as an empty answer.

The answer is deliberately empty: every Python type this backend models has an
entry in the framework-committed table, so there is no MySQL-exclusive value
type whose column class a caller would have to be told about separately.
"""

from rhosocial.activerecord.backend.suggestion.definitions import (
    SpecificColumnTypeSuggestion,
)


class MySQLSpecificColumnTypeSuggestionMixin:
    """No backend-owned specific column types."""

    def suggest_specific_column_types(self) -> SpecificColumnTypeSuggestion:
        return SpecificColumnTypeSuggestion(table={})


__all__ = ["MySQLSpecificColumnTypeSuggestionMixin"]
