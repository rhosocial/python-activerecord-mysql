# src/rhosocial/activerecord/backend/impl/mysql/suggestion/specific_data_type_suggestion.py
"""MySQL's extra data-type suggestions: none, stated as an empty answer.

Every Python type the framework models is answered by the committed table, and
the MySQL-only type families are reached through ``mysql_``-namespaced classes
rather than a separate annotation. There is therefore no backend-owned extra
type whose declaration a caller would have to be told about here.
"""

from rhosocial.activerecord.backend.suggestion.definitions import (
    SpecificDataTypeSuggestion,
)


class MySQLSpecificDataTypeSuggestionMixin:
    """No backend-owned specific data types."""

    def suggest_specific_data_types(self) -> SpecificDataTypeSuggestion:
        return SpecificDataTypeSuggestion(table={})


__all__ = ["MySQLSpecificDataTypeSuggestionMixin"]
