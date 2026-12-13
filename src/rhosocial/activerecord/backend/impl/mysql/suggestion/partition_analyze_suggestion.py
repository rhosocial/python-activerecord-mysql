# src/rhosocial/activerecord/backend/impl/mysql/suggestion/partition_analyze_suggestion.py
"""MySQL's ``analyze`` partition suggestion."""

from __future__ import annotations

from ....suggestion import PartitionAnalyzeRequest, PartitionAnalyzeSuggestion
from ..expression.query_parts.partition import MySQLAnalyzePartitionExpression
from ._common import MySQLPartitionSuggestionBase, _named_partition_suggestion

__all__ = ["MySQLPartitionAnalyzeSuggestionMixin"]


class MySQLPartitionAnalyzeSuggestionMixin(MySQLPartitionSuggestionBase):
    """Refresh statistics for named partitions."""

    def suggest_partition_analyze(
        self, request: PartitionAnalyzeRequest
    ) -> PartitionAnalyzeSuggestion:
        return _named_partition_suggestion(
            self,
            request,
            PartitionAnalyzeSuggestion,
            MySQLAnalyzePartitionExpression,
            self.supports_analyze_partition(),
            "ANALYZE",
        )
