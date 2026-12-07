# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_table_drop_suggestion.py
"""MySQL's whole-partitioned-table drop suggestion."""

from __future__ import annotations

from ....expression import DropTableStatement
from ....suggestion import (
    PartitionProperty,
    PartitionRequest,
    PartitionTableDropSuggestion,
)
from ._common import MySQLPartitionSuggestionBase, _refused, _valued

__all__ = ["MySQLPartitionTableDropSuggestionMixin"]


class MySQLPartitionTableDropSuggestionMixin(MySQLPartitionSuggestionBase):
    """Drop the whole table with the existing ``DropTableStatement`` node."""

    def suggest_partition_table_drop(
        self, request: PartitionRequest
    ) -> PartitionTableDropSuggestion:
        table = self._suggestion_table(request)
        if table is None:
            return _refused(
                request,
                PartitionTableDropSuggestion,
                reasons={PartitionProperty.TABLE: "no target table was named"},
            )
        operation = DropTableStatement(self, table)
        return _valued(
            request,
            PartitionTableDropSuggestion,
            (operation,),
            honoured=(PartitionProperty.TABLE,),
        )
