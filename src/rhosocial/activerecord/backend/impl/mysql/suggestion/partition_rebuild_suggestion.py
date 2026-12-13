# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_rebuild_suggestion.py
"""MySQL's ``rebuild`` partition suggestion."""

from __future__ import annotations

from ....suggestion import PartitionOperation, PartitionRebuildRequest, PartitionRebuildSuggestion
from ..expression.query_parts.partition import MySQLRebuildPartitionExpression
from ._common import MySQLPartitionSuggestionBase, _named_partition_suggestion

__all__ = ["MySQLPartitionRebuildSuggestionMixin"]


class MySQLPartitionRebuildSuggestionMixin(MySQLPartitionSuggestionBase):
    """Rebuild named partitions' storage."""

    def suggest_partition_rebuild(
        self, request: PartitionRebuildRequest
    ) -> PartitionRebuildSuggestion:
        return _named_partition_suggestion(
            self,
            request,
            PartitionRebuildSuggestion,
            MySQLRebuildPartitionExpression,
            self.supports_rebuild_partition(),
            "REBUILD",
            alternatives=(PartitionOperation.OPTIMIZE,),
        )
