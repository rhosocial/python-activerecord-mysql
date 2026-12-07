# src/rhosocial/activerecord/backend/impl/mysql/suggestion/create_table_suggestion.py
"""MySQL's CREATE TABLE declaration suggestion."""

from __future__ import annotations

from ....suggestion import (
    CreateTableSuggestion,
    SuggestionAnswerStatus,
    SuggestionValueState,
)

__all__ = ["MySQLCreateTableSuggestionMixin"]


class MySQLCreateTableSuggestionMixin:
    """MySQL absorbs the declaration into one non-transactional DDL statement."""

    def suggest_create_table(self, request) -> CreateTableSuggestion:
        # The declaration itself is supplied by the caller; there is no separate
        # backend-owned statement chain to add to its inline CREATE TABLE.
        return CreateTableSuggestion(
            status=SuggestionAnswerStatus.SATISFIED,
            state=SuggestionValueState.ABSORBED,
            inline=True,
            transactional_ddl=False,
        )
