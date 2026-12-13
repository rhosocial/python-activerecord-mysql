# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_remove_partitioning_suggestion.py
"""MySQL's ``remove_partitioning`` suggestion."""

from __future__ import annotations

from ....suggestion import (
    PartitionOperation,
    PartitionProperty,
    PartitionRemovePartitioningRequest,
    PartitionRemovePartitioningSuggestion,
)
from ..expression.query_parts.partition import MySQLRemovePartitioningExpression
from ._common import MySQLPartitionSuggestionBase, _refused, _valued

__all__ = ["MySQLPartitionRemovePartitioningSuggestionMixin"]


class MySQLPartitionRemovePartitioningSuggestionMixin(MySQLPartitionSuggestionBase):
    """Remove partitioning in place while retaining the table."""

    def suggest_partition_remove_partitioning(
        self, request: PartitionRemovePartitioningRequest
    ) -> PartitionRemovePartitioningSuggestion:
        table = self._suggestion_table(request.table)
        if table is None:
            return _refused(
                request,
                PartitionRemovePartitioningSuggestion,
                reasons={PartitionProperty.TABLE: "no target table was named"},
            )
        if not self.supports_remove_partitioning():
            return _refused(
                request,
                PartitionRemovePartitioningSuggestion,
                alternatives=(PartitionOperation.BUILD,),
                honoured=(PartitionProperty.TABLE,),
                reasons={
                    PartitionProperty.TABLE: "this server does not support REMOVE PARTITIONING"
                },
            )
        operation = MySQLRemovePartitioningExpression(self, table)
        return _valued(
            request,
            PartitionRemovePartitioningSuggestion,
            (operation,),
            honoured=(PartitionProperty.TABLE,),
        )
