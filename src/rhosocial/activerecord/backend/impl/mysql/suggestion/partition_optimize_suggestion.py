# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_optimize_suggestion.py
"""MySQL's ``optimize`` partition suggestion."""

from __future__ import annotations

from ....suggestion import PartitionOptimizeRequest, PartitionOptimizeSuggestion
from ..expression.query_parts.partition import MySQLOptimizePartitionExpression
from ._common import MySQLPartitionSuggestionBase, _named_partition_suggestion

__all__ = ["MySQLPartitionOptimizeSuggestionMixin"]


class MySQLPartitionOptimizeSuggestionMixin(MySQLPartitionSuggestionBase):
    """Reclaim or compact named partitions' storage."""

    def suggest_partition_optimize(
        self, request: PartitionOptimizeRequest
    ) -> PartitionOptimizeSuggestion:
        return _named_partition_suggestion(
            self,
            request,
            PartitionOptimizeSuggestion,
            MySQLOptimizePartitionExpression,
            self.supports_optimize_partition(),
            "OPTIMIZE",
        )
